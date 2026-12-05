"""Shared fixtures for the backend payment tests.

They need PostgreSQL: the schema uses JSONB, UUID and row locks that SQLite
cannot model. Point ``TEST_DATABASE_URL`` at a server where the ``*_test``
database may be dropped and recreated::

    TEST_DATABASE_URL=postgresql+asyncpg://tabletap:...@localhost:55432/tabletap_test \
        pytest

No test talks to eSewa or Khalti; each one monkeypatches the adapter it needs.
"""

from __future__ import annotations

import asyncio
import os
import re
import uuid
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import asyncpg
import httpx
import pytest
from sqlalchemy.engine import make_url

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://tabletap:tabletap_dev_password@localhost:55432/tabletap_test",
)
# app.db builds its engine at import time, so the URL has to be in place before
# any application module is imported.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from app.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Bill,
    Order,
    OrderType,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Restaurant,
    RestaurantTable,
    TableSession,
)


async def _recreate_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    name = url.database or ""
    if not re.fullmatch(r"[A-Za-z0-9_]+_test", name):
        raise RuntimeError(f"refusing to recreate non-test database {name!r}")

    connection = await asyncpg.connect(
        user=url.username,
        password=url.password or "",
        host=url.host or "localhost",
        port=url.port or 5432,
        database="postgres",
    )
    try:
        await connection.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        await connection.execute(f'CREATE DATABASE "{name}"')
    finally:
        await connection.close()


async def _create_schema() -> None:
    from app.db import Base, engine
    import app.models  # noqa: F401  (registers every table)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[None]:
    """A throwaway database with the real schema, created once per run."""
    asyncio.run(_recreate_database())
    asyncio.run(_create_schema())
    yield


@pytest.fixture(autouse=True)
async def _dispose_engine() -> AsyncIterator[None]:
    """Drop pooled connections so every test can own its event loop."""
    yield
    from app.db import engine

    await engine.dispose()


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    from app.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as http:
        yield http


@pytest.fixture
async def bill() -> SimpleNamespace:
    """A tenant with one open dine-in session and one unpaid bill."""
    total = Decimal("1073.50")
    async with SessionLocal() as session:
        restaurant = Restaurant(
            name="Test Kitchen",
            slug=f"test-{uuid.uuid4().hex[:10]}",
            esewa_product_code="EPAYTEST",
            esewa_secret_key="esewa-test-secret",
            khalti_secret_key="khalti-test-secret",
            vat_percent=Decimal("13.00"),
            service_charge_percent=Decimal("0.00"),
        )
        session.add(restaurant)
        await session.flush()

        table = RestaurantTable(restaurant_id=restaurant.id, table_number="01")
        session.add(table)
        await session.flush()

        dining = TableSession(
            restaurant_id=restaurant.id,
            table_id=table.id,
            order_type=OrderType.DINE_IN,
        )
        session.add(dining)
        await session.flush()

        session.add(
            Order(
                restaurant_id=restaurant.id,
                session_id=dining.id,
                order_number="0001",
            )
        )
        await session.flush()

        stored = Bill(
            restaurant_id=restaurant.id,
            session_id=dining.id,
            subtotal_npr=Decimal("950.00"),
            vat_npr=Decimal("123.50"),
            grand_total_npr=total,
            status=PaymentStatus.UNPAID,
        )
        session.add(stored)
        await session.commit()

        return SimpleNamespace(
            restaurant_id=restaurant.id,
            session_id=dining.id,
            bill_id=stored.id,
            total=total,
        )


@pytest.fixture
def add_payment(bill: SimpleNamespace):
    """Insert a gateway attempt, optionally backdated past the retry window."""

    async def _add(
        method: PaymentMethod,
        reference: str,
        *,
        status: PaymentStatus = PaymentStatus.PENDING,
        age_seconds: int = 0,
    ) -> uuid.UUID:
        async with SessionLocal() as session:
            stored = await session.get(Bill, bill.bill_id)
            assert stored is not None
            payment = Payment(
                restaurant_id=bill.restaurant_id,
                bill_id=bill.bill_id,
                method=method,
                amount_npr=bill.total,
                gateway_ref=reference,
                status=status,
            )
            if age_seconds:
                payment.created_at = datetime.now(UTC) - timedelta(
                    seconds=age_seconds
                )
            session.add(payment)
            if status is PaymentStatus.PENDING:
                stored.status = PaymentStatus.PENDING
                stored.payment_method = method
                stored.gateway_ref = reference
            await session.commit()
            return payment.id

    return _add
