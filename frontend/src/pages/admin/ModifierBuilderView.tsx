import { useCallback, useEffect, useState } from "react";
import {
  createModifierGroup,
  createModifierOption,
  deleteModifierGroup,
  deleteModifierOption,
  fetchAdminMenu,
  updateModifierOption,
  type AdminGroup,
  type AdminOption,
} from "../staff/staffApi";
import {
  Badge,
  Button,
  Card,
  Empty,
  ErrorNote,
  Field,
  SectionHeader,
  Spinner,
  inputClass,
} from "../staff/ui";

export function ModifierBuilderView({
  token,
  slug,
}: {
  token: string;
  slug: string;
}) {
  const [groups, setGroups] = useState<AdminGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    name: "",
    type: "MULTI" as "SINGLE" | "MULTI",
    required: false,
    max: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const menu = await fetchAdminMenu(token, slug);
      setGroups(menu.modifier_groups);
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load modifier groups.",
      );
    } finally {
      setLoading(false);
    }
  }, [token, slug]);

  useEffect(() => {
    void load();
  }, [load]);

  function replaceGroup(updated: AdminGroup) {
    setGroups((previous) =>
      previous.map((group) => (group.id === updated.id ? updated : group)),
    );
  }

  async function addGroup() {
    if (!form.name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await createModifierGroup(token, slug, {
        name: form.name.trim(),
        selection_type: form.type,
        is_required: form.required,
        max_selections: form.type === "MULTI" && form.max ? Number(form.max) : null,
      });
      setForm({ name: "", type: "MULTI", required: false, max: "" });
      await load();
    } catch (createError) {
      setError(
        createError instanceof Error
          ? createError.message
          : "The group could not be created.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function removeGroup(group: AdminGroup) {
    if (
      !window.confirm(
        `Delete “${group.name}”? It will be removed from ${group.item_count} dish(es).`,
      )
    ) {
      return;
    }
    setError(null);
    try {
      await deleteModifierGroup(token, group.id);
      await load();
    } catch (deleteError) {
      setError(
        deleteError instanceof Error
          ? deleteError.message
          : "The group could not be deleted.",
      );
    }
  }

  return (
    <div>
      <SectionHeader
        title="Modifiers"
        hint="Reusable spice levels, add-ons and ingredient removals with NPR deltas."
      />

      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      <Card className="mb-4 p-4">
        <div className="grid gap-3 sm:grid-cols-[1.4fr_1fr_1fr_auto] sm:items-end">
          <Field label="Group name">
            <input
              value={form.name}
              onChange={(event) =>
                setForm((current) => ({ ...current, name: event.target.value }))
              }
              placeholder="Extra toppings"
              className={inputClass}
            />
          </Field>
          <Field label="Selection">
            <select
              value={form.type}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  type: event.target.value as "SINGLE" | "MULTI",
                }))
              }
              className={inputClass}
            >
              <option value="MULTI">Multiple (checkboxes)</option>
              <option value="SINGLE">Single (radio)</option>
            </select>
          </Field>
          <Field label="Max choices" hint="Blank = unlimited">
            <input
              value={form.max}
              onChange={(event) =>
                setForm((current) => ({ ...current, max: event.target.value }))
              }
              inputMode="numeric"
              placeholder="3"
              className={inputClass}
            />
          </Field>
          <div className="flex items-center gap-3 pb-1">
            <label className="flex items-center gap-1.5 text-[11px] font-medium text-stone-700">
              <input
                type="checkbox"
                checked={form.required}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    required: event.target.checked,
                  }))
                }
                className="h-3.5 w-3.5 accent-brand-600"
              />
              Required
            </label>
            <Button loading={busy} onClick={() => void addGroup()}>
              Add group
            </Button>
          </div>
        </div>
      </Card>

      {loading && groups.length === 0 ? <Spinner label="Loading modifiers…" /> : null}
      {!loading && groups.length === 0 ? (
        <Empty
          title="No modifier groups"
          hint="Create a group above, then attach it to dishes in the Menu tab."
        />
      ) : null}

      <div className="grid gap-3 lg:grid-cols-2">
        {groups.map((group) => (
          <Card key={group.id} className="p-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-sm font-bold text-stone-900">{group.name}</p>
                <div className="mt-1 flex flex-wrap gap-1">
                  <Badge tone={group.selection_type === "SINGLE" ? "info" : "neutral"}>
                    {group.selection_type}
                  </Badge>
                  {group.is_required ? <Badge tone="warn">Required</Badge> : null}
                  {group.max_selections ? (
                    <Badge tone="neutral">max {group.max_selections}</Badge>
                  ) : null}
                  <Badge tone="brand">{group.item_count} dishes</Badge>
                </div>
              </div>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => void removeGroup(group)}
              >
                Delete
              </Button>
            </div>

            <ul className="mt-3 divide-y divide-stone-100">
              {group.options.map((option) => (
                <OptionRow
                  key={option.id}
                  token={token}
                  option={option}
                  onGroup={replaceGroup}
                  onDeleted={() => void load()}
                />
              ))}
              {group.options.length === 0 ? (
                <li className="py-2 text-[11px] text-stone-400">
                  No options yet.
                </li>
              ) : null}
            </ul>

            <AddOption token={token} groupId={group.id} onGroup={replaceGroup} />
          </Card>
        ))}
      </div>
    </div>
  );
}

function OptionRow({
  token,
  option,
  onGroup,
  onDeleted,
}: {
  token: string;
  option: AdminOption;
  onGroup: (group: AdminGroup) => void;
  onDeleted: () => void;
}) {
  const [name, setName] = useState(option.name);
  const [delta, setDelta] = useState(option.price_delta_npr);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const dirty = name !== option.name || delta !== option.price_delta_npr;

  async function save() {
    setBusy(true);
    setError(null);
    try {
      onGroup(
        await updateModifierOption(token, option.id, {
          name: name.trim(),
          price_delta_npr: delta,
        }),
      );
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : "Could not save the option.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function toggle(field: "is_default" | "is_available") {
    setBusy(true);
    setError(null);
    try {
      onGroup(
        await updateModifierOption(token, option.id, {
          [field]: field === "is_default" ? !option.is_default : !option.is_available,
        }),
      );
    } catch (toggleError) {
      setError(
        toggleError instanceof Error
          ? toggleError.message
          : "Could not update the option.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm(`Delete “${option.name}”?`)) return;
    setBusy(true);
    setError(null);
    try {
      await deleteModifierOption(token, option.id);
      onDeleted();
    } catch (deleteError) {
      setError(
        deleteError instanceof Error
          ? deleteError.message
          : "Could not delete the option.",
      );
      setBusy(false);
    }
  }

  return (
    <li className="py-2">
      <div className="flex items-center gap-1.5">
        <input
          value={name}
          onChange={(event) => setName(event.target.value)}
          aria-label="Option name"
          className="min-w-0 flex-1 rounded-lg border border-stone-200 px-2 py-1 text-xs"
        />
        <div className="relative w-24 shrink-0">
          <span className="pointer-events-none absolute left-2 top-1/2 -translate-y-1/2 text-[10px] text-stone-400">
            +रू
          </span>
          <input
            value={delta}
            onChange={(event) => setDelta(event.target.value)}
            inputMode="decimal"
            aria-label="Price delta"
            className="w-full rounded-lg border border-stone-200 py-1 pl-7 pr-1 text-right text-xs"
          />
        </div>
        {dirty ? (
          <Button size="sm" loading={busy} onClick={() => void save()}>
            Save
          </Button>
        ) : null}
        <button
          type="button"
          onClick={() => void toggle("is_default")}
          disabled={busy}
          title="Default option"
          className={`rounded-lg px-1.5 py-1 text-[10px] font-bold ${
            option.is_default
              ? "bg-brand-600 text-white"
              : "bg-stone-100 text-stone-500"
          }`}
        >
          ★
        </button>
        <button
          type="button"
          onClick={() => void toggle("is_available")}
          disabled={busy}
          title="Availability"
          className={`rounded-lg px-1.5 py-1 text-[10px] font-bold ${
            option.is_available
              ? "bg-emerald-50 text-emerald-700"
              : "bg-red-50 text-red-700"
          }`}
        >
          {option.is_available ? "ON" : "OFF"}
        </button>
        <button
          type="button"
          onClick={() => void remove()}
          disabled={busy}
          aria-label={`Delete ${option.name}`}
          className="rounded-lg px-1.5 py-1 text-[11px] font-bold text-stone-400 hover:text-red-600"
        >
          ×
        </button>
      </div>
      {error ? (
        <p className="mt-1 text-[10px] font-medium text-red-700">{error}</p>
      ) : null}
    </li>
  );
}

function AddOption({
  token,
  groupId,
  onGroup,
}: {
  token: string;
  groupId: string;
  onGroup: (group: AdminGroup) => void;
}) {
  const [name, setName] = useState("");
  const [delta, setDelta] = useState("0.00");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function add() {
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      onGroup(
        await createModifierOption(token, groupId, {
          name: name.trim(),
          price_delta_npr: delta || "0.00",
        }),
      );
      setName("");
      setDelta("0.00");
    } catch (createError) {
      setError(
        createError instanceof Error
          ? createError.message
          : "Could not add the option.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-2">
      <div className="flex items-center gap-1.5">
        <input
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="New option (e.g. No Onion)"
          className="min-w-0 flex-1 rounded-lg border border-dashed border-stone-300 px-2 py-1.5 text-xs"
        />
        <input
          value={delta}
          onChange={(event) => setDelta(event.target.value)}
          inputMode="decimal"
          aria-label="New option price delta"
          className="w-20 rounded-lg border border-dashed border-stone-300 px-1 py-1.5 text-right text-xs"
        />
        <Button
          size="sm"
          variant="secondary"
          loading={busy}
          onClick={() => void add()}
          disabled={!name.trim()}
        >
          Add
        </Button>
      </div>
      {error ? (
        <p className="mt-1 text-[10px] font-medium text-red-700">{error}</p>
      ) : null}
    </div>
  );
}
