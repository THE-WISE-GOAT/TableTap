"""One OPEN dine-in session per table, even when diners order at once.

Two phones scanning the same table QR at the same moment must end up in the
same session and the same bill. The table row lock serialises the find-or-create
and the partial unique index is the database-level backstop.
"""

from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.subscriptions import ensure_plans, new_period, sync_status
from app.db import SessionLocal
from app.models import (
    MenuCategory,
    MenuItem,
    Order,
    OrderType,
    Restaurant,
    RestaurantTable,
    SaasSubscription,
    SessionStatus,
    TableSession,
)


@pytest.fixture
async def dine_in_table() -> SimpleNamespace:
    async with SessionLocal() as session:
        restaurant = Restaurant(
            name="Race Cafe",
            slug=f"race-{uuid.uuid4().hex[:8]}",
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

        table = RestaurantTable(restaurant_id=restaurant.id, table_number="01")
        session.add(table)
        await session.flush()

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
            table_id=table.id,
            token=table.qr_token,
            item_id=item.id,
        )


async def test_concurrent_first_orders_share_one_session(
    client, dine_in_table
) -> None:
    payload = {
        "mode": "dine_in",
        "table_token": dine_in_table.token,
        "items": [{"menu_item_id": str(dine_in_table.item_id), "quantity": 1}],
    }

    responses = await asyncio.gather(
        client.post(f"/api/public/r/{dine_in_table.slug}/orders", json=payload),
        client.post(f"/api/public/r/{dine_in_table.slug}/orders", json=payload),
    )

    assert [response.status_code for response in responses] == [201, 201]
    session_ids = {response.json()["session_id"] for response in responses}
    assert len(session_ids) == 1

    async with SessionLocal() as session:
        sessions = list(
            await session.scalars(
                select(TableSession).where(
                    TableSession.restaurant_id == dine_in_table.restaurant_id,
                    TableSession.table_id == dine_in_table.table_id,
                )
            )
        )
        orders = list(
            await session.scalars(
                select(Order).where(
                    Order.restaurant_id == dine_in_table.restaurant_id
                )
            )
        )

    assert len(sessions) == 1
    assert sessions[0].status is SessionStatus.OPEN
    assert len(orders) == 2
    assert {order.session_id for order in orders} == {sessions[0].id}


async def test_second_diner_attaches_to_the_open_session(
    client, dine_in_table
) -> None:
    payload = {
        "mode": "dine_in",
        "table_token": dine_in_table.token,
        "items": [{"menu_item_id": str(dine_in_table.item_id), "quantity": 2}],
    }

    first = await client.post(
        f"/api/public/r/{dine_in_table.slug}/orders", json=payload
    )
    second = await client.post(
        f"/api/public/r/{dine_in_table.slug}/orders", json=payload
    )

    assert first.status_code == second.status_code == 201
    assert first.json()["session_id"] == second.json()["session_id"]
    async with SessionLocal() as session:
        sessions = list(
            await session.scalars(
                select(TableSession).where(
                    TableSession.table_id == dine_in_table.table_id
                )
            )
        )
    assert len(sessions) == 1


async def test_database_rejects_a_second_open_session(dine_in_table) -> None:
    async with SessionLocal() as session:
        session.add(
            TableSession(
                restaurant_id=dine_in_table.restaurant_id,
                table_id=dine_in_table.table_id,
                order_type=OrderType.DINE_IN,
            )
        )
        await session.commit()

    async with SessionLocal() as session:
        session.add(
            TableSession(
                restaurant_id=dine_in_table.restaurant_id,
                table_id=dine_in_table.table_id,
                order_type=OrderType.DINE_IN,
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()


async def test_a_closed_session_frees_the_table(dine_in_table) -> None:
    async with SessionLocal() as session:
        first = TableSession(
            restaurant_id=dine_in_table.restaurant_id,
            table_id=dine_in_table.table_id,
            order_type=OrderType.DINE_IN,
        )
        session.add(first)
        await session.commit()
        first_id = first.id

    async with SessionLocal() as session:
        stored = await session.get(TableSession, first_id)
        assert stored is not None
        stored.status = SessionStatus.PAID
        await session.commit()

    async with SessionLocal() as session:
        session.add(
            TableSession(
                restaurant_id=dine_in_table.restaurant_id,
                table_id=dine_in_table.table_id,
                order_type=OrderType.DINE_IN,
            )
        )
        await session.commit()

    async with SessionLocal() as session:
        sessions = list(
            await session.scalars(
                select(TableSession).where(
                    TableSession.table_id == dine_in_table.table_id
                )
            )
        )
    assert len(sessions) == 2
