"""Order idempotency: a retried submission must not cook the food twice.

The browser sends a stable key per cart attempt. A replay returns the first
order (200), never a second one, and never a duplicate kitchen event. The race
where two identical requests both pass the initial lookup is covered by the
unique constraint and the IntegrityError fallback.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select

import app.api.orders as orders_api
from app.core.subscriptions import ensure_plans, new_period, sync_status
from app.db import SessionLocal
from app.models import (
    MenuCategory,
    MenuItem,
    Order,
    OrderItem,
    OrderStatus,
    OrderType,
    Restaurant,
    SaasSubscription,
    SessionStatus,
    TableSession,
)


@pytest.fixture
async def menu() -> SimpleNamespace:
    async with SessionLocal() as session:
        restaurant = Restaurant(
            name="Idempotent Cafe",
            slug=f"idem-{uuid.uuid4().hex[:8]}",
        )
        session.add(restaurant)
        await session.flush()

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

        category = MenuCategory(restaurant_id=restaurant.id, name="Momo")
        session.add(category)
        await session.flush()

        item = MenuItem(
            restaurant_id=restaurant.id,
            category_id=category.id,
            name="Steam Momo",
            base_price_npr=Decimal("250.00"),
        )
        session.add(item)
        await session.commit()

        return SimpleNamespace(
            slug=restaurant.slug,
            restaurant_id=restaurant.id,
            item_id=item.id,
        )


def _payload(menu: SimpleNamespace, key: str | None) -> dict:
    payload: dict = {
        "mode": "takeaway",
        # Takeaway now needs a reachable contact; a checkout without one is
        # rejected by the schema before the handler runs.
        "customer_name": "Test Guest",
        "customer_phone": "9812345678",
        "items": [{"menu_item_id": str(menu.item_id), "quantity": 2}],
    }
    if key is not None:
        payload["idempotency_key"] = key
    return payload


async def _orders(restaurant_id: uuid.UUID) -> list[Order]:
    async with SessionLocal() as session:
        return list(
            await session.scalars(
                select(Order).where(Order.restaurant_id == restaurant_id)
            )
        )


async def _seed_order(menu: SimpleNamespace, key: str) -> uuid.UUID:
    async with SessionLocal() as session:
        dining = TableSession(
            restaurant_id=menu.restaurant_id,
            order_type=OrderType.TAKEAWAY,
            status=SessionStatus.OPEN,
        )
        session.add(dining)
        await session.flush()

        order = Order(
            restaurant_id=menu.restaurant_id,
            session_id=dining.id,
            order_number="0001",
            idempotency_key=key,
            status=OrderStatus.PENDING,
        )
        session.add(order)
        await session.commit()
        return order.id


async def test_replay_returns_the_first_order_without_a_second_event(
    client, menu, monkeypatch
) -> None:
    events: list[str] = []
    monkeypatch.setattr(
        "app.api.orders.broker.publish",
        lambda *args, **_kwargs: events.append(args[1]),
    )

    key = str(uuid.uuid4())
    first = await client.post(
        f"/api/public/r/{menu.slug}/orders", json=_payload(menu, key)
    )
    assert first.status_code == 201
    created = first.json()
    assert created["item_count"] == 2

    replay = await client.post(
        f"/api/public/r/{menu.slug}/orders", json=_payload(menu, key)
    )
    assert replay.status_code == 200
    assert replay.json()["id"] == created["id"]
    assert replay.json()["order_number"] == created["order_number"]

    # One order, one line, one kitchen event.
    orders = await _orders(menu.restaurant_id)
    assert len(orders) == 1
    async with SessionLocal() as session:
        lines = list(
            await session.scalars(
                select(OrderItem).where(OrderItem.order_id == orders[0].id)
            )
        )
    assert len(lines) == 1
    assert events == ["order.created"]


async def test_a_new_key_creates_a_new_order(client, menu) -> None:
    first = await client.post(
        f"/api/public/r/{menu.slug}/orders",
        json=_payload(menu, str(uuid.uuid4())),
    )
    second = await client.post(
        f"/api/public/r/{menu.slug}/orders",
        json=_payload(menu, str(uuid.uuid4())),
    )

    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert len(await _orders(menu.restaurant_id)) == 2


async def test_orders_without_a_key_behave_as_before(client, menu) -> None:
    first = await client.post(
        f"/api/public/r/{menu.slug}/orders", json=_payload(menu, None)
    )
    second = await client.post(
        f"/api/public/r/{menu.slug}/orders", json=_payload(menu, None)
    )

    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]


async def test_a_too_long_key_is_refused(client, menu) -> None:
    response = await client.post(
        f"/api/public/r/{menu.slug}/orders", json=_payload(menu, "k" * 65)
    )

    assert response.status_code == 422
    assert await _orders(menu.restaurant_id) == []


async def test_integrity_error_race_falls_back_to_the_winner(
    client, menu, monkeypatch
) -> None:
    key = str(uuid.uuid4())
    winner_id = await _seed_order(menu, key)

    events: list[str] = []
    monkeypatch.setattr(
        "app.api.orders.broker.publish",
        lambda *args, **_kwargs: events.append(args[1]),
    )

    real_lookup = orders_api._existing_order
    calls = {"count": 0}

    async def miss_first(session, restaurant_id, idempotency_key):
        calls["count"] += 1
        if calls["count"] == 1:
            # Simulate the race: the pre-check sees nothing, the unique
            # constraint then rejects the duplicate insert.
            return None
        return await real_lookup(session, restaurant_id, idempotency_key)

    monkeypatch.setattr(orders_api, "_existing_order", miss_first)

    response = await client.post(
        f"/api/public/r/{menu.slug}/orders", json=_payload(menu, key)
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(winner_id)
    assert len(await _orders(menu.restaurant_id)) == 1
    assert events == []
