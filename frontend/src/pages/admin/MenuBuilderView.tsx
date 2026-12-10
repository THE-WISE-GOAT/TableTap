import { useCallback, useEffect, useState } from "react";
import { formatNpr } from "../../lib/money";
import {
  createCategory,
  createItem,
  createModifierGroup,
  deleteCategory,
  deleteItem,
  fetchAdminMenu,
  mediaUrl,
  updateCategory,
  updateItem,
  uploadItemImage,
  type AdminCategory,
  type AdminGroup,
  type AdminItem,
  type AdminMenu,
  type ItemPayload,
} from "../staff/staffApi";
import {
  Badge,
  Button,
  Card,
  Empty,
  ErrorNote,
  Field,
  Modal,
  SectionHeader,
  Spinner,
  inputClass,
} from "../staff/ui";

const isSpiceGroup = (name: string) => /spice/i.test(name);

const DIETARY_OPTIONS = [
  { tag: "LACTOSE_FREE", label: "Lactose-free" },
  { tag: "LOW_SUGAR", label: "Low sugar" },
  { tag: "DIABETIC_FRIENDLY", label: "Diabetic-friendly" },
  { tag: "VEGAN", label: "Vegan" },
  { tag: "VEGETARIAN", label: "Vegetarian" },
  { tag: "GLUTEN_FREE", label: "Gluten-free" },
  { tag: "NUT_FREE", label: "Nut-free" },
  { tag: "HALAL", label: "Halal" },
  { tag: "SPICY", label: "Spicy" },
];

type FormState = {
  categoryId: string;
  name: string;
  nameNe: string;
  description: string;
  descriptionNe: string;
  price: string;
  available: boolean;
  tags: string[];
  allergens: string;
  spice: boolean;
  groupIds: string[];
};

function initialForm(item: AdminItem | null, defaultCategoryId: string): FormState {
  return {
    categoryId: item?.category_id ?? defaultCategoryId,
    name: item?.name ?? "",
    nameNe: item?.name_ne ?? "",
    description: item?.description ?? "",
    descriptionNe: item?.description_ne ?? "",
    price: item?.base_price_npr ?? "",
    available: item?.is_available ?? true,
    tags: item?.dietary_tags ?? [],
    allergens: (item?.allergen_warnings ?? []).join(", "),
    spice: item?.spice_customizable ?? false,
    groupIds: item?.modifier_group_ids ?? [],
  };
}

export function MenuBuilderView({ token, slug }: { token: string; slug: string }) {
  const [menu, setMenu] = useState<AdminMenu | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [editing, setEditing] = useState<AdminItem | "new" | null>(null);
  const [showCategoryForm, setShowCategoryForm] = useState(false);
  const [newCategory, setNewCategory] = useState({ name: "", nameNe: "" });
  const [renaming, setRenaming] = useState<{ id: string; name: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchAdminMenu(token, slug);
      setMenu(result);
      setError(null);
      setSelectedId((current) => {
        if (current && result.categories.some((category) => category.id === current)) {
          return current;
        }
        return result.categories[0]?.id ?? null;
      });
    } catch (loadError) {
      setError(
        loadError instanceof Error ? loadError.message : "Could not load the menu.",
      );
    } finally {
      setLoading(false);
    }
  }, [token, slug]);

  useEffect(() => {
    void load();
  }, [load]);

  const categories = menu?.categories ?? [];
  const selected =
    categories.find((category) => category.id === selectedId) ?? categories[0] ?? null;

  async function addCategory() {
    if (!newCategory.name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await createCategory(token, slug, {
        name: newCategory.name.trim(),
        name_ne: newCategory.nameNe.trim() || null,
      });
      setNewCategory({ name: "", nameNe: "" });
      setShowCategoryForm(false);
      await load();
      setSelectedId(created.id);
    } catch (createError) {
      setError(
        createError instanceof Error
          ? createError.message
          : "The category could not be created.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function saveRename() {
    if (!renaming || !renaming.name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await updateCategory(token, renaming.id, { name: renaming.name.trim() });
      setRenaming(null);
      await load();
    } catch (renameError) {
      setError(
        renameError instanceof Error
          ? renameError.message
          : "The category could not be renamed.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function removeCategory(category: AdminCategory) {
    if (
      !window.confirm(
        `Delete the category “${category.name}”? It must be empty first.`,
      )
    ) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await deleteCategory(token, category.id);
      await load();
    } catch (deleteError) {
      setError(
        deleteError instanceof Error
          ? deleteError.message
          : "The category could not be deleted.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function removeItem(item: AdminItem) {
    if (!window.confirm(`Delete “${item.name}” from the menu?`)) return;
    setBusy(true);
    setError(null);
    try {
      await deleteItem(token, item.id);
      await load();
    } catch (deleteError) {
      setError(
        deleteError instanceof Error
          ? deleteError.message
          : "The dish could not be deleted.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <SectionHeader
        title="Menu builder"
        hint="Categories, dishes, dietary flags, photos and add-on groups."
        actions={
          <Button
            onClick={() => setEditing("new")}
            disabled={!selected || categories.length === 0}
          >
            Add dish
          </Button>
        }
      />

      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      {loading && !menu ? <Spinner label="Loading the menu…" /> : null}

      <div className="grid gap-4 lg:grid-cols-[250px_1fr]">
        <aside>
          <Card className="p-2">
            <div className="flex items-center justify-between px-2 py-1.5">
              <p className="text-[10px] font-bold uppercase tracking-wider text-stone-500">
                Categories
              </p>
              <button
                type="button"
                onClick={() => setShowCategoryForm((value) => !value)}
                className="text-[11px] font-semibold text-brand-700"
              >
                {showCategoryForm ? "Cancel" : "+ New"}
              </button>
            </div>

            {showCategoryForm ? (
              <div className="space-y-1.5 border-b border-stone-100 px-2 pb-3">
                <input
                  value={newCategory.name}
                  onChange={(event) =>
                    setNewCategory((current) => ({ ...current, name: event.target.value }))
                  }
                  placeholder="Category name"
                  className={inputClass}
                />
                <input
                  value={newCategory.nameNe}
                  onChange={(event) =>
                    setNewCategory((current) => ({
                      ...current,
                      nameNe: event.target.value,
                    }))
                  }
                  placeholder="नेपाली नाम (optional)"
                  className={inputClass}
                />
                <Button
                  size="sm"
                  className="w-full"
                  loading={busy}
                  onClick={() => void addCategory()}
                  disabled={!newCategory.name.trim()}
                >
                  Create category
                </Button>
              </div>
            ) : null}

            <ul className="space-y-0.5">
              {categories.map((category) => (
                <li key={category.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(category.id)}
                    className={`flex w-full items-center justify-between gap-2 rounded-lg px-2 py-2 text-left text-xs font-medium ${
                      selected?.id === category.id
                        ? "bg-brand-50 text-brand-900"
                        : "text-stone-600 hover:bg-stone-50"
                    }`}
                  >
                    <span className="truncate">{category.name}</span>
                    <span className="shrink-0 text-[10px] text-stone-400">
                      {category.items.length}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            {categories.length === 0 && !loading ? (
              <p className="px-2 py-4 text-center text-[11px] text-stone-400">
                No categories yet.
              </p>
            ) : null}
          </Card>
        </aside>

        <section>
          {!selected ? (
            <Empty
              title="Create a category first"
              hint="Dishes live inside categories so the diner menu stays ordered."
            />
          ) : (
            <>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                {renaming?.id === selected.id ? (
                  <div className="flex items-center gap-2">
                    <input
                      value={renaming.name}
                      onChange={(event) =>
                        setRenaming({ ...renaming, name: event.target.value })
                      }
                      className={`${inputClass} max-w-[220px]`}
                    />
                    <Button size="sm" loading={busy} onClick={() => void saveRename()}>
                      Save
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => setRenaming(null)}
                    >
                      Cancel
                    </Button>
                  </div>
                ) : (
                  <div>
                    <h2 className="text-base font-bold text-stone-900">
                      {selected.name}
                      {selected.name_ne ? (
                        <span className="ml-2 text-xs font-normal text-stone-400">
                          {selected.name_ne}
                        </span>
                      ) : null}
                    </h2>
                    <p className="text-[11px] text-stone-500">
                      {selected.items.length} dish
                      {selected.items.length === 1 ? "" : "es"}
                    </p>
                  </div>
                )}

                <div className="flex gap-1.5">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() =>
                      setRenaming({ id: selected.id, name: selected.name })
                    }
                  >
                    Rename
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => void removeCategory(selected)}
                  >
                    Delete
                  </Button>
                </div>
              </div>

              {selected.items.length === 0 ? (
                <Empty
                  title="No dishes in this category"
                  hint="Use “Add dish” to create the first one."
                />
              ) : (
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {selected.items.map((item) => {
                    const image = mediaUrl(item.image_url);
                    return (
                      <Card key={item.id} className="flex flex-col p-3">
                        <div className="flex gap-2.5">
                          {image ? (
                            <img
                              src={image}
                              alt=""
                              loading="lazy"
                              className="h-14 w-14 shrink-0 rounded-lg object-cover"
                            />
                          ) : (
                            <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg bg-stone-100 text-[10px] text-stone-400">
                              No photo
                            </div>
                          )}
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-sm font-semibold">{item.name}</p>
                            <p className="text-[11px] text-stone-500">
                              {formatNpr(item.base_price_npr)}
                            </p>
                            <div className="mt-1 flex flex-wrap gap-1">
                              <Badge tone={item.is_available ? "success" : "danger"}>
                                {item.is_available ? "Available" : "Sold out"}
                              </Badge>
                              {item.dietary_tags.length > 0 ? (
                                <Badge tone="neutral">
                                  {item.dietary_tags.length} diet
                                </Badge>
                              ) : null}
                              {item.spice_customizable ? (
                                <Badge tone="warn">Spice</Badge>
                              ) : null}
                              {item.modifier_group_ids.slice(0, 2).map((id) => {
                                const name = menu?.modifier_groups.find(
                                  (group) => group.id === id,
                                )?.name;
                                return name ? (
                                  <Badge
                                    key={id}
                                    tone={isSpiceGroup(name) ? "warn" : "info"}
                                  >
                                    {name}
                                  </Badge>
                                ) : null;
                              })}
                              {item.modifier_group_ids.length > 2 ? (
                                <Badge tone="neutral">
                                  +{item.modifier_group_ids.length - 2}
                                </Badge>
                              ) : null}
                            </div>
                          </div>
                        </div>
                        <div className="mt-2.5 flex gap-1.5">
                          <Button
                            size="sm"
                            variant="secondary"
                            className="flex-1"
                            onClick={() => setEditing(item)}
                          >
                            Edit
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => void removeItem(item)}
                          >
                            Delete
                          </Button>
                        </div>
                      </Card>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </section>
      </div>

      {editing ? (
        <ItemEditor
          key={editing === "new" ? "new" : editing.id}
          token={token}
          slug={slug}
          item={editing === "new" ? null : editing}
          categories={categories}
          groups={menu?.modifier_groups ?? []}
          defaultCategoryId={selected?.id ?? ""}
          onClose={() => setEditing(null)}
          onChanged={() => void load()}
        />
      ) : null}
    </div>
  );
}

function ItemEditor({
  token,
  slug,
  item,
  categories,
  groups,
  defaultCategoryId,
  onClose,
  onChanged,
}: {
  token: string;
  slug: string;
  item: AdminItem | null;
  categories: AdminCategory[];
  groups: AdminGroup[];
  defaultCategoryId: string;
  onClose: () => void;
  onChanged: () => void;
}) {
  const [form, setForm] = useState<FormState>(() =>
    initialForm(item, defaultCategoryId),
  );
  const [current, setCurrent] = useState<AdminItem | null>(item);
  const [imageBump, setImageBump] = useState(0);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [showNewGroup, setShowNewGroup] = useState(false);
  const [creatingGroup, setCreatingGroup] = useState(false);
  const [groupError, setGroupError] = useState<string | null>(null);
  const [newGroup, setNewGroup] = useState({
    name: "",
    type: "SINGLE" as "SINGLE" | "MULTI",
    required: false,
    max: "",
  });

  const image = mediaUrl(current?.image_url ?? null);
  const selectedSpiceGroup = form.groupIds.some((id) => {
    const group = groups.find((entry) => entry.id === id);
    return group ? isSpiceGroup(group.name) : false;
  });

  function update<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((previous) => ({ ...previous, [key]: value }));
    setSaved(false);
  }

  function toggleGroup(group: AdminGroup) {
    setForm((previous) => {
      const checked = previous.groupIds.includes(group.id);
      const groupIds = checked
        ? previous.groupIds.filter((id) => id !== group.id)
        : [...previous.groupIds, group.id];
      const spice = groupIds.some((id) => {
        const known = groups.find((entry) => entry.id === id);
        return known ? isSpiceGroup(known.name) : false;
      });
      return { ...previous, groupIds, spice };
    });
    setSaved(false);
  }

  async function createGroupForItem() {
    if (!newGroup.name.trim()) return;
    setCreatingGroup(true);
    setGroupError(null);
    try {
      const created = await createModifierGroup(token, slug, {
        name: newGroup.name.trim(),
        selection_type: newGroup.type,
        is_required: newGroup.required,
        max_selections:
          newGroup.type === "MULTI" && newGroup.max.trim()
            ? Number(newGroup.max)
            : null,
      });
      setForm((previous) => ({
        ...previous,
        groupIds: [...previous.groupIds, created.id],
        spice: previous.spice || isSpiceGroup(created.name),
      }));
      setNewGroup({ name: "", type: "SINGLE", required: false, max: "" });
      setShowNewGroup(false);
      setSaved(false);
      onChanged();
    } catch (createError) {
      setGroupError(
        createError instanceof Error
          ? createError.message
          : "The group could not be created.",
      );
    } finally {
      setCreatingGroup(false);
    }
  }

  async function save() {
    if (!form.name.trim() || !form.categoryId) {
      setError("A name and category are required.");
      return;
    }
    if (!/^\d+(\.\d{1,2})?$/.test(form.price.trim())) {
      setError("Enter a price like 220 or 220.50.");
      return;
    }

    const payload: ItemPayload = {
      category_id: form.categoryId,
      name: form.name.trim(),
      name_ne: form.nameNe.trim() || null,
      description: form.description.trim() || null,
      description_ne: form.descriptionNe.trim() || null,
      base_price_npr: form.price.trim(),
      is_available: form.available,
      dietary_tags: form.tags,
      allergen_warnings: form.allergens
        .split(",")
        .map((entry) => entry.trim())
        .filter(Boolean),
      spice_customizable: form.spice || selectedSpiceGroup,
      modifier_group_ids: form.groupIds,
    };

    setBusy(true);
    setError(null);
    try {
      const result = current
        ? await updateItem(token, current.id, payload)
        : await createItem(token, slug, payload);
      setCurrent(result);
      setSaved(true);
      onChanged();
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : "The dish could not be saved.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function upload(file: File) {
    if (!current) {
      setError("Save the dish first, then add its photo.");
      return;
    }
    setUploading(true);
    setError(null);
    try {
      const result = await uploadItemImage(token, slug, current.id, file);
      setCurrent(result);
      setImageBump(Date.now());
      onChanged();
    } catch (uploadError) {
      setError(
        uploadError instanceof Error
          ? uploadError.message
          : "The photo could not be uploaded.",
      );
    } finally {
      setUploading(false);
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      wide
      title={item ? `Edit ${item.name}` : "New dish"}
      subtitle="Prices are in NPR. Dietary flags drive the diner's filter pills."
      footer={
        <div className="flex items-center justify-between gap-2">
          <p className="text-[11px] text-stone-500">
            {saved ? "Saved. You can keep editing or close." : ""}
          </p>
          <div className="flex gap-2">
            <Button variant="secondary" onClick={onClose}>
              Close
            </Button>
            <Button loading={busy} onClick={() => void save()}>
              {current ? "Save changes" : "Create dish"}
            </Button>
          </div>
        </div>
      }
    >
      <div className="space-y-3">
        {error ? <ErrorNote message={error} /> : null}

        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Category">
            <select
              value={form.categoryId}
              onChange={(event) => update("categoryId", event.target.value)}
              className={inputClass}
            >
              {categories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Price (NPR)">
            <input
              value={form.price}
              onChange={(event) => update("price", event.target.value)}
              inputMode="decimal"
              placeholder="220.00"
              className={inputClass}
            />
          </Field>
          <Field label="Name">
            <input
              value={form.name}
              onChange={(event) => update("name", event.target.value)}
              placeholder="Steam Chicken Momo"
              className={inputClass}
            />
          </Field>
          <Field label="Name (नेपाली)">
            <input
              value={form.nameNe}
              onChange={(event) => update("nameNe", event.target.value)}
              placeholder="स्टिम चिकन मम"
              className={inputClass}
            />
          </Field>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Description">
            <textarea
              value={form.description}
              onChange={(event) => update("description", event.target.value)}
              rows={2}
              className={inputClass}
            />
          </Field>
          <Field label="Description (नेपाली)">
            <textarea
              value={form.descriptionNe}
              onChange={(event) => update("descriptionNe", event.target.value)}
              rows={2}
              className={inputClass}
            />
          </Field>
        </div>

        <Field
          label="Allergen warnings"
          hint="Comma separated, shown in red on the kitchen ticket."
        >
          <input
            value={form.allergens}
            onChange={(event) => update("allergens", event.target.value)}
            placeholder="gluten, sesame, dairy"
            className={inputClass}
          />
        </Field>

        <div>
          <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-stone-500">
            Dietary flags
          </p>
          <div className="flex flex-wrap gap-1.5">
            {DIETARY_OPTIONS.map((option) => {
              const checked = form.tags.includes(option.tag);
              return (
                <button
                  key={option.tag}
                  type="button"
                  aria-pressed={checked}
                  onClick={() =>
                    update(
                      "tags",
                      checked
                        ? form.tags.filter((tag) => tag !== option.tag)
                        : [...form.tags, option.tag],
                    )
                  }
                  className={`rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                    checked
                      ? "border-emerald-600 bg-emerald-50 text-emerald-800"
                      : "border-stone-200 text-stone-600"
                  }`}
                >
                  {option.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap gap-5">
          <label className="flex items-center gap-2 text-xs font-medium text-stone-700">
            <input
              type="checkbox"
              checked={form.available}
              onChange={(event) => update("available", event.target.checked)}
              className="h-4 w-4 accent-brand-600"
            />
            Available for ordering
          </label>
          {form.spice || selectedSpiceGroup ? (
            <span className="rounded-full bg-brand-50 px-2.5 py-1 text-[11px] font-semibold text-brand-800">
              Spice level offered on this dish
            </span>
          ) : null}
        </div>

        <div className="rounded-xl border border-stone-200 p-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wide text-stone-500">
                Modifier groups for this dish
              </p>
              <p className="mt-0.5 text-[11px] text-stone-400">
                Tick only what this dish offers. Spice level appears only when a
                spice group is ticked.
              </p>
            </div>
            <div className="flex gap-2">
              {form.groupIds.length > 0 ? (
                <button
                  type="button"
                  onClick={() => {
                    setForm((previous) => ({
                      ...previous,
                      groupIds: [],
                      spice: false,
                    }));
                    setSaved(false);
                  }}
                  className="text-[11px] font-semibold text-stone-500 hover:text-stone-800"
                >
                  Clear all
                </button>
              ) : null}
              <button
                type="button"
                onClick={() => setShowNewGroup((value) => !value)}
                className="text-[11px] font-semibold text-brand-700"
              >
                {showNewGroup ? "Cancel" : "+ New group"}
              </button>
            </div>
          </div>

          {groups.length === 0 ? (
            <p className="mt-2 text-[11px] text-stone-400">
              No groups yet. Create one here, then add its options in the
              Modifiers tab.
            </p>
          ) : (
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {groups.map((group) => {
                const checked = form.groupIds.includes(group.id);
                const optionNames = group.options
                  .slice(0, 4)
                  .map((option) => option.name)
                  .join(", ");
                return (
                  <label
                    key={group.id}
                    className={`flex cursor-pointer gap-2 rounded-lg border px-2.5 py-2 text-[11px] transition ${
                      checked
                        ? "border-brand-500 bg-brand-50/60"
                        : "border-stone-200 hover:border-stone-300"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleGroup(group)}
                      className="mt-0.5 h-3.5 w-3.5 shrink-0 accent-brand-600"
                    />
                    <span className="min-w-0 flex-1">
                      <span className="flex flex-wrap items-center gap-1">
                        <span className="truncate font-semibold text-stone-800">
                          {group.name}
                        </span>
                        <Badge tone={isSpiceGroup(group.name) ? "warn" : "neutral"}>
                          {group.selection_type === "SINGLE" ? "One" : "Multi"}
                        </Badge>
                        {group.is_required ? <Badge tone="info">Required</Badge> : null}
                        {group.max_selections ? (
                          <Badge tone="neutral">max {group.max_selections}</Badge>
                        ) : null}
                      </span>
                      <span className="mt-0.5 block truncate text-[10px] text-stone-400">
                        {optionNames || "No options yet"}
                        {group.options.length > 4
                          ? ` +${group.options.length - 4} more`
                          : ""}
                      </span>
                    </span>
                  </label>
                );
              })}
            </div>
          )}

          {showNewGroup ? (
            <div className="mt-2 space-y-2 rounded-lg border border-dashed border-stone-300 p-2.5">
              <div className="grid gap-2 sm:grid-cols-[1.4fr_1fr_auto]">
                <input
                  value={newGroup.name}
                  onChange={(event) =>
                    setNewGroup((current) => ({ ...current, name: event.target.value }))
                  }
                  placeholder="Group name, e.g. Spice Level"
                  className={inputClass}
                />
                <select
                  value={newGroup.type}
                  onChange={(event) =>
                    setNewGroup((current) => ({
                      ...current,
                      type: event.target.value as "SINGLE" | "MULTI",
                    }))
                  }
                  className={inputClass}
                >
                  <option value="MULTI">Multiple (checkboxes)</option>
                  <option value="SINGLE">Single (radio)</option>
                </select>
                <Button
                  size="sm"
                  loading={creatingGroup}
                  onClick={() => void createGroupForItem()}
                  disabled={!newGroup.name.trim()}
                >
                  Create
                </Button>
              </div>
              <div className="flex items-center gap-3">
                <label className="flex items-center gap-1.5 text-[11px] font-medium text-stone-700">
                  <input
                    type="checkbox"
                    checked={newGroup.required}
                    onChange={(event) =>
                      setNewGroup((current) => ({
                        ...current,
                        required: event.target.checked,
                      }))
                    }
                    className="h-3.5 w-3.5 accent-brand-600"
                  />
                  Required
                </label>
                <label className="flex items-center gap-1.5 text-[11px] font-medium text-stone-700">
                  Max choices
                  <input
                    value={newGroup.max}
                    onChange={(event) =>
                      setNewGroup((current) => ({ ...current, max: event.target.value }))
                    }
                    inputMode="numeric"
                    placeholder="Any"
                    className="w-16 rounded-lg border border-stone-200 px-2 py-1 text-xs"
                  />
                </label>
              </div>
              {groupError ? (
                <p className="text-[10px] font-medium text-red-700">{groupError}</p>
              ) : null}
            </div>
          ) : null}
        </div>

        <div className="rounded-xl border border-stone-200 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-stone-500">
            Photo
          </p>
          <div className="mt-2 flex items-center gap-3">
            {image ? (
              <img
                src={`${image}${image.includes("?") ? "&" : "?"}v=${imageBump}`}
                alt=""
                className="h-20 w-20 rounded-lg object-cover"
              />
            ) : (
              <div className="flex h-20 w-20 items-center justify-center rounded-lg bg-stone-100 text-[10px] text-stone-400">
                No photo
              </div>
            )}
            <div className="text-[11px] text-stone-500">
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp,image/gif,image/avif"
                disabled={!current || uploading}
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) void upload(file);
                  event.target.value = "";
                }}
                className="block w-full text-[11px] file:mr-2 file:rounded-lg file:border-0 file:bg-stone-900 file:px-2.5 file:py-1.5 file:text-[11px] file:font-semibold file:text-white"
              />
              <p className="mt-1 max-w-[260px] leading-relaxed text-stone-400">
                {current
                  ? "Re-encoded to WebP and capped at 1200 px on the server."
                  : "Save the dish first, then upload its photo."}
              </p>
              {uploading ? <p className="mt-1">Compressing…</p> : null}
            </div>
          </div>
        </div>
      </div>
    </Modal>
  );
}
