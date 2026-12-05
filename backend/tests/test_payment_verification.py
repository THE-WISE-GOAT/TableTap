"""Gateway verification and superseded-attempt protection.

The rules under test:

* only a PENDING attempt may be verified, so a failed or replaced attempt can
  never settle the bill;
* a second checkout cannot be started while an earlier one is in flight, and a
  stale attempt is reconciled with the gateway before it is replaced;
* a COMPLETE/Completed answer for the exact bill amount settles it once.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db import SessionLocal
from app.models import (
    Bill,
    Payment,
    PaymentMethod,
    PaymentStatus,
    SessionStatus,
    TableSession,
)


async def _bill_status(bill_id: uuid.UUID) -> PaymentStatus:
    async with SessionLocal() as session:
        stored = await session.get(Bill, bill_id)
        assert stored is not None
        return stored.status


async def _session_status(session_id: uuid.UUID) -> SessionStatus:
    async with SessionLocal() as session:
        stored = await session.get(TableSession, session_id)
        assert stored is not None
        return stored.status


async def _payment(bill_id: uuid.UUID, reference: str) -> Payment:
    async with SessionLocal() as session:
        payment = await session.scalar(
            select(Payment).where(
                Payment.bill_id == bill_id, Payment.gateway_ref == reference
            )
        )
        assert payment is not None
        return payment


async def _payment_count(bill_id: uuid.UUID) -> int:
    async with SessionLocal() as session:
        rows = await session.scalars(
            select(Payment).where(Payment.bill_id == bill_id)
        )
        return len(list(rows))


def _assert_gateway_not_called(*_args, **_kwargs):
    raise AssertionError("the gateway must not be called for this attempt")


# ---------------------------------------------------------------------------
# (a) only a PENDING attempt may be verified
# ---------------------------------------------------------------------------
async def test_esewa_verification_rejects_a_failed_attempt(
    client, bill, add_payment, monkeypatch
) -> None:
    await add_payment(
        PaymentMethod.ESEWA, "tx-superseded", status=PaymentStatus.FAILED
    )
    monkeypatch.setattr(
        "app.api.billing.esewa_status", _assert_gateway_not_called
    )

    response = await client.post(
        f"/api/public/bills/{bill.bill_id}/esewa/verify",
        json={"transaction_uuid": "tx-superseded"},
    )

    assert response.status_code == 409
    assert "failed or was superseded" in response.json()["detail"]
    assert await _bill_status(bill.bill_id) is PaymentStatus.UNPAID


async def test_khalti_lookup_rejects_a_superseded_attempt(
    client, bill, add_payment, monkeypatch
) -> None:
    await add_payment(
        PaymentMethod.KHALTI, "pidx-superseded", status=PaymentStatus.FAILED
    )
    monkeypatch.setattr(
        "app.api.billing.khalti_lookup", _assert_gateway_not_called
    )

    response = await client.post(
        f"/api/public/bills/{bill.bill_id}/khalti/lookup",
        json={"pidx": "pidx-superseded"},
    )

    assert response.status_code == 409
    assert "failed or was superseded" in response.json()["detail"]
    assert await _bill_status(bill.bill_id) is PaymentStatus.UNPAID


async def test_cancelled_attempt_is_closed_and_cannot_be_replayed(
    client, bill, add_payment, monkeypatch
) -> None:
    await add_payment(PaymentMethod.ESEWA, "tx-cancelled")

    async def cancelled(**_kwargs):
        return {"status": "CANCELED", "total_amount": f"{bill.total:.2f}"}

    monkeypatch.setattr("app.api.billing.esewa_status", cancelled)

    first = await client.post(
        f"/api/public/bills/{bill.bill_id}/esewa/verify",
        json={"transaction_uuid": "tx-cancelled"},
    )
    assert first.status_code == 400
    assert "CANCELED" in first.json()["detail"]
    assert (await _payment(bill.bill_id, "tx-cancelled")).status is PaymentStatus.FAILED
    assert await _bill_status(bill.bill_id) is PaymentStatus.UNPAID

    replay = await client.post(
        f"/api/public/bills/{bill.bill_id}/esewa/verify",
        json={"transaction_uuid": "tx-cancelled"},
    )
    assert replay.status_code == 409


# ---------------------------------------------------------------------------
# (b) no second concurrent checkout
# ---------------------------------------------------------------------------
async def test_second_gateway_checkout_is_refused(
    client, bill, add_payment, monkeypatch
) -> None:
    await add_payment(PaymentMethod.ESEWA, "tx-in-flight")
    monkeypatch.setattr(
        "app.api.billing.esewa_status", _assert_gateway_not_called
    )
    monkeypatch.setattr(
        "app.api.billing.khalti_initiate", _assert_gateway_not_called
    )

    esewa = await client.post(
        f"/api/public/bills/{bill.bill_id}/esewa/initiate"
    )
    assert esewa.status_code == 409
    assert "already in progress" in esewa.json()["detail"]

    khalti = await client.post(
        f"/api/public/bills/{bill.bill_id}/khalti/initiate"
    )
    assert khalti.status_code == 409
    assert "already in progress" in khalti.json()["detail"]

    # No extra attempt was recorded and the live one is untouched.
    assert await _payment_count(bill.bill_id) == 1
    assert (
        await _payment(bill.bill_id, "tx-in-flight")
    ).status is PaymentStatus.PENDING


async def test_gateway_return_urls_keep_the_bill_id_in_the_path(client, bill) -> None:
    """Both gateways append "?data="/"?pidx=" to the URL, so no query of ours."""
    response = await client.post(
        f"/api/public/bills/{bill.bill_id}/esewa/initiate"
    )

    assert response.status_code == 200
    fields = response.json()["fields"]
    assert fields["success_url"] == (
        f"{settings.payment_success_url.rstrip('/')}/{bill.bill_id}"
    )
    assert fields["failure_url"] == (
        f"{settings.payment_failure_url.rstrip('/')}/{bill.bill_id}"
    )
    assert "?" not in fields["success_url"]


async def test_khalti_initiate_returns_a_path_scoped_return_url(
    client, bill, monkeypatch
) -> None:
    async def initiate(_secret_key, payload):
        assert payload["return_url"] == (
            f"{settings.payment_success_url.rstrip('/')}/{bill.bill_id}"
        )
        return {
            "pidx": "pidx-new",
            "payment_url": "https://khalti.test/pay/pidx-new",
            "expires_at": "2026-01-01T00:00:00Z",
        }

    monkeypatch.setattr("app.api.billing.khalti_initiate", initiate)

    response = await client.post(
        f"/api/public/bills/{bill.bill_id}/khalti/initiate"
    )

    assert response.status_code == 200
    assert response.json()["pidx"] == "pidx-new"
    assert (
        await _payment(bill.bill_id, "pidx-new")
    ).status is PaymentStatus.PENDING


async def test_stale_attempt_is_reconciled_before_a_new_checkout(
    client, bill, add_payment, monkeypatch
) -> None:
    await add_payment(PaymentMethod.ESEWA, "tx-abandoned", age_seconds=3600)

    async def not_found(**_kwargs):
        return {"status": "NOT_FOUND", "total_amount": f"{bill.total:.2f}"}

    monkeypatch.setattr("app.api.billing.esewa_status", not_found)

    response = await client.post(
        f"/api/public/bills/{bill.bill_id}/esewa/initiate"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["transaction_uuid"] != "tx-abandoned"
    assert body["total_amount_npr"] == f"{bill.total:.2f}"
    assert (
        await _payment(bill.bill_id, "tx-abandoned")
    ).status is PaymentStatus.FAILED
    assert await _payment_count(bill.bill_id) == 2
    assert await _bill_status(bill.bill_id) is PaymentStatus.PENDING


async def test_stale_attempt_that_actually_paid_blocks_a_new_checkout(
    client, bill, add_payment, monkeypatch
) -> None:
    await add_payment(PaymentMethod.ESEWA, "tx-late", age_seconds=3600)

    async def complete(**_kwargs):
        return {"status": "COMPLETE", "total_amount": f"{bill.total:.2f}"}

    monkeypatch.setattr("app.api.billing.esewa_status", complete)

    response = await client.post(
        f"/api/public/bills/{bill.bill_id}/esewa/initiate"
    )

    assert response.status_code == 409
    assert "already been paid" in response.json()["detail"]
    assert (
        await _payment(bill.bill_id, "tx-late")
    ).status is PaymentStatus.COMPLETED
    assert await _payment_count(bill.bill_id) == 1
    assert await _bill_status(bill.bill_id) is PaymentStatus.COMPLETED


# ---------------------------------------------------------------------------
# (c) happy-path verification settles exactly once
# ---------------------------------------------------------------------------
async def test_esewa_happy_path_settles_the_bill_once(
    client, bill, add_payment, monkeypatch
) -> None:
    await add_payment(PaymentMethod.ESEWA, "tx-good")
    calls: list[str] = []

    async def complete(*, product_code, total_amount, transaction_uuid):
        assert product_code == "EPAYTEST"
        calls.append(transaction_uuid)
        return {
            "status": "COMPLETE",
            "total_amount": total_amount,
            "ref_id": "0ABCDEF",
        }

    monkeypatch.setattr("app.api.billing.esewa_status", complete)

    response = await client.post(
        f"/api/public/bills/{bill.bill_id}/esewa/verify",
        json={"transaction_uuid": "tx-good"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "COMPLETED"
    assert body["paid_at"] is not None
    assert Decimal(body["grand_total_npr"]) == bill.total
    assert calls == ["tx-good"]

    stored = await _payment(bill.bill_id, "tx-good")
    assert stored.status is PaymentStatus.COMPLETED
    assert stored.verified_at is not None
    assert stored.raw_response["ref_id"] == "0ABCDEF"
    assert await _bill_status(bill.bill_id) is PaymentStatus.COMPLETED
    assert await _session_status(bill.session_id) is SessionStatus.PAID

    # A reloaded return page replays the same request: still one payment.
    replay = await client.post(
        f"/api/public/bills/{bill.bill_id}/esewa/verify",
        json={"transaction_uuid": "tx-good"},
    )
    assert replay.status_code == 200
    assert replay.json()["status"] == "COMPLETED"
    assert await _payment_count(bill.bill_id) == 1


async def test_khalti_happy_path_settles_the_bill(
    client, bill, add_payment, monkeypatch
) -> None:
    await add_payment(PaymentMethod.KHALTI, "pidx-good")

    async def completed(secret_key, pidx):
        assert secret_key == "khalti-test-secret"
        assert pidx == "pidx-good"
        return {
            "pidx": pidx,
            "status": "Completed",
            "total_amount": 107350,
        }

    monkeypatch.setattr("app.api.billing.khalti_lookup", completed)

    response = await client.post(
        f"/api/public/bills/{bill.bill_id}/khalti/lookup",
        json={"pidx": "pidx-good"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "COMPLETED"
    assert (
        await _payment(bill.bill_id, "pidx-good")
    ).status is PaymentStatus.COMPLETED
    assert await _bill_status(bill.bill_id) is PaymentStatus.COMPLETED


async def test_khalti_wrong_amount_never_settles(
    client, bill, add_payment, monkeypatch
) -> None:
    await add_payment(PaymentMethod.KHALTI, "pidx-cheap")

    async def wrong_amount(_secret_key, pidx):
        return {"pidx": pidx, "status": "Completed", "total_amount": 100}

    monkeypatch.setattr("app.api.billing.khalti_lookup", wrong_amount)

    response = await client.post(
        f"/api/public/bills/{bill.bill_id}/khalti/lookup",
        json={"pidx": "pidx-cheap"},
    )

    assert response.status_code == 400
    assert (await _payment(bill.bill_id, "pidx-cheap")).status is PaymentStatus.PENDING
    assert await _bill_status(bill.bill_id) is PaymentStatus.PENDING
