"""TableTap schema: strict ``restaurant_id`` multi-tenancy.

Conventions
-----------
* **Every tenant-owned table carries a non-null ``restaurant_id``** with
  ``ON DELETE CASCADE`` from ``restaurants`` (except ``users``, which cascade
  too) — including child tables such as ``order_items`` and ``payments`` that
  could otherwise be reached only through a parent. A query that forgets the
  tenant filter is still one join away from another restaurant's data, so the
  API layer always filters on it explicitly; the column makes that possible and
  makes the omission visible in review.
* **Money is ``Numeric(10, 2)`` in NPR**, never float. 99999999.99 is the
  largest representable bill; rounding happens once, server-side, at billing
  time (see ``app/core/money.py``).
* **Immutability where it matters:** ``order_items.item_snapshot`` freezes the
  dish name, base price, chosen spice, modifiers, dietary flags and line total
  at the moment of ordering. Editing the menu tomorrow cannot rewrite
  yesterday's bill.
* Snake_case column names, uppercase enum labels (``ADMIN``, ``DINE_IN``, …).

Cross-tenant references are prevented in the API by always deriving the tenant
from the resolved restaurant and using it as a query argument. PostgreSQL row
level security can be layered on later with the same column.
"""

from __future__ import annotations

import enum
import secrets
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------
class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    STAFF = "STAFF"


class OrderType(str, enum.Enum):
    DINE_IN = "DINE_IN"
    TAKEAWAY = "TAKEAWAY"


class SessionStatus(str, enum.Enum):
    OPEN = "OPEN"
    BILL_REQUESTED = "BILL_REQUESTED"
    PAID = "PAID"
    CLOSED = "CLOSED"


class OrderStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    READY = "READY"
    SERVED = "SERVED"
    CANCELLED = "CANCELLED"


class SelectionType(str, enum.Enum):
    SINGLE = "SINGLE"
    MULTI = "MULTI"


class PaymentMethod(str, enum.Enum):
    ESEWA = "ESEWA"
    KHALTI = "KHALTI"
    CASH_COUNTER = "CASH_COUNTER"


class PaymentStatus(str, enum.Enum):
    UNPAID = "UNPAID"
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class SubscriptionStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    GRACE_PERIOD = "GRACE_PERIOD"
    SUSPENDED = "SUSPENDED"
    EXPIRED = "EXPIRED"


class SaasPaymentMethod(str, enum.Enum):
    BANK_TRANSFER = "BANK_TRANSFER"
    ESEWA_QR = "ESEWA_QR"
    KHALTI_QR = "KHALTI_QR"
    CASH = "CASH"


class SaasPaymentStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


def _enum(enum_cls: type[enum.Enum], name: str) -> SAEnum:
    """Store the enum's value (uppercase label), not its Python name."""
    return SAEnum(
        enum_cls,
        name=name,
        values_callable=lambda members: [member.value for member in members],
    )


# ---------------------------------------------------------------------------
# Mixins
# ---------------------------------------------------------------------------
class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


# ---------------------------------------------------------------------------
# Tenant
# ---------------------------------------------------------------------------
class Restaurant(TimestampMixin, Base):
    """A tenant. ``slug`` is the public identity in every customer URL."""

    __tablename__ = "restaurants"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_restaurants_slug"),
        CheckConstraint(
            "vat_percent >= 0 AND vat_percent <= 100",
            name="ck_restaurants_vat_percent",
        ),
        CheckConstraint(
            "service_charge_percent >= 0 AND service_charge_percent <= 100",
            name="ck_restaurants_service_charge_percent",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    address: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(24))
    currency: Mapped[str] = mapped_column(String(3), default="NPR", nullable=False)
    vat_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("13.00"), server_default=text("13.00"), nullable=False
    )
    service_charge_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00"), server_default=text("0.00"), nullable=False
    )
    # Starter-pack branding. The customer app can theme itself from these; the
    # receipt header/footer are printed on staff screens and exports.
    primary_color: Mapped[str] = mapped_column(
        String(9), default="#c2410c", server_default=text("'#c2410c'"), nullable=False
    )
    accent_color: Mapped[str] = mapped_column(
        String(9), default="#0f766e", server_default=text("'#0f766e'"), nullable=False
    )
    # A URL once the owner uploads a logo; NULL renders a monogram placeholder.
    logo_url: Mapped[str | None] = mapped_column(String(500))
    receipt_header: Mapped[str | None] = mapped_column(String(160))
    receipt_footer: Mapped[str | None] = mapped_column(String(240))
    # Which starter pack provisioned the menu, e.g. "fast-food".
    starter_template: Mapped[str | None] = mapped_column(String(32))
    # Per-tenant gateway credentials. ``*_secret_key`` values are write-only
    # through the API (``*_set`` booleans are returned, never the value). They
    # are plain text at rest today and must be wrapped with a KMS before a
    # production launch — see the security section of the README.
    esewa_product_code: Mapped[str | None] = mapped_column(String(64))
    esewa_secret_key: Mapped[str | None] = mapped_column(Text)
    khalti_secret_key: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )

    users: Mapped[list["User"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )
    tables: Mapped[list["RestaurantTable"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )
    categories: Mapped[list["MenuCategory"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )
    subscription: Mapped["SaasSubscription | None"] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan", uselist=False
    )


# ---------------------------------------------------------------------------
# Staff
# ---------------------------------------------------------------------------
class User(TimestampMixin, Base):
    """Staff login. Customers are anonymous and never have a row here."""

    __tablename__ = "users"
    # One login email identifies exactly one restaurant. Sign-in needs no
    # tenant selector, and an owner cannot silently share an identity across
    # two tenants (which would make "which restaurant is this token for?"
    # ambiguous).
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        Index("ix_users_restaurant_role", "restaurant_id", "role"),
        Index("ix_users_restaurant_active", "restaurant_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    # Optional profile picture under /uploads; NULL renders a monogram.
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    # Bumped on every password change or reset. Tokens carry the value they
    # were minted with, so an old token stops working on its next request.
    token_version: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    role: Mapped[UserRole] = mapped_column(
        _enum(UserRole, "user_role"), default=UserRole.STAFF, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )

    restaurant: Mapped[Restaurant] = relationship(back_populates="users")


# ---------------------------------------------------------------------------
# Tables and QR
# ---------------------------------------------------------------------------
class RestaurantTable(TimestampMixin, Base):
    """A physical table. ``qr_token`` is the unguessable part of its QR URL."""

    __tablename__ = "restaurant_tables"
    __table_args__ = (
        UniqueConstraint(
            "restaurant_id", "table_number", name="uq_tables_restaurant_number"
        ),
        Index("ix_tables_restaurant_active", "restaurant_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    table_number: Mapped[str] = mapped_column(String(16), nullable=False)  # "01", "TA"
    label: Mapped[str | None] = mapped_column(String(60))  # "Rooftop 4"
    # 24 random bytes (~192 bits) — not derivable from the table number, and
    # rotatable to invalidate every printed copy of one table's QR.
    qr_token: Mapped[str] = mapped_column(
        String(64),
        default=lambda: secrets.token_urlsafe(24),
        unique=True,
        index=True,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    # The takeaway counter is a table row so it appears in the table/QR list,
    # but its QR opens the takeaway menu instead of a dine-in session.
    is_takeaway: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )

    restaurant: Mapped[Restaurant] = relationship(back_populates="tables")


# ---------------------------------------------------------------------------
# Menu
# ---------------------------------------------------------------------------
class MenuCategory(TimestampMixin, Base):
    __tablename__ = "menu_categories"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "name", name="uq_categories_restaurant_name"),
        Index("ix_categories_restaurant_sort", "restaurant_id", "sort_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    name_ne: Mapped[str | None] = mapped_column(String(80))
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )

    restaurant: Mapped[Restaurant] = relationship(back_populates="categories")
    items: Mapped[list["MenuItem"]] = relationship(
        back_populates="category", cascade="all, delete-orphan"
    )


class MenuItem(TimestampMixin, Base):
    __tablename__ = "menu_items"
    __table_args__ = (
        CheckConstraint("base_price_npr >= 0", name="ck_menu_items_price_non_negative"),
        Index("ix_menu_items_restaurant_category", "restaurant_id", "category_id"),
        Index("ix_menu_items_restaurant_available", "restaurant_id", "is_available"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("menu_categories.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ne: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    description_ne: Mapped[str | None] = mapped_column(Text)
    base_price_npr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(500))
    # Inline 24px WebP data URL shown behind the real photo while it loads.
    image_blur_data_url: Mapped[str | None] = mapped_column(Text)
    is_available: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    # Examples: ["LACTOSE_FREE", "LOW_SUGAR", "VEGAN"].
    dietary_tags: Mapped[list[str]] = mapped_column(
        JSONB,
        default=list,
        server_default=text("'[]'::jsonb"),
        nullable=False,
    )
    # Free-form warnings shown to the diner, e.g. ["contains nuts", "gluten"].
    allergen_warnings: Mapped[list[str]] = mapped_column(
        JSONB,
        default=list,
        server_default=text("'[]'::jsonb"),
        nullable=False,
    )
    spice_customizable: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )

    category: Mapped[MenuCategory] = relationship(back_populates="items")
    modifier_groups: Mapped[list["ModifierGroup"]] = relationship(
        secondary="menu_item_modifier_groups",
        back_populates="menu_items",
        lazy="selectin",
    )

    @property
    def image_urls(self) -> dict[str, str | None] | None:
        """Responsive variants for the API (``image_url`` stays for old clients)."""
        from app.services.images import image_urls_for

        version = (
            int(self.updated_at.timestamp() * 1_000_000)
            if self.updated_at is not None
            else None
        )
        return image_urls_for(
            self.image_url, self.image_blur_data_url, version=version
        )


# ---------------------------------------------------------------------------
# Modifiers (spice levels, paid add-ons)
# ---------------------------------------------------------------------------
menu_item_modifier_groups = Table(
    "menu_item_modifier_groups",
    Base.metadata,
    Column(
        "menu_item_id",
        ForeignKey("menu_items.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "modifier_group_id",
        ForeignKey("modifier_groups.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class ModifierGroup(TimestampMixin, Base):
    """A reusable choice group, e.g. "Spice Level" or "Momo Add-ons".

    ``SINGLE`` renders radio buttons (one option); ``MULTI`` renders checkboxes
    (zero or more, bounded by ``max_selections`` when set).
    """

    __tablename__ = "modifier_groups"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "name", name="uq_modifier_groups_name"),
        CheckConstraint(
            "max_selections IS NULL OR max_selections > 0",
            name="ck_modifier_groups_max_selections",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    selection_type: Mapped[SelectionType] = mapped_column(
        _enum(SelectionType, "selection_type"), nullable=False
    )
    is_required: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    max_selections: Mapped[int | None] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )

    options: Mapped[list["ModifierOption"]] = relationship(
        back_populates="group",
        cascade="all, delete-orphan",
        order_by="ModifierOption.sort_order",
        lazy="selectin",
    )
    menu_items: Mapped[list[MenuItem]] = relationship(
        secondary=menu_item_modifier_groups, back_populates="modifier_groups"
    )


class ModifierOption(TimestampMixin, Base):
    __tablename__ = "modifier_options"
    __table_args__ = (
        UniqueConstraint("group_id", "name", name="uq_modifier_options_group_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("modifier_groups.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # Zero for free choices (No Onion, Mild); positive for paid add-ons.
    price_delta_npr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), server_default=text("0.00"), nullable=False
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    is_available: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )

    group: Mapped[ModifierGroup] = relationship(back_populates="options")


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------
class TableSession(TimestampMixin, Base):
    """One visit: a dine-in seating or a takeaway run. Bills attach here."""

    __tablename__ = "table_sessions"
    __table_args__ = (
        CheckConstraint(
            "(order_type = 'DINE_IN' AND table_id IS NOT NULL) "
            "OR (order_type = 'TAKEAWAY' AND table_id IS NULL)",
            name="ck_sessions_table_matches_order_type",
        ),
        Index("ix_sessions_restaurant_status", "restaurant_id", "status"),
        Index("ix_sessions_restaurant_created", "restaurant_id", "created_at"),
        # A table can only have one OPEN dine-in session, so two diners scanning
        # the same QR at once cannot split into two sessions (and two bills).
        # PAID/CLOSED sessions are excluded, so the table can be reused.
        Index(
            "uq_sessions_one_open_per_table",
            "restaurant_id",
            "table_id",
            unique=True,
            postgresql_where=text("status = 'OPEN' AND table_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    table_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("restaurant_tables.id", ondelete="RESTRICT")
    )
    order_type: Mapped[OrderType] = mapped_column(
        _enum(OrderType, "order_type"), nullable=False
    )
    customer_name: Mapped[str | None] = mapped_column(String(120))
    customer_phone: Mapped[str | None] = mapped_column(String(24))
    status: Mapped[SessionStatus] = mapped_column(
        _enum(SessionStatus, "session_status"),
        default=SessionStatus.OPEN,
        server_default=text("'OPEN'"),
        nullable=False,
    )

    table: Mapped[RestaurantTable | None] = relationship()
    orders: Mapped[list["Order"]] = relationship(back_populates="session")
    bill: Mapped["Bill | None"] = relationship(back_populates="session")


class Order(TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint(
            "restaurant_id", "order_number", name="uq_orders_restaurant_number"
        ),
        # A client retry (timeout, offline replay) may present the same key; the
        # endpoint returns the first order instead of creating a second one.
        # NULLs are distinct in PostgreSQL, so orders without a key are fine.
        UniqueConstraint(
            "restaurant_id",
            "idempotency_key",
            name="uq_orders_restaurant_idempotency",
        ),
        Index("ix_orders_restaurant_status", "restaurant_id", "status"),
        Index("ix_orders_restaurant_created", "restaurant_id", "created_at"),
        Index("ix_orders_session", "session_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("table_sessions.id", ondelete="RESTRICT"), nullable=False
    )
    order_number: Mapped[str] = mapped_column(String(16), nullable=False)  # "0042"
    # Client-generated dedupe key for this submission attempt; unique per tenant.
    idempotency_key: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[OrderStatus] = mapped_column(
        _enum(OrderStatus, "order_status"),
        default=OrderStatus.PENDING,
        server_default=text("'PENDING'"),
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text)

    session: Mapped[TableSession] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin"
    )


class OrderItem(Base):
    """A frozen line: the bill must never change if the menu changes.

    ``item_snapshot`` shape::

        {
          "menu_item_id": "…",
          "name": "Jhol Chicken Momo",
          "name_ne": "झोल चिकन मम",
          "base_price_npr": "260.00",
          "quantity": 2,
          "spice": "Hot",
          "modifiers": [{"group": "Momo Add-ons",
                          "name": "Extra Cheese",
                          "price_delta_npr": "80.00"}],
          "dietary_tags": ["NUT_FREE"],
          "allergen_warnings": ["gluten", "sesame"],
          "unit_price_npr": "340.00",
          "line_total_npr": "680.00"
        }
    """

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        Index("ix_order_items_order", "order_id"),
        Index("ix_order_items_restaurant", "restaurant_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    menu_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("menu_items.id", ondelete="SET NULL")
    )
    quantity: Mapped[int] = mapped_column(
        Integer, default=1, server_default=text("1"), nullable=False
    )
    item_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    order: Mapped[Order] = relationship(back_populates="items")


# ---------------------------------------------------------------------------
# Billing
# ---------------------------------------------------------------------------
class Bill(TimestampMixin, Base):
    """Server-computed bill for one session.

    ``payment_method``/``gateway_ref``/``status`` mirror the latest payment
    attempt so a cashier screen needs one query; every attempt is still
    recorded in ``payments`` for reconciliation.

    ``vat_percent``/``service_charge_percent`` are frozen when the bill is
    first created. Regenerating an unpaid bill recalculates its money from the
    session's current orders, but it must never pick up tax or service-charge
    settings edited since then.
    """

    __tablename__ = "bills"
    __table_args__ = (
        UniqueConstraint("session_id", name="uq_bills_session"),
        CheckConstraint("subtotal_npr >= 0", name="ck_bills_subtotal_non_negative"),
        CheckConstraint("discount_npr >= 0", name="ck_bills_discount_non_negative"),
        CheckConstraint(
            "service_charge_npr >= 0", name="ck_bills_service_charge_non_negative"
        ),
        CheckConstraint("vat_npr >= 0", name="ck_bills_vat_non_negative"),
        CheckConstraint(
            "grand_total_npr >= 0", name="ck_bills_grand_total_non_negative"
        ),
        Index("ix_bills_restaurant_status", "restaurant_id", "status"),
        Index("ix_bills_restaurant_created", "restaurant_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("table_sessions.id", ondelete="RESTRICT"), nullable=False
    )
    subtotal_npr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    discount_npr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), server_default=text("0.00"), nullable=False
    )
    service_charge_npr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), server_default=text("0.00"), nullable=False
    )
    vat_npr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), server_default=text("0.00"), nullable=False
    )
    grand_total_npr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    # The rates applied when this bill was created (NULL only on rows written
    # before the snapshot existed; those adopt today's rates once).
    vat_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    service_charge_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    status: Mapped[PaymentStatus] = mapped_column(
        _enum(PaymentStatus, "payment_status"),
        default=PaymentStatus.UNPAID,
        server_default=text("'UNPAID'"),
        nullable=False,
    )
    payment_method: Mapped[PaymentMethod | None] = mapped_column(
        _enum(PaymentMethod, "payment_method")
    )
    gateway_ref: Mapped[str | None] = mapped_column(String(128))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    session: Mapped[TableSession] = relationship(back_populates="bill")
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="bill", cascade="all, delete-orphan", lazy="selectin"
    )


class Payment(Base):
    """One gateway/cash attempt. Never trust a redirect without verification."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount_npr > 0", name="ck_payments_amount_positive"),
        Index("ix_payments_restaurant_created", "restaurant_id", "created_at"),
        Index("ix_payments_bill", "bill_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    bill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bills.id", ondelete="CASCADE"), nullable=False
    )
    method: Mapped[PaymentMethod] = mapped_column(
        _enum(PaymentMethod, "payment_method"), nullable=False
    )
    amount_npr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # eSewa transaction_uuid or Khalti pidx; NULL for cash. Unique so a
    # gateway reference can never settle two bills.
    gateway_ref: Mapped[str | None] = mapped_column(String(128), unique=True)
    status: Mapped[PaymentStatus] = mapped_column(
        _enum(PaymentStatus, "payment_status"),
        default=PaymentStatus.PENDING,
        server_default=text("'PENDING'"),
        nullable=False,
    )
    raw_response: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    bill: Mapped[Bill] = relationship(back_populates="payments")


# ---------------------------------------------------------------------------
# Platform operator (TableTap staff, not a restaurant's staff)
# ---------------------------------------------------------------------------
class PlatformAdmin(Base):
    """A TableTap operator who manages tenants and subscription revenue.

    Deliberately a separate table from ``users``: a platform admin has no
    ``restaurant_id``, is never tenant-scoped, and signs in through
    ``/api/superadmin/auth`` with a ``scope=superadmin`` token. The tenant
    guards reject that scope and the superadmin guard rejects ``scope=staff``,
    so the two identities can never be confused for one another.
    """

    __tablename__ = "platform_admins"
    __table_args__ = (
        UniqueConstraint("email", name="uq_platform_admins_email"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    # See ``User.token_version``; a password reset ends other sessions.
    token_version: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# ---------------------------------------------------------------------------
# SaaS subscriptions (TableTap's own revenue, never a diner's bill)
# ---------------------------------------------------------------------------
class SubscriptionPlan(TimestampMixin, Base):
    """A sellable term of service, priced in NPR (B2B, not menu prices)."""

    __tablename__ = "subscription_plans"
    __table_args__ = (
        UniqueConstraint("code", name="uq_subscription_plans_code"),
        CheckConstraint("duration_days > 0", name="ck_subscription_plans_duration"),
        CheckConstraint("price_npr >= 0", name="ck_subscription_plans_price"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    code: Mapped[str] = mapped_column(String(8), nullable=False)  # 1M, 3M, 6M, 1Y
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    price_npr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )


class SaasSubscription(TimestampMixin, Base):
    """The current paid term of one restaurant.

    One row per restaurant (extending a term rewrites this row); the money
    trail lives in ``saas_payments``. ``manual_cutoff`` is the Superadmin's
    instant switch and always wins over the dates. ``grace_ends_at`` is the
    end of the read-only/settlement window after ``ends_at``.
    """

    __tablename__ = "saas_subscriptions"
    __table_args__ = (
        UniqueConstraint("restaurant_id", name="uq_saas_subscriptions_restaurant"),
        CheckConstraint("ends_at > starts_at", name="ck_saas_subscriptions_period"),
        CheckConstraint(
            "grace_ends_at >= ends_at", name="ck_saas_subscriptions_grace"
        ),
        Index("ix_saas_subscriptions_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_plans.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[SubscriptionStatus] = mapped_column(
        _enum(SubscriptionStatus, "saas_subscription_status"),
        default=SubscriptionStatus.ACTIVE,
        server_default=text("'ACTIVE'"),
        nullable=False,
    )
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    grace_ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    manual_cutoff: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )

    restaurant: Mapped[Restaurant] = relationship(back_populates="subscription")
    plan: Mapped[SubscriptionPlan] = relationship(lazy="joined")


class SaasPayment(TimestampMixin, Base):
    """A renewal claim waiting for (or already through) review.

    This is the SaaS ledger, completely separate from ``payments`` (a diner
    paying their food bill). Amounts come from the plan server-side; the
    restaurant owner supplies only the method and a transfer reference.
    """

    __tablename__ = "saas_payments"
    __table_args__ = (
        CheckConstraint("amount_npr >= 0", name="ck_saas_payments_amount"),
        Index("ix_saas_payments_restaurant_created", "restaurant_id", "created_at"),
        Index("ix_saas_payments_status_created", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("saas_subscriptions.id", ondelete="SET NULL")
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_plans.id", ondelete="RESTRICT"), nullable=False
    )
    amount_npr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    payment_method: Mapped[SaasPaymentMethod] = mapped_column(
        _enum(SaasPaymentMethod, "saas_payment_method"), nullable=False
    )
    reference_code: Mapped[str] = mapped_column(String(120), nullable=False)
    proof_image_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[SaasPaymentStatus] = mapped_column(
        _enum(SaasPaymentStatus, "saas_payment_status"),
        default=SaasPaymentStatus.PENDING,
        server_default=text("'PENDING'"),
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("platform_admins.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    plan: Mapped[SubscriptionPlan] = relationship(lazy="joined")
    restaurant: Mapped[Restaurant] = relationship(lazy="joined")
    reviewer: Mapped[PlatformAdmin | None] = relationship(lazy="joined")
    subscription: Mapped[SaasSubscription | None] = relationship()
