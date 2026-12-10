"""Admin menu builder: categories, items, WebP images and modifier groups.

Modifier groups are restaurant-level and reusable — "Momo Add-ons" is attached
to every momo, and its price deltas live in one place. Items choose groups by id,
so editing "Extra Cheese" updates it everywhere at once.

Assignment is always per item. A group never reaches a dish because its
category uses it. The "Spice Level" group is special only in that
``spice_customizable`` mirrors it: a dish takes a heat choice when, and only
when, the admin ticks that group on the dish.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from app.api.deps import (
    AuthContext,
    assert_same_tenant,
    get_active_restaurant,
    require_admin,
)
from app.core.config import settings
from app.core.menu_spec import is_spice_group
from app.db import get_session
from app.models import (
    MenuCategory,
    MenuItem,
    ModifierGroup,
    ModifierOption,
    Restaurant,
    SelectionType,
)
from app.schemas import ItemImageUrlsOut
from app.services.images import (
    ALLOWED_IMAGE_TYPES,
    MAX_UPLOAD_BYTES,
    ImageError,
    delete_item_images,
    process_and_store_image,
)

router = APIRouter(tags=["admin-menu"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class AdminOptionOut(BaseModel):
    id: uuid.UUID
    name: str
    price_delta_npr: Decimal
    is_default: bool
    is_available: bool
    sort_order: int


class AdminGroupOut(BaseModel):
    id: uuid.UUID
    name: str
    selection_type: str
    is_required: bool
    max_selections: int | None
    sort_order: int
    options: list[AdminOptionOut]
    item_count: int


class AdminItemOut(BaseModel):
    id: uuid.UUID
    category_id: uuid.UUID
    name: str
    name_ne: str | None
    description: str | None
    description_ne: str | None
    base_price_npr: Decimal
    image_url: str | None
    image_urls: ItemImageUrlsOut | None = None
    is_available: bool
    dietary_tags: list[str]
    allergen_warnings: list[str]
    spice_customizable: bool
    modifier_group_ids: list[uuid.UUID]


class AdminCategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    name_ne: str | None
    sort_order: int
    items: list[AdminItemOut]


class AdminMenuOut(BaseModel):
    categories: list[AdminCategoryOut]
    modifier_groups: list[AdminGroupOut]


class CategoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    name_ne: str | None = Field(default=None, max_length=80)
    sort_order: int = Field(default=0, ge=0, le=9999)


class CategoryPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=80)
    name_ne: str | None = Field(default=None, max_length=80)
    sort_order: int | None = Field(default=None, ge=0, le=9999)


def _clean_tags(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    for value in values:
        tag = value.strip().upper().replace(" ", "_").replace("-", "_")
        if not tag:
            continue
        if len(tag) > 40:
            raise ValueError("Dietary tags must be 40 characters or fewer")
        if tag not in cleaned:
            cleaned.append(tag)
    if len(cleaned) > 12:
        raise ValueError("At most 12 dietary tags per item")
    return cleaned


class ItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: uuid.UUID
    name: str = Field(min_length=1, max_length=120)
    name_ne: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    description_ne: str | None = Field(default=None, max_length=2000)
    base_price_npr: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    is_available: bool = True
    dietary_tags: list[str] = Field(default_factory=list)
    allergen_warnings: list[str] = Field(default_factory=list, max_length=20)
    spice_customizable: bool = False
    modifier_group_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    _tags = field_validator("dietary_tags")(_clean_tags)


class ItemPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    name_ne: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    description_ne: str | None = Field(default=None, max_length=2000)
    base_price_npr: Decimal | None = Field(
        default=None, ge=0, max_digits=10, decimal_places=2
    )
    is_available: bool | None = None
    dietary_tags: list[str] | None = None
    allergen_warnings: list[str] | None = Field(default=None, max_length=20)
    spice_customizable: bool | None = None
    modifier_group_ids: list[uuid.UUID] | None = Field(
        default=None, max_length=20
    )

    @field_validator("dietary_tags")
    @classmethod
    def _validate_tags(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _clean_tags(value)


class GroupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    selection_type: SelectionType
    is_required: bool = False
    max_selections: int | None = Field(default=None, ge=1, le=20)
    sort_order: int = Field(default=0, ge=0, le=9999)


class GroupPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=80)
    selection_type: SelectionType | None = None
    is_required: bool | None = None
    max_selections: int | None = Field(default=None, ge=1, le=20)
    sort_order: int | None = Field(default=None, ge=0, le=9999)


class OptionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    price_delta_npr: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=10, decimal_places=2
    )
    is_default: bool = False
    is_available: bool = True
    sort_order: int = Field(default=0, ge=0, le=9999)


class OptionPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=80)
    price_delta_npr: Decimal | None = Field(
        default=None, ge=0, max_digits=10, decimal_places=2
    )
    is_default: bool | None = None
    is_available: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _item_out(item: MenuItem) -> AdminItemOut:
    return AdminItemOut(
        id=item.id,
        category_id=item.category_id,
        name=item.name,
        name_ne=item.name_ne,
        description=item.description,
        description_ne=item.description_ne,
        base_price_npr=item.base_price_npr,
        image_url=item.image_url,
        image_urls=item.image_urls,
        is_available=item.is_available,
        dietary_tags=list(item.dietary_tags or []),
        allergen_warnings=list(item.allergen_warnings or []),
        spice_customizable=item.spice_customizable,
        modifier_group_ids=[group.id for group in item.modifier_groups],
    )


def _group_out(group: ModifierGroup) -> AdminGroupOut:
    return AdminGroupOut(
        id=group.id,
        name=group.name,
        selection_type=group.selection_type.value,
        is_required=group.is_required,
        max_selections=group.max_selections,
        sort_order=group.sort_order,
        options=[
            AdminOptionOut(
                id=option.id,
                name=option.name,
                price_delta_npr=option.price_delta_npr,
                is_default=option.is_default,
                is_available=option.is_available,
                sort_order=option.sort_order,
            )
            for option in group.options
        ],
        item_count=len(group.menu_items),
    )


def _category_out(category: MenuCategory) -> AdminCategoryOut:
    return AdminCategoryOut(
        id=category.id,
        name=category.name,
        name_ne=category.name_ne,
        sort_order=category.sort_order,
        items=[_item_out(item) for item in sorted(category.items, key=lambda i: i.name)],
    )


async def _load_item(
    session: AsyncSession, restaurant: Restaurant, item_id: uuid.UUID
) -> MenuItem:
    item = await session.scalar(
        select(MenuItem)
        .where(MenuItem.id == item_id, MenuItem.restaurant_id == restaurant.id)
        .options(selectinload(MenuItem.modifier_groups))
        # Mutations refresh the same identity-mapped instance; without this a
        # just-attached group would still read as an empty list.
        .execution_options(populate_existing=True)
    )
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found"
        )
    return item


async def _load_group(
    session: AsyncSession, restaurant: Restaurant, group_id: uuid.UUID
) -> ModifierGroup:
    group = await session.scalar(
        select(ModifierGroup)
        .where(
            ModifierGroup.id == group_id,
            ModifierGroup.restaurant_id == restaurant.id,
        )
        .options(
            selectinload(ModifierGroup.options),
            selectinload(ModifierGroup.menu_items),
        )
        .execution_options(populate_existing=True)
    )
    if group is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Modifier group not found"
        )
    return group


async def _load_category(
    session: AsyncSession, restaurant: Restaurant, category_id: uuid.UUID
) -> MenuCategory:
    category = await session.scalar(
        select(MenuCategory)
        .where(
            MenuCategory.id == category_id,
            MenuCategory.restaurant_id == restaurant.id,
        )
        .execution_options(populate_existing=True)
    )
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
        )
    return category


async def _resolve_groups(
    session: AsyncSession, restaurant: Restaurant, group_ids: list[uuid.UUID]
) -> list[ModifierGroup]:
    unique = list(dict.fromkeys(group_ids))
    if not unique:
        return []
    groups = (
        await session.scalars(
            select(ModifierGroup).where(
                ModifierGroup.restaurant_id == restaurant.id,
                ModifierGroup.id.in_(unique),
            )
        )
    ).all()
    if len(groups) != len(unique):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One or more modifier groups do not belong to this restaurant",
        )
    return list(groups)


async def _tenant_spice_groups(
    session: AsyncSession, restaurant: Restaurant
) -> list[ModifierGroup]:
    groups = (
        await session.scalars(
            select(ModifierGroup).where(ModifierGroup.restaurant_id == restaurant.id)
        )
    ).all()
    return [group for group in groups if is_spice_group(group.name)]


async def _assign_item_groups(
    session: AsyncSession,
    restaurant: Restaurant,
    item: MenuItem,
    group_ids: list[uuid.UUID],
    spice_customizable: bool | None,
) -> None:
    """Set one item's groups and keep its spice flag in lockstep.

    ``None`` derives the flag from the groups the admin ticked. ``True`` also
    attaches the restaurant's spice group when it was omitted. ``False`` removes
    any spice group, so a burger, drink or dessert cannot keep a heat choice by
    accident.
    """
    groups = await _resolve_groups(session, restaurant, group_ids)
    if spice_customizable is False:
        groups = [group for group in groups if not is_spice_group(group.name)]
    elif spice_customizable is True and not any(
        is_spice_group(group.name) for group in groups
    ):
        candidates = await _tenant_spice_groups(session, restaurant)
        if not candidates:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    'Create a spice group (for example "Spice Level") before '
                    "marking a dish as spice-customisable"
                ),
            )
        if len(candidates) > 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "This restaurant has more than one spice group; tick the "
                    "one this dish uses"
                ),
            )
        groups.append(candidates[0])

    item.modifier_groups = groups
    item.spice_customizable = any(is_spice_group(group.name) for group in groups)


async def _read_image_upload(file: UploadFile) -> bytes:
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a JPEG, PNG or WebP image",
        )
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Images must be 5 MB or smaller",
        )
    return data


async def _attach_item_image(
    session: AsyncSession,
    restaurant: Restaurant,
    item: MenuItem,
    file: UploadFile,
) -> AdminItemOut:
    """Render variants and point the item at the new files."""
    data = await _read_image_upload(file)
    try:
        stored = await run_in_threadpool(
            process_and_store_image,
            data=data,
            content_type=file.content_type,
            restaurant_id=restaurant.id,
            item_id=item.id,
        )
    except ImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    _delete_media(item.image_url)
    item.image_url = stored.primary_url
    item.image_blur_data_url = stored.blur_data_url
    await session.commit()
    return _item_out(await _load_item(session, restaurant, item.id))


def _delete_media(image_url: str | None) -> None:
    if not image_url or not image_url.startswith("/media/"):
        return
    root = Path(settings.media_root).resolve()
    target = (root / image_url.removeprefix("/media/")).resolve()
    if root in target.parents:
        target.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Menu
# ---------------------------------------------------------------------------
@router.get(
    "/api/admin/r/{slug}/menu",
    response_model=AdminMenuOut,
    summary="Full menu including unavailable items and modifier groups",
)
async def get_admin_menu(
    slug: str,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminMenuOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    categories = (
        await session.scalars(
            select(MenuCategory)
            .where(MenuCategory.restaurant_id == restaurant.id)
            .options(
                selectinload(MenuCategory.items).selectinload(
                    MenuItem.modifier_groups
                )
            )
            .order_by(MenuCategory.sort_order, MenuCategory.name)
        )
    ).all()

    groups = (
        await session.scalars(
            select(ModifierGroup)
            .where(ModifierGroup.restaurant_id == restaurant.id)
            .options(
                selectinload(ModifierGroup.options),
                selectinload(ModifierGroup.menu_items),
            )
            .order_by(ModifierGroup.sort_order, ModifierGroup.name)
        )
    ).all()

    return AdminMenuOut(
        categories=[_category_out(category) for category in categories],
        modifier_groups=[_group_out(group) for group in groups],
    )


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
@router.post(
    "/api/admin/r/{slug}/categories",
    response_model=AdminCategoryOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    slug: str,
    payload: CategoryIn,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminCategoryOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    name = payload.name.strip()
    existing = await session.scalar(
        select(MenuCategory.id).where(
            MenuCategory.restaurant_id == restaurant.id,
            MenuCategory.name == name,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A category named {name} already exists",
        )

    category = MenuCategory(
        restaurant_id=restaurant.id,
        name=name,
        name_ne=(payload.name_ne or "").strip() or None,
        sort_order=payload.sort_order,
    )
    session.add(category)
    await session.commit()
    await session.refresh(category, attribute_names=["items"])
    return _category_out(category)


@router.patch("/api/admin/categories/{category_id}", response_model=AdminCategoryOut)
async def update_category(
    category_id: uuid.UUID,
    payload: CategoryPatch,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminCategoryOut:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    category = await _load_category(session, restaurant, category_id)

    if "name" in payload.model_fields_set and payload.name is not None:
        category.name = payload.name.strip()
    if "name_ne" in payload.model_fields_set:
        category.name_ne = (payload.name_ne or "").strip() or None
    if payload.sort_order is not None:
        category.sort_order = payload.sort_order

    try:
        await session.commit()
    except Exception as exc:  # unique violation surfaces as 409
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another category already uses that name",
        ) from exc

    await session.refresh(category, attribute_names=["items"])
    return _category_out(category)


@router.delete(
    "/api/admin/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_category(
    category_id: uuid.UUID,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> Response:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    category = await _load_category(session, restaurant, category_id)

    item_count = await session.scalar(
        select(MenuItem.id).where(MenuItem.category_id == category.id).limit(1)
    )
    if item_count is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Move or delete this category's dishes before deleting it",
        )

    await session.delete(category)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------
@router.post(
    "/api/admin/r/{slug}/items",
    response_model=AdminItemOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_item(
    slug: str,
    payload: ItemIn,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminItemOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)
    await _load_category(session, restaurant, payload.category_id)

    item = MenuItem(
        restaurant_id=restaurant.id,
        category_id=payload.category_id,
        name=payload.name.strip(),
        name_ne=(payload.name_ne or "").strip() or None,
        description=(payload.description or "").strip() or None,
        description_ne=(payload.description_ne or "").strip() or None,
        base_price_npr=payload.base_price_npr,
        is_available=payload.is_available,
        dietary_tags=payload.dietary_tags,
        allergen_warnings=[w.strip() for w in payload.allergen_warnings if w.strip()],
        spice_customizable=False,
    )
    session.add(item)
    await _assign_item_groups(
        session,
        restaurant,
        item,
        payload.modifier_group_ids,
        payload.spice_customizable
        if "spice_customizable" in payload.model_fields_set
        else None,
    )
    await session.commit()

    return _item_out(await _load_item(session, restaurant, item.id))


@router.patch("/api/admin/items/{item_id}", response_model=AdminItemOut)
async def update_item(
    item_id: uuid.UUID,
    payload: ItemPatch,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminItemOut:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    item = await _load_item(session, restaurant, item_id)

    fields = payload.model_fields_set
    if payload.category_id is not None and "category_id" in fields:
        await _load_category(session, restaurant, payload.category_id)
        item.category_id = payload.category_id
    if payload.name is not None and "name" in fields:
        item.name = payload.name.strip()
    if "name_ne" in fields:
        item.name_ne = (payload.name_ne or "").strip() or None
    if "description" in fields:
        item.description = (payload.description or "").strip() or None
    if "description_ne" in fields:
        item.description_ne = (payload.description_ne or "").strip() or None
    if payload.base_price_npr is not None:
        item.base_price_npr = payload.base_price_npr
    if payload.is_available is not None:
        item.is_available = payload.is_available
    if payload.dietary_tags is not None:
        item.dietary_tags = payload.dietary_tags
    if payload.allergen_warnings is not None:
        item.allergen_warnings = [
            warning.strip()
            for warning in payload.allergen_warnings
            if warning.strip()
        ]
    if payload.spice_customizable is not None or payload.modifier_group_ids is not None:
        group_ids = (
            payload.modifier_group_ids
            if payload.modifier_group_ids is not None
            else [group.id for group in item.modifier_groups]
        )
        await _assign_item_groups(
            session, restaurant, item, group_ids, payload.spice_customizable
        )

    await session.commit()
    return _item_out(await _load_item(session, restaurant, item.id))


@router.delete("/api/admin/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    item_id: uuid.UUID,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> Response:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    item = await _load_item(session, restaurant, item_id)

    await run_in_threadpool(delete_item_images, restaurant.id, item.id)
    _delete_media(item.image_url)
    await session.delete(item)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/api/admin/menu/items/{item_id}/image",
    response_model=AdminItemOut,
    summary="Upload a dish photo; three responsive WebP variants are generated",
)
async def upload_item_image(
    item_id: uuid.UUID,
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminItemOut:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    item = await _load_item(session, restaurant, item_id)
    return await _attach_item_image(session, restaurant, item, file)


@router.post(
    "/api/admin/r/{slug}/items/{item_id}/image",
    response_model=AdminItemOut,
    summary="Legacy slug-scoped dish photo upload",
)
async def upload_item_image_for_restaurant(
    slug: str,
    item_id: uuid.UUID,
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminItemOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)
    item = await _load_item(session, restaurant, item_id)
    return await _attach_item_image(session, restaurant, item, file)


@router.delete(
    "/api/admin/menu/items/{item_id}/image",
    response_model=AdminItemOut,
    summary="Remove a dish photo and its generated variants",
)
async def remove_item_image(
    item_id: uuid.UUID,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminItemOut:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    item = await _load_item(session, restaurant, item_id)

    await run_in_threadpool(delete_item_images, restaurant.id, item.id)
    _delete_media(item.image_url)
    item.image_url = None
    item.image_blur_data_url = None
    await session.commit()
    return _item_out(await _load_item(session, restaurant, item.id))


# ---------------------------------------------------------------------------
# Modifier groups and options
# ---------------------------------------------------------------------------
@router.post(
    "/api/admin/r/{slug}/modifier-groups",
    response_model=AdminGroupOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_group(
    slug: str,
    payload: GroupIn,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminGroupOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    name = payload.name.strip()
    existing = await session.scalar(
        select(ModifierGroup.id).where(
            ModifierGroup.restaurant_id == restaurant.id,
            ModifierGroup.name == name,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A modifier group named {name} already exists",
        )

    group = ModifierGroup(
        restaurant_id=restaurant.id,
        name=name,
        selection_type=payload.selection_type,
        is_required=payload.is_required,
        max_selections=payload.max_selections,
        sort_order=payload.sort_order,
    )
    session.add(group)
    await session.commit()
    return _group_out(await _load_group(session, restaurant, group.id))


@router.patch("/api/admin/modifier-groups/{group_id}", response_model=AdminGroupOut)
async def update_group(
    group_id: uuid.UUID,
    payload: GroupPatch,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminGroupOut:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    group = await _load_group(session, restaurant, group_id)

    if payload.name is not None:
        group.name = payload.name.strip()
    if payload.selection_type is not None:
        group.selection_type = payload.selection_type
    if payload.is_required is not None:
        group.is_required = payload.is_required
    if "max_selections" in payload.model_fields_set:
        group.max_selections = payload.max_selections
    if payload.sort_order is not None:
        group.sort_order = payload.sort_order

    try:
        await session.commit()
    except Exception as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another modifier group already uses that name",
        ) from exc

    return _group_out(await _load_group(session, restaurant, group.id))


@router.delete(
    "/api/admin/modifier-groups/{group_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_group(
    group_id: uuid.UUID,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> Response:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    group = await _load_group(session, restaurant, group_id)
    await session.delete(group)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/api/admin/modifier-groups/{group_id}/options",
    response_model=AdminGroupOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_option(
    group_id: uuid.UUID,
    payload: OptionIn,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminGroupOut:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    group = await _load_group(session, restaurant, group_id)

    name = payload.name.strip()
    if any(option.name == name for option in group.options):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{name} already exists in this group",
        )

    session.add(
        ModifierOption(
            restaurant_id=restaurant.id,
            group_id=group.id,
            name=name,
            price_delta_npr=payload.price_delta_npr,
            is_default=payload.is_default,
            is_available=payload.is_available,
            sort_order=payload.sort_order,
        )
    )
    await session.commit()
    return _group_out(await _load_group(session, restaurant, group.id))


@router.patch(
    "/api/admin/modifier-options/{option_id}", response_model=AdminGroupOut
)
async def update_option(
    option_id: uuid.UUID,
    payload: OptionPatch,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminGroupOut:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    option = await session.scalar(
        select(ModifierOption).where(
            ModifierOption.id == option_id,
            ModifierOption.restaurant_id == restaurant.id,
        )
    )
    if option is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Modifier option not found"
        )

    if payload.name is not None:
        option.name = payload.name.strip()
    if payload.price_delta_npr is not None:
        option.price_delta_npr = payload.price_delta_npr
    if payload.is_default is not None:
        option.is_default = payload.is_default
    if payload.is_available is not None:
        option.is_available = payload.is_available
    if payload.sort_order is not None:
        option.sort_order = payload.sort_order

    try:
        await session.commit()
    except Exception as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another option in this group already uses that name",
        ) from exc

    return _group_out(await _load_group(session, restaurant, option.group_id))


@router.delete(
    "/api/admin/modifier-options/{option_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_option(
    option_id: uuid.UUID,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> Response:
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    option = await session.scalar(
        select(ModifierOption).where(
            ModifierOption.id == option_id,
            ModifierOption.restaurant_id == restaurant.id,
        )
    )
    if option is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Modifier option not found"
        )

    await session.delete(option)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
