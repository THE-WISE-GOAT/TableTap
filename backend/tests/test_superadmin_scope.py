"""Platform superadmins and SaaS plan gates.

Covers the three things that must not regress:

* ``scope=superadmin`` and ``scope=staff`` are mutually rejected.
* A tenant without a paid term cannot take QR traffic; grace blocks new
  orders but keeps the menu readable.
* Provisioning and renewal keep the SaaS ledger separate from diner bills.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.core.security import create_access_token, hash_password
from app.core.subscriptions import ensure_plans, new_period, sync_status
from app.db import SessionLocal
from app.models import (
    PlatformAdmin,
    Restaurant,
    SaasSubscription,
    User,
    UserRole,
)


def _email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"


def _slug(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


async def _platform_admin() -> SimpleNamespace:
    email = _email("ops")
    password = "OpsPass@123"
    async with SessionLocal() as session:
        admin = PlatformAdmin(
            email=email,
            full_name="Ops Admin",
            password_hash=hash_password(password),
            is_active=True,
        )
        session.add(admin)
        await session.commit()
        return SimpleNamespace(id=admin.id, email=email, password=password)


async def _tenant(*, active: bool = True) -> SimpleNamespace:
    slug = _slug("scope")
    email = _email("owner")
    async with SessionLocal() as session:
        restaurant = Restaurant(name="Scope Cafe", slug=slug)
        session.add(restaurant)
        await session.flush()

        user = User(
            restaurant_id=restaurant.id,
            full_name="Owner",
            email=email,
            hashed_password=hash_password("OwnerPass@123"),
            role=UserRole.ADMIN,
        )
        session.add(user)

        if active:
            plans = await ensure_plans(session)
            plan = plans["1M"]
            starts, ends, grace = new_period(duration_days=plan.duration_days)
            subscription = SaasSubscription(
                restaurant=restaurant,
                plan=plan,
                starts_at=starts,
                ends_at=ends,
                grace_ends_at=grace,
                manual_cutoff=False,
            )
            sync_status(subscription)
            session.add(subscription)

        await session.commit()
        return SimpleNamespace(
            slug=slug,
            restaurant_id=restaurant.id,
            user_id=user.id,
            email=email,
        )


async def _superadmin_headers(client, admin: SimpleNamespace) -> dict[str, str]:
    response = await client.post(
        "/api/superadmin/auth/login",
        json={"email": admin.email, "password": admin.password},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def test_superadmin_login_and_me(client) -> None:
    admin = await _platform_admin()
    headers = await _superadmin_headers(client, admin)

    me = await client.get("/api/superadmin/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == admin.email

    bad = await client.post(
        "/api/superadmin/auth/login",
        json={"email": admin.email, "password": "wrong-password"},
    )
    assert bad.status_code == 401


async def test_staff_token_is_forbidden_on_superadmin_api(client) -> None:
    tenant = await _tenant()
    token, _ = create_access_token(
        user_id=tenant.user_id,
        restaurant_id=tenant.restaurant_id,
        role=UserRole.ADMIN,
    )

    response = await client.get(
        "/api/superadmin/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403


async def test_superadmin_token_is_rejected_by_the_tenant_api(client) -> None:
    admin = await _platform_admin()
    headers = await _superadmin_headers(client, admin)

    response = await client.get("/api/auth/me", headers=headers)
    assert response.status_code == 401


async def test_a_tenant_without_a_subscription_cannot_scan(client) -> None:
    tenant = await _tenant(active=False)

    response = await client.get(
        f"/api/public/r/{tenant.slug}/context", params={"mode": "takeaway"}
    )
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "SUBSCRIPTION_EXPIRED"


async def test_grace_blocks_new_orders_but_keeps_the_menu(client) -> None:
    tenant = await _tenant(active=False)
    async with SessionLocal() as session:
        plans = await ensure_plans(session)
        plan = plans["1M"]
        now = datetime.now(UTC)
        subscription = SaasSubscription(
            restaurant_id=tenant.restaurant_id,
            plan=plan,
            starts_at=now - timedelta(days=40),
            ends_at=now - timedelta(days=1),
            grace_ends_at=now + timedelta(days=2),
            manual_cutoff=False,
        )
        sync_status(subscription, now=now)
        session.add(subscription)
        await session.commit()

    menu = await client.get(
        f"/api/public/r/{tenant.slug}/context", params={"mode": "takeaway"}
    )
    assert menu.status_code == 200

    order = await client.post(
        f"/api/public/r/{tenant.slug}/orders",
        json={
            "mode": "takeaway",
            "customer_name": "Test Guest",
            "customer_phone": "9812345678",
            "items": [{"menu_item_id": str(uuid.uuid4()), "quantity": 1}],
        },
    )
    assert order.status_code == 403
    assert order.json()["detail"]["code"] == "SUBSCRIPTION_GRACE_PERIOD"


async def test_manual_cutoff_beats_the_dates(client) -> None:
    tenant = await _tenant(active=True)
    async with SessionLocal() as session:
        subscription = await session.scalar(
            select(SaasSubscription).where(
                SaasSubscription.restaurant_id == tenant.restaurant_id
            )
        )
        assert subscription is not None
        subscription.manual_cutoff = True
        sync_status(subscription)
        await session.commit()

    response = await client.get(
        f"/api/public/r/{tenant.slug}/context", params={"mode": "takeaway"}
    )
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "SUBSCRIPTION_EXPIRED"


async def test_provisioning_and_renewal_extend_the_term(client) -> None:
    admin = await _platform_admin()
    superadmin_headers = await _superadmin_headers(client, admin)

    slug = _slug("new")
    email = _email("newadmin")
    created = await client.post(
        "/api/superadmin/restaurants",
        headers=superadmin_headers,
        json={
            "name": "New Kitchen",
            "slug": slug,
            "address": "Kathmandu",
            "vat_percent": "13.00",
            "service_charge_percent": "10.00",
            "plan_code": "3M",
            "admin": {
                "full_name": "New Owner",
                "email": email,
                "password": "NewOwner@123",
            },
        },
    )
    assert created.status_code == 201, created.text
    restaurant_id = created.json()["id"]
    assert created.json()["subscription"]["plan_code"] == "3M"
    assert created.json()["subscription"]["status"] == "ACTIVE"

    login = await client.post(
        "/api/auth/login", json={"email": email, "password": "NewOwner@123"}
    )
    assert login.status_code == 200, login.text
    owner_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    before = await client.get(
        "/api/admin/subscription/status", headers=owner_headers
    )
    assert before.status_code == 200
    ends_before = datetime.fromisoformat(before.json()["ends_at"])
    assert before.json()["status"] == "ACTIVE"

    renewal = await client.post(
        "/api/admin/subscription/renew",
        headers=owner_headers,
        data={
            "plan_code": "1M",
            "payment_method": "BANK_TRANSFER",
            "reference_code": "TEST-REF-0001",
            "notes": "Paid via Nabil Bank",
        },
    )
    assert renewal.status_code == 201, renewal.text
    assert renewal.json()["status"] == "PENDING"
    assert renewal.json()["amount_npr"] == "1500.00"
    payment_id = renewal.json()["id"]

    pending = await client.get(
        "/api/superadmin/payments",
        headers=superadmin_headers,
        params={"status": "PENDING"},
    )
    assert pending.status_code == 200
    assert any(row["id"] == payment_id for row in pending.json())

    approved = await client.patch(
        f"/api/superadmin/payments/{payment_id}",
        headers=superadmin_headers,
        json={"status": "APPROVED", "notes": "Verified with bank statement"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
    assert approved.json()["reviewed_at"] is not None

    after = await client.get("/api/admin/subscription/status", headers=owner_headers)
    assert after.status_code == 200
    ends_after = datetime.fromisoformat(after.json()["ends_at"])
    assert ends_after > ends_before
    assert after.json()["status"] == "ACTIVE"
    assert any(
        row["status"] == "APPROVED" for row in after.json()["payments"]
    )

    # Manual cutoff is instant, and restoring it puts the term back.
    cut = await client.patch(
        f"/api/superadmin/restaurants/{restaurant_id}/status",
        headers=superadmin_headers,
        json={"manual_cutoff": True},
    )
    assert cut.status_code == 200, cut.text
    suspended = await client.get(
        "/api/admin/subscription/status", headers=owner_headers
    )
    assert suspended.status_code == 200
    assert suspended.json()["status"] == "EXPIRED"

    restore = await client.patch(
        f"/api/superadmin/restaurants/{restaurant_id}/status",
        headers=superadmin_headers,
        json={"manual_cutoff": False},
    )
    assert restore.status_code == 200
    restored = await client.get(
        "/api/admin/subscription/status", headers=owner_headers
    )
    assert restored.json()["status"] == "ACTIVE"


@pytest.mark.parametrize(
    ("manual_cutoff", "ends_delta", "expected"),
    [
        (False, timedelta(days=5), "ACTIVE"),
        (False, timedelta(days=-1), "GRACE_PERIOD"),
        (False, timedelta(days=-10), "EXPIRED"),
        (True, timedelta(days=30), "EXPIRED"),
    ],
)
def test_state_evaluation(manual_cutoff, ends_delta, expected) -> None:
    from app.core.subscriptions import evaluate_state

    now = datetime.now(UTC)
    subscription = SimpleNamespace(
        manual_cutoff=manual_cutoff,
        starts_at=now - timedelta(days=30),
        ends_at=now + ends_delta,
        grace_ends_at=now + ends_delta + timedelta(days=3),
        status=None,
    )
    assert evaluate_state(subscription, now=now).value == expected
