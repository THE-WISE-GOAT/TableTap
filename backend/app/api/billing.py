"""Bills and payments.

A bill is always computed from the frozen order snapshots — subtotal → discount
→ service charge → VAT — and stored once per session. Payments are recorded per
attempt; the bill keeps the latest method/reference for the cashier screen.

eSewa and Khalti are only ever settled after a server-to-server status check
whose amount matches the stored bill. A browser redirect is treated as a claim.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AuthContext, require_staff
from app.core.config import settings
from app.core.money import npr_to_paisa, quantize_npr, rupees_str
from app.core.payments import (
    GatewayError,
    decode_esewa_callback,
    esewa_form_fields,
    esewa_status,
    khalti_initiate,
    khalti_lookup,
    verify_esewa_signature,
)
from app.core.pricing import compute_bill_totals, snapshot_total
from app.db import get_session
from app.models import (
    Bill,
    Order,
    OrderStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Restaurant,
    SessionStatus,
    TableSession,
)
from app.schemas import RestaurantOut

router = APIRouter(tags=["billing"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class BillLineOut(BaseModel):
    order_number: str
    name: str
    name_ne: str | None
    quantity: int
    unit_price_npr: Decimal
    line_total_npr: Decimal
    modifiers: list[dict]
    spice: str | None
    notes: str | None


class BillOut(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    restaurant: RestaurantOut
    mode: str
    table_number: str | None
    lines: list[BillLineOut]
    subtotal_npr: Decimal
    discount_npr: Decimal
    service_charge_npr: Decimal
    vat_npr: Decimal
    grand_total_npr: Decimal
    status: str
    payment_method: str | None
    gateway_ref: str | None
    created_at: datetime
    paid_at: datetime | None


class SessionOrderOut(BaseModel):
    id: uuid.UUID
    order_number: str
    status: str
    created_at: datetime
    lines: list[BillLineOut]


class SessionBillOut(BaseModel):
    id: uuid.UUID
    status: str
    payment_method: str | None
    subtotal_npr: Decimal
    discount_npr: Decimal
    service_charge_npr: Decimal
    vat_npr: Decimal
    grand_total_npr: Decimal
    paid_at: datetime | None


class SessionTotalsOut(BaseModel):
    subtotal_npr: Decimal
    discount_npr: Decimal
    service_charge_npr: Decimal
    vat_npr: Decimal
    grand_total_npr: Decimal


class SessionTrackerOut(BaseModel):
    """Everything the diner's phone needs while the table is open."""

    session_id: uuid.UUID
    mode: str
    table_number: str | None
    table_label: str | None
    status: str
    created_at: datetime
    customer_name: str | None
    restaurant: RestaurantOut
    orders: list[SessionOrderOut]
    bill: SessionBillOut | None
    totals: SessionTotalsOut


class EsewaInitOut(BaseModel):
    payment_url: str
    fields: dict[str, str]
    transaction_uuid: str
    total_amount_npr: Decimal


class EsewaVerifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_uuid: str | None = Field(default=None, max_length=128)
    total_amount: str | None = Field(default=None, max_length=32)
    data: str | None = Field(
        default=None,
        max_length=8192,
        description="The base64 `?data=` payload eSewa appends to success_url",
    )


class KhaltiInitOut(BaseModel):
    pidx: str
    payment_url: str
    amount_paisa: int
    expires_at: str | None = None


class KhaltiLookupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pidx: str = Field(min_length=1, max_length=128)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
async def _get_bill(
    session: AsyncSession, bill_id: uuid.UUID, *, restaurant_id: uuid.UUID | None = None
) -> Bill:
    statement = (
        select(Bill)
        .where(Bill.id == bill_id)
        .options(
            selectinload(Bill.session).selectinload(TableSession.table),
            selectinload(Bill.payments),
        )
    )
    if restaurant_id is not None:
        statement = statement.where(Bill.restaurant_id == restaurant_id)
    bill = await session.scalar(statement)
    if bill is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Bill not found"
        )
    return bill


async def _lock_bill(
    session: AsyncSession, bill_id: uuid.UUID, *, restaurant_id: uuid.UUID | None = None
) -> Bill:
    """Load a bill with a row lock so two settlements cannot both win.

    Cash, eSewa and Khalti all funnel through this lock before checking
    ``status``, which is what makes a replayed or concurrent confirmation
    idempotent instead of recording two payments.
    """
    statement = (
        select(Bill)
        .where(Bill.id == bill_id)
        .options(
            selectinload(Bill.session).selectinload(TableSession.table),
            selectinload(Bill.payments),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if restaurant_id is not None:
        statement = statement.where(Bill.restaurant_id == restaurant_id)
    bill = await session.scalar(statement)
    if bill is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Bill not found"
        )
    return bill


async def _restaurant_for(session: AsyncSession, bill: Bill) -> Restaurant:
    restaurant = await session.get(Restaurant, bill.restaurant_id)
    if restaurant is None or not restaurant.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )
    return restaurant


async def _orders_with_lines(
    session: AsyncSession, dining_session_id: uuid.UUID, restaurant_id: uuid.UUID
) -> tuple[list[tuple[Order, list[BillLineOut]]], Decimal]:
    """Group itemised, frozen lines by order, newest totals included."""
    orders = (
        await session.scalars(
            select(Order)
            .where(
                Order.session_id == dining_session_id,
                Order.restaurant_id == restaurant_id,
                Order.status != OrderStatus.CANCELLED,
            )
            .options(selectinload(Order.items))
            .order_by(Order.created_at, Order.order_number)
        )
    ).all()

    grouped: list[tuple[Order, list[BillLineOut]]] = []
    subtotal = Decimal("0.00")
    for order in orders:
        lines: list[BillLineOut] = []
        for item in order.items:
            snapshot = item.item_snapshot or {}
            line_total = snapshot_total(snapshot)
            subtotal += line_total
            lines.append(
                BillLineOut(
                    order_number=order.order_number,
                    name=str(snapshot.get("name", "")),
                    name_ne=snapshot.get("name_ne"),
                    quantity=int(snapshot.get("quantity", item.quantity)),
                    unit_price_npr=Decimal(str(snapshot.get("unit_price_npr", "0.00"))),
                    line_total_npr=line_total,
                    modifiers=list(snapshot.get("modifiers") or []),
                    spice=snapshot.get("spice"),
                    notes=snapshot.get("notes"),
                )
            )
        grouped.append((order, lines))
    return grouped, quantize_npr(subtotal)


async def _bill_lines(
    session: AsyncSession, dining_session_id: uuid.UUID, restaurant_id: uuid.UUID
) -> tuple[list[BillLineOut], Decimal]:
    """Flat itemised lines for a session."""
    grouped, subtotal = await _orders_with_lines(
        session, dining_session_id, restaurant_id
    )
    return [line for _, lines in grouped for line in lines], subtotal


def _bill_out(
    restaurant: Restaurant,
    dining_session: TableSession,
    bill: Bill,
    lines: list[BillLineOut],
) -> BillOut:
    return BillOut(
        id=bill.id,
        session_id=bill.session_id,
        restaurant=RestaurantOut.model_validate(restaurant),
        mode=dining_session.order_type.value,
        table_number=dining_session.table.table_number if dining_session.table else None,
        lines=lines,
        subtotal_npr=bill.subtotal_npr,
        discount_npr=bill.discount_npr,
        service_charge_npr=bill.service_charge_npr,
        vat_npr=bill.vat_npr,
        grand_total_npr=bill.grand_total_npr,
        status=bill.status.value,
        payment_method=bill.payment_method.value if bill.payment_method else None,
        gateway_ref=bill.gateway_ref,
        created_at=bill.created_at,
        paid_at=bill.paid_at,
    )


def _esewa_config(restaurant: Restaurant) -> tuple[str, str]:
    """Tenant credentials, falling back to the platform sandbox outside production."""
    product_code = (restaurant.esewa_product_code or settings.esewa_product_code or "").strip()
    secret = restaurant.esewa_secret_key or (
        None if settings.is_production else settings.esewa_secret_key
    )
    if not product_code or not secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="eSewa is not configured for this restaurant",
        )
    return product_code, secret


def _khalti_secret(restaurant: Restaurant) -> str:
    secret = restaurant.khalti_secret_key or (
        None if settings.is_production else settings.khalti_secret_key
    )
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Khalti is not configured for this restaurant",
        )
    return secret


def _fail_pending(payments: list[Payment]) -> None:
    for payment in payments:
        if payment.status is PaymentStatus.PENDING:
            payment.status = PaymentStatus.FAILED


async def _settle(
    session: AsyncSession,
    bill: Bill,
    payment: Payment,
    *,
    raw_response: dict | None = None,
) -> Bill:
    """Settle once. A second confirmation is a no-op, never a second payment."""
    locked = await _lock_bill(session, bill.id)
    target = next(
        (entry for entry in locked.payments if entry.id == payment.id), None
    )

    if locked.status is PaymentStatus.COMPLETED:
        # Another confirmation (or the cashier) already closed this bill. Fail a
        # pending attempt that lost the race so it cannot be retried forever.
        if target is not None and target.status is PaymentStatus.PENDING:
            target.status = PaymentStatus.FAILED
            await session.commit()
        return locked

    now = datetime.now(UTC)
    if target is None:
        target = payment
    target.status = PaymentStatus.COMPLETED
    target.verified_at = now
    if raw_response is not None:
        target.raw_response = raw_response

    locked.status = PaymentStatus.COMPLETED
    locked.payment_method = target.method
    locked.gateway_ref = target.gateway_ref
    locked.paid_at = now
    if locked.session is not None:
        locked.session.status = SessionStatus.PAID

    for other in locked.payments:
        if other.id != target.id and other.status is PaymentStatus.PENDING:
            other.status = PaymentStatus.FAILED

    await session.commit()
    return locked


# Gateway statuses that mean an attempt can never complete, so a new checkout
# may safely replace it. eSewa's NOT_FOUND means "session expired or unknown";
# AMBIGUOUS and PENDING stay open because money may still move.
_ESEWA_DEAD_STATUSES = {
    "CANCELED",
    "CANCELLED",
    "FULL_REFUND",
    "PARTIAL_REFUND",
    "NOT_FOUND",
}
_KHALTI_DEAD_STATUSES = {"User canceled", "Expired", "Refunded"}


def _pending_gateway_attempts(bill: Bill) -> list[Payment]:
    """Gateway attempts still waiting on an answer for this bill."""
    return [
        payment
        for payment in bill.payments
        if payment.status is PaymentStatus.PENDING
        and payment.method in (PaymentMethod.ESEWA, PaymentMethod.KHALTI)
    ]


async def _reconcile_gateway_attempt(
    session: AsyncSession,
    bill: Bill,
    restaurant: Restaurant,
    payment: Payment,
) -> str:
    """Ask the gateway what became of an unanswered attempt.

    Returns ``"paid"`` when the gateway reports COMPLETE for this exact bill and
    the attempt has just been settled, ``"dead"`` when it confirms the attempt
    can never complete, and ``"open"`` for everything else — including a status
    check that failed. Only a definitive answer may unblock a new checkout.
    """
    reference = payment.gateway_ref or ""
    try:
        if payment.method is PaymentMethod.ESEWA:
            product_code, _ = _esewa_config(restaurant)
            result = await esewa_status(
                product_code=product_code,
                total_amount=rupees_str(bill.grand_total_npr),
                transaction_uuid=reference,
            )
            gateway_status = str(result.get("status") or "UNKNOWN")
            dead = gateway_status in _ESEWA_DEAD_STATUSES
        else:
            result = await khalti_lookup(_khalti_secret(restaurant), reference)
            gateway_status = str(result.get("status") or "UNKNOWN")
            dead = gateway_status in _KHALTI_DEAD_STATUSES
    except (GatewayError, ValueError):
        return "open"

    if gateway_status in {"COMPLETE", "Completed"}:
        reported = result.get("total_amount")
        if reported is None:
            return "open"
        try:
            matches = (
                quantize_npr(reported) == quantize_npr(bill.grand_total_npr)
                if payment.method is PaymentMethod.ESEWA
                else int(str(reported)) == npr_to_paisa(bill.grand_total_npr)
            )
        except (InvalidOperation, ValueError):
            return "open"
        if not matches:
            # The gateway holds a completed payment for a different amount.
            # Never settle it here; a human has to reconcile it.
            return "open"
        await _settle(session, bill, payment, raw_response=result)
        return "paid"

    return "dead" if dead else "open"


async def _guard_gateway_attempt(
    session: AsyncSession, bill: Bill, restaurant: Restaurant
) -> None:
    """Refuse a second checkout while an earlier one may still complete.

    The caller holds the bill row lock, so two taps cannot both get past this.
    A recent attempt blocks outright. An attempt older than
    ``gateway_attempt_ttl_seconds`` is reconciled first: if it actually paid,
    the bill is settled and the new checkout is refused; if the gateway says it
    died, it is failed and the diner may start over.
    """
    pending = _pending_gateway_attempts(bill)
    if not pending:
        return

    cutoff = datetime.now(UTC) - timedelta(
        seconds=settings.gateway_attempt_ttl_seconds
    )
    fresh = [
        payment
        for payment in pending
        if payment.created_at is not None and payment.created_at >= cutoff
    ]
    if fresh:
        gateway = "eSewa" if fresh[0].method is PaymentMethod.ESEWA else "Khalti"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"A payment with {gateway} is already in progress for this "
                "bill. Finish or cancel it before starting another."
            ),
        )

    for payment in pending:
        outcome = await _reconcile_gateway_attempt(
            session, bill, restaurant, payment
        )
        if outcome == "paid":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This bill has already been paid",
            )
        if outcome == "open":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "The gateway is still processing a payment for this bill. "
                    "Wait a moment and try again."
                ),
            )
        payment.status = PaymentStatus.FAILED
    await session.flush()


# ---------------------------------------------------------------------------
# Bill generation and the diner's live session view
# ---------------------------------------------------------------------------
@router.get(
    "/api/public/sessions/{session_id}",
    response_model=SessionTrackerOut,
    summary="Orders, kitchen status and bill for the diner's session",
)
async def get_session_tracker(
    session_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> SessionTrackerOut:
    dining_session = await session.scalar(
        select(TableSession)
        .where(TableSession.id == session_id)
        .options(selectinload(TableSession.table))
    )
    if dining_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Session not found"
        )

    restaurant = await session.get(Restaurant, dining_session.restaurant_id)
    if restaurant is None or not restaurant.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )

    grouped, subtotal = await _orders_with_lines(
        session, dining_session.id, restaurant.id
    )
    computed = compute_bill_totals(
        subtotal,
        vat_percent=restaurant.vat_percent,
        service_charge_percent=restaurant.service_charge_percent,
    )

    bill = await session.scalar(
        select(Bill).where(
            Bill.session_id == dining_session.id,
            Bill.restaurant_id == restaurant.id,
        )
    )

    if bill is None:
        totals = SessionTotalsOut(
            subtotal_npr=computed.subtotal,
            discount_npr=computed.discount,
            service_charge_npr=computed.service_charge,
            vat_npr=computed.vat,
            grand_total_npr=computed.grand_total,
        )
    else:
        totals = SessionTotalsOut(
            subtotal_npr=bill.subtotal_npr,
            discount_npr=bill.discount_npr,
            service_charge_npr=bill.service_charge_npr,
            vat_npr=bill.vat_npr,
            grand_total_npr=bill.grand_total_npr,
        )

    return SessionTrackerOut(
        session_id=dining_session.id,
        mode=dining_session.order_type.value.lower(),
        table_number=(
            dining_session.table.table_number if dining_session.table else None
        ),
        table_label=dining_session.table.label if dining_session.table else None,
        status=dining_session.status.value,
        created_at=dining_session.created_at,
        customer_name=dining_session.customer_name,
        restaurant=RestaurantOut.model_validate(restaurant),
        orders=[
            SessionOrderOut(
                id=order.id,
                order_number=order.order_number,
                status=order.status.value,
                created_at=order.created_at,
                lines=lines,
            )
            for order, lines in grouped
        ],
        bill=(
            SessionBillOut(
                id=bill.id,
                status=bill.status.value,
                payment_method=(
                    bill.payment_method.value if bill.payment_method else None
                ),
                subtotal_npr=bill.subtotal_npr,
                discount_npr=bill.discount_npr,
                service_charge_npr=bill.service_charge_npr,
                vat_npr=bill.vat_npr,
                grand_total_npr=bill.grand_total_npr,
                paid_at=bill.paid_at,
            )
            if bill is not None
            else None
        ),
        totals=totals,
    )


@router.post(
    "/api/public/sessions/{session_id}/bill",
    response_model=BillOut,
    summary="Build the itemised bill for a session",
)
async def generate_bill(
    session_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> BillOut:
    # Lock the session row before looking for its bill. Two concurrent taps
    # (or a poll and a payment tap) then serialise here: one creates the bill,
    # the other sees the committed row instead of racing uq_bills_session.
    dining_session = await session.scalar(
        select(TableSession)
        .where(TableSession.id == session_id)
        .options(selectinload(TableSession.table))
        .with_for_update()
    )
    if dining_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Session not found"
        )

    restaurant = await session.get(Restaurant, dining_session.restaurant_id)
    if restaurant is None or not restaurant.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )

    bill = await session.scalar(
        select(Bill)
        .where(Bill.session_id == dining_session.id)
        .options(selectinload(Bill.payments))
    )
    if bill is not None and bill.status is PaymentStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This session has already been paid",
        )

    lines, subtotal = await _bill_lines(session, dining_session.id, restaurant.id)
    if not lines:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This session has no billable items",
        )

    # An existing bill keeps the rates it was created with; only its items are
    # recalculated. Reading the restaurant here would silently re-price an open
    # bill after the owner edits VAT or the service charge. A legacy bill with
    # no snapshot adopts the current rates once and stores them.
    vat_percent = (
        bill.vat_percent
        if bill is not None and bill.vat_percent is not None
        else restaurant.vat_percent
    )
    service_charge_percent = (
        bill.service_charge_percent
        if bill is not None and bill.service_charge_percent is not None
        else restaurant.service_charge_percent
    )

    totals = compute_bill_totals(
        subtotal,
        vat_percent=vat_percent,
        service_charge_percent=service_charge_percent,
    )

    if bill is None:
        bill = Bill(
            restaurant_id=restaurant.id,
            session_id=dining_session.id,
            subtotal_npr=totals.subtotal,
            discount_npr=totals.discount,
            service_charge_npr=totals.service_charge,
            vat_npr=totals.vat,
            grand_total_npr=totals.grand_total,
            vat_percent=vat_percent,
            service_charge_percent=service_charge_percent,
            status=PaymentStatus.UNPAID,
        )
        session.add(bill)
    else:
        changed = quantize_npr(bill.grand_total_npr) != totals.grand_total
        bill.subtotal_npr = totals.subtotal
        bill.discount_npr = totals.discount
        bill.service_charge_npr = totals.service_charge
        bill.vat_npr = totals.vat
        bill.grand_total_npr = totals.grand_total
        bill.vat_percent = vat_percent
        bill.service_charge_percent = service_charge_percent
        if changed and bill.status is PaymentStatus.PENDING:
            # The bill grew while a gateway payment was in flight; that attempt
            # no longer matches the amount and must not settle this bill.
            _fail_pending(bill.payments)
            bill.status = PaymentStatus.UNPAID
            bill.payment_method = None
            bill.gateway_ref = None
        elif bill.status is PaymentStatus.FAILED:
            bill.status = PaymentStatus.UNPAID

    if dining_session.status is SessionStatus.OPEN:
        dining_session.status = SessionStatus.BILL_REQUESTED

    try:
        await session.commit()
    except IntegrityError:
        # Belt and braces: if another path inserted the bill without taking the
        # session lock, return the winner rather than a 500.
        await session.rollback()
        winner = await session.scalar(
            select(Bill)
            .where(Bill.session_id == session_id)
            .options(
                selectinload(Bill.payments),
                selectinload(Bill.session).selectinload(TableSession.table),
            )
        )
        if winner is None:
            raise
        winner_restaurant = await session.get(Restaurant, winner.restaurant_id)
        if winner_restaurant is None or not winner_restaurant.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
            )
        winner_lines, _ = await _bill_lines(
            session, winner.session_id, winner.restaurant_id
        )
        return _bill_out(winner_restaurant, winner.session, winner, winner_lines)

    await session.refresh(bill)
    return _bill_out(restaurant, dining_session, bill, lines)


# ---------------------------------------------------------------------------
# eSewa ePay v2
# ---------------------------------------------------------------------------
@router.post(
    "/api/public/bills/{bill_id}/esewa/initiate",
    response_model=EsewaInitOut,
    summary="Build the signed eSewa ePay v2 form",
)
async def esewa_initiate(
    bill_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> EsewaInitOut:
    # Lock first: the duplicate-attempt check below must be atomic with the new
    # Payment row, or two quick taps can both create a checkout.
    bill = await _lock_bill(session, bill_id)
    restaurant = await _restaurant_for(session, bill)
    if bill.status is PaymentStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Bill is already paid"
        )
    await _guard_gateway_attempt(session, bill, restaurant)

    product_code, secret = _esewa_config(restaurant)
    transaction_uuid = f"bill-{bill.id.hex[:16]}-{secrets.token_hex(3)}"
    total_amount = rupees_str(bill.grand_total_npr)

    fields = esewa_form_fields(
        amount=rupees_str(Decimal(bill.subtotal_npr) - Decimal(bill.discount_npr)),
        tax_amount=rupees_str(bill.vat_npr),
        service_charge=rupees_str(bill.service_charge_npr),
        total_amount=total_amount,
        transaction_uuid=transaction_uuid,
        product_code=product_code,
        secret_key=secret,
        # eSewa blindly appends "?data=" to these, so the bill id travels in
        # the path; a query string of our own would be mangled into the first
        # parameter's value.
        success_url=f"{settings.payment_success_url.rstrip('/')}/{bill.id}",
        failure_url=f"{settings.payment_failure_url.rstrip('/')}/{bill.id}",
    )

    session.add(
        Payment(
            restaurant_id=restaurant.id,
            bill_id=bill.id,
            method=PaymentMethod.ESEWA,
            amount_npr=bill.grand_total_npr,
            gateway_ref=transaction_uuid,
            status=PaymentStatus.PENDING,
        )
    )
    bill.status = PaymentStatus.PENDING
    bill.payment_method = PaymentMethod.ESEWA
    bill.gateway_ref = transaction_uuid
    await session.commit()

    return EsewaInitOut(
        payment_url=settings.esewa_form_url,
        fields=fields,
        transaction_uuid=transaction_uuid,
        total_amount_npr=bill.grand_total_npr,
    )


@router.post(
    "/api/public/bills/{bill_id}/esewa/verify",
    response_model=BillOut,
    summary="Verify an eSewa payment against the status endpoint",
)
async def esewa_verify(
    bill_id: uuid.UUID,
    payload: EsewaVerifyIn,
    session: AsyncSession = Depends(get_session),
) -> BillOut:
    bill = await _get_bill(session, bill_id)
    restaurant = await _restaurant_for(session, bill)

    lines, _ = await _bill_lines(session, bill.session_id, restaurant.id)
    if bill.status is PaymentStatus.COMPLETED:
        return _bill_out(restaurant, bill.session, bill, lines)

    product_code, secret = _esewa_config(restaurant)

    callback: dict = {}
    if payload.data:
        try:
            callback = decode_esewa_callback(payload.data)
        except GatewayError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        if not verify_esewa_signature(callback, secret_key=secret):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid eSewa signature",
            )

    transaction_uuid = str(
        callback.get("transaction_uuid") or payload.transaction_uuid or ""
    ).strip()
    claimed_total = str(callback.get("total_amount") or payload.total_amount or "").strip()
    if not transaction_uuid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A transaction_uuid or a signed data payload is required",
        )

    payment = await session.scalar(
        select(Payment).where(
            Payment.bill_id == bill.id,
            Payment.gateway_ref == transaction_uuid,
            Payment.method == PaymentMethod.ESEWA,
        )
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No eSewa attempt with that transaction reference",
        )
    if payment.status is not PaymentStatus.PENDING:
        # Only the newest in-flight attempt may be confirmed. A superseded or
        # already-failed transaction must never be able to settle this bill.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This eSewa attempt already failed or was superseded. "
                "Start a new payment from your bill."
            ),
        )

    if claimed_total:
        try:
            claimed = quantize_npr(claimed_total)
        except (InvalidOperation, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid total_amount",
            ) from exc
        if claimed != quantize_npr(bill.grand_total_npr):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Amount does not match this bill",
            )

    try:
        result = await esewa_status(
            product_code=product_code,
            total_amount=rupees_str(bill.grand_total_npr),
            transaction_uuid=transaction_uuid,
        )
    except GatewayError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    esewa_result = str(result.get("status") or "UNKNOWN")
    if esewa_result != "COMPLETE":
        if esewa_result in {"CANCELED", "CANCELLED", "FULL_REFUND", "PARTIAL_REFUND"}:
            payment.status = PaymentStatus.FAILED
            if bill.status is PaymentStatus.PENDING:
                bill.status = PaymentStatus.UNPAID
                bill.payment_method = None
                bill.gateway_ref = None
            await session.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"eSewa reports status {esewa_result}",
        )
    reported_total = result.get("total_amount")
    if reported_total is not None:
        try:
            if quantize_npr(reported_total) != quantize_npr(bill.grand_total_npr):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="eSewa reported a different amount than this bill",
                )
        except (InvalidOperation, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="eSewa returned an unreadable amount",
            ) from exc

    settled = await _settle(session, bill, payment, raw_response=result)
    return _bill_out(restaurant, settled.session, settled, lines)


# ---------------------------------------------------------------------------
# Khalti ePayment (KPG-2)
# ---------------------------------------------------------------------------
@router.post(
    "/api/public/bills/{bill_id}/khalti/initiate",
    response_model=KhaltiInitOut,
    summary="Create a Khalti payment (amount in paisa)",
)
async def khalti_start(
    bill_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> KhaltiInitOut:
    bill = await _lock_bill(session, bill_id)
    restaurant = await _restaurant_for(session, bill)
    if bill.status is PaymentStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Bill is already paid"
        )
    await _guard_gateway_attempt(session, bill, restaurant)
    secret = _khalti_secret(restaurant)
    amount_paisa = npr_to_paisa(bill.grand_total_npr)

    try:
        data = await khalti_initiate(
            secret,
            {
                # Khalti also appends its own "?pidx=…" to the return URL, so
                # bill_id belongs in the path, never in a query string.
                "return_url": f"{settings.payment_success_url.rstrip('/')}/{bill.id}",
                "website_url": settings.public_base_url,
                "amount": amount_paisa,
                "purchase_order_id": f"bill-{bill.id}",
                "purchase_order_name": f"{restaurant.name} table bill",
            },
        )
    except GatewayError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    pidx = str(data["pidx"])
    session.add(
        Payment(
            restaurant_id=restaurant.id,
            bill_id=bill.id,
            method=PaymentMethod.KHALTI,
            amount_npr=bill.grand_total_npr,
            gateway_ref=pidx,
            status=PaymentStatus.PENDING,
            raw_response=data,
        )
    )
    bill.status = PaymentStatus.PENDING
    bill.payment_method = PaymentMethod.KHALTI
    bill.gateway_ref = pidx
    await session.commit()

    return KhaltiInitOut(
        pidx=pidx,
        payment_url=str(data["payment_url"]),
        amount_paisa=amount_paisa,
        expires_at=str(data["expires_at"]) if data.get("expires_at") else None,
    )


@router.post(
    "/api/public/bills/{bill_id}/khalti/lookup",
    response_model=BillOut,
    summary="Confirm a Khalti payment with /epayment/lookup/",
)
async def khalti_verify(
    bill_id: uuid.UUID,
    payload: KhaltiLookupIn,
    session: AsyncSession = Depends(get_session),
) -> BillOut:
    bill = await _get_bill(session, bill_id)
    restaurant = await _restaurant_for(session, bill)

    lines, _ = await _bill_lines(session, bill.session_id, restaurant.id)
    if bill.status is PaymentStatus.COMPLETED:
        return _bill_out(restaurant, bill.session, bill, lines)

    payment = await session.scalar(
        select(Payment).where(
            Payment.bill_id == bill.id,
            Payment.gateway_ref == payload.pidx,
            Payment.method == PaymentMethod.KHALTI,
        )
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No Khalti attempt with that pidx",
        )
    if payment.status is not PaymentStatus.PENDING:
        # A superseded or already-failed pidx must never settle this bill, even
        # if Khalti later reports it Completed.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This Khalti attempt already failed or was superseded. "
                "Start a new payment from your bill."
            ),
        )

    secret = _khalti_secret(restaurant)
    try:
        data = await khalti_lookup(secret, payload.pidx)
    except GatewayError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    khalti_result = str(data.get("status") or "UNKNOWN")
    if khalti_result != "Completed":
        if khalti_result in {"User canceled", "Expired", "Refunded"}:
            payment.status = PaymentStatus.FAILED
            if bill.status is PaymentStatus.PENDING:
                bill.status = PaymentStatus.UNPAID
                bill.payment_method = None
                bill.gateway_ref = None
            await session.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Khalti reports status {khalti_result}",
        )

    try:
        paid_paisa = int(str(data.get("total_amount", "")))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Khalti returned an unreadable amount",
        ) from exc

    if paid_paisa != npr_to_paisa(bill.grand_total_npr):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Amount does not match this bill",
        )

    settled = await _settle(session, bill, payment, raw_response=data)
    return _bill_out(restaurant, settled.session, settled, lines)


# ---------------------------------------------------------------------------
# Cash at the counter
# ---------------------------------------------------------------------------
@router.post(
    "/api/staff/bills/{bill_id}/cash",
    response_model=BillOut,
    summary="Mark a CASH_COUNTER bill as paid",
)
async def mark_cash_paid(
    bill_id: uuid.UUID,
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> BillOut:
    bill = await _lock_bill(session, bill_id, restaurant_id=ctx.restaurant_id)
    restaurant = await _restaurant_for(session, bill)
    if bill.status is PaymentStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Bill is already paid"
        )
    # Never take cash while a gateway attempt may still complete: the diner
    # could be paying on their phone at the same moment. This refuses a fresh
    # attempt and reconciles an older one (settling the bill if it was paid).
    await _guard_gateway_attempt(session, bill, restaurant)

    now = datetime.now(UTC)
    payment = Payment(
        restaurant_id=restaurant.id,
        bill_id=bill.id,
        method=PaymentMethod.CASH_COUNTER,
        amount_npr=bill.grand_total_npr,
        gateway_ref=None,
        status=PaymentStatus.COMPLETED,
        verified_at=now,
        raw_response={"recorded_by_user_id": str(ctx.user.id)},
    )
    session.add(payment)
    await session.flush()

    _fail_pending(bill.payments)
    bill.status = PaymentStatus.COMPLETED
    bill.payment_method = PaymentMethod.CASH_COUNTER
    bill.gateway_ref = None
    bill.paid_at = now
    if bill.session is not None:
        bill.session.status = SessionStatus.PAID

    await session.commit()

    lines, _ = await _bill_lines(session, bill.session_id, restaurant.id)
    return _bill_out(restaurant, bill.session, bill, lines)
