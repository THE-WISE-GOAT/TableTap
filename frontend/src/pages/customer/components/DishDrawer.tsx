import { useEffect, useMemo, useState } from "react";
import {
  mediaUrl,
  type MenuItem,
  type ModifierGroup,
  type ModifierOption,
} from "../../../lib/api";
import { formatPaisa, nprToPaisa } from "../../../lib/money";
import { translate, type Lang, type StringKey } from "../../../lib/i18n";
import type { CartLine } from "../../../store/cart";
import { displayDescription, displayName } from "../filters";
import { AllergenWarning, DietBadges, VegMark } from "./Badges";
import { Sheet } from "./Sheet";

type DishDrawerProps = {
  item: MenuItem | null;
  open: boolean;
  onClose: () => void;
  lang: Lang;
  dataSaver: boolean;
  onAdd: (line: CartLine) => void;
};

const SPICE_KEYS: Record<string, StringKey> = {
  mild: "spiceMild",
  medium: "spiceMedium",
  hot: "spiceHot",
  "extra hot": "spiceExtraHot",
  "extra-hot": "spiceExtraHot",
};

function isSpiceGroup(group: ModifierGroup): boolean {
  return /spice/i.test(group.name);
}

/** Free "No onion" / "Less ice" style options are ingredient removals. */
function isRemovalOption(option: ModifierOption): boolean {
  return (
    nprToPaisa(option.price_delta_npr) === 0 &&
    /^(no|less|without|extra without)\b/i.test(option.name.trim())
  );
}

function spiceLabel(name: string, lang: Lang): string {
  const key = SPICE_KEYS[name.trim().toLowerCase()];
  return key ? translate(lang, key) : name;
}

export function DishDrawer({
  item,
  open,
  onClose,
  lang,
  dataSaver,
  onAdd,
}: DishDrawerProps) {
  const [selections, setSelections] = useState<Record<string, string[]>>({});
  const [quantity, setQuantity] = useState(1);
  const [notes, setNotes] = useState("");
  const t = (key: StringKey) => translate(lang, key);

  useEffect(() => {
    if (!open || !item) return;
    const next: Record<string, string[]> = {};
    for (const group of item.modifier_groups) {
      if (group.selection_type !== "SINGLE") continue;
      const available = group.options.filter((option) => option.is_available);
      const preset = available.find((option) => option.is_default) ?? available[0];
      if (preset && (group.is_required || preset.is_default)) next[group.id] = [preset.id];
    }
    setSelections(next);
    setQuantity(1);
    setNotes("");
  }, [item, open]);

  const selectedOptions = useMemo(() => {
    if (!item) return [] as ModifierOption[];
    return item.modifier_groups.flatMap((group) =>
      group.options.filter((option) => (selections[group.id] ?? []).includes(option.id)),
    );
  }, [item, selections]);

  if (!item) {
    return <Sheet open={false} onClose={onClose} title="">{null}</Sheet>;
  }

  const basePaisa = nprToPaisa(item.base_price_npr);
  const unitPaisa =
    basePaisa +
    selectedOptions.reduce((sum, option) => sum + nprToPaisa(option.price_delta_npr), 0);
  const totalPaisa = unitPaisa * quantity;

  const missing = item.modifier_groups.filter(
    (group) => group.is_required && (selections[group.id]?.length ?? 0) === 0,
  );

  const removalOptions = item.modifier_groups.flatMap((group) =>
    group.options
      .filter((option) => option.is_available && isRemovalOption(option))
      .map((option) => ({ group, option })),
  );

  function toggle(group: ModifierGroup, option: ModifierOption) {
    setSelections((previous) => {
      const current = previous[group.id] ?? [];
      if (group.selection_type === "SINGLE") {
        return { ...previous, [group.id]: [option.id] };
      }
      if (current.includes(option.id)) {
        return { ...previous, [group.id]: current.filter((id) => id !== option.id) };
      }
      const max = group.max_selections ?? Number.MAX_SAFE_INTEGER;
      if (current.length >= max) return previous;
      return { ...previous, [group.id]: [...current, option.id] };
    });
  }

  function handleAdd() {
    if (!item || missing.length > 0 || !item.is_available) return;
    const optionIds = item.modifier_groups.flatMap((group) => selections[group.id] ?? []);
    const optionLabels = selectedOptions.map((option) =>
      nprToPaisa(option.price_delta_npr) > 0
        ? `${option.name} (+${formatPaisa(nprToPaisa(option.price_delta_npr))})`
        : option.name,
    );
    const spiceGroup = item.modifier_groups.find(isSpiceGroup);
    const spiceOption = spiceGroup
      ? spiceGroup.options.find((option) => selections[spiceGroup.id]?.includes(option.id))
      : undefined;
    const trimmedNotes = notes.trim();

    onAdd({
      key: [
        item.id,
        [...optionIds].sort().join(","),
        spiceOption?.name ?? "",
        trimmedNotes,
      ].join("|"),
      menuItemId: item.id,
      name: item.name,
      nameNe: item.name_ne,
      quantity,
      unitPaisa,
      optionIds,
      optionLabels,
      spice: spiceOption?.name ?? null,
      notes: trimmedNotes || null,
      dietaryTags: item.dietary_tags,
    });
  }

  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={displayName(item, lang)}
      subtitle={displayDescription(item, lang) || undefined}
      footer={
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-3">
            <div>
              <p className="text-[12px] text-stone-500">
                {quantity} × {formatPaisa(unitPaisa)}
              </p>
              <p className="text-lg font-bold text-stone-900">{formatPaisa(totalPaisa)}</p>
            </div>
            <button
              type="button"
              onClick={handleAdd}
              disabled={!item.is_available || missing.length > 0}
              className="rounded-xl bg-brand-600 px-6 py-3.5 text-base font-semibold text-white shadow-sm disabled:bg-stone-300"
            >
              {t("addToOrder")}
            </button>
          </div>
          {missing.length > 0 ? (
            <p className="text-[12px] font-medium text-amber-700">
              {t("chooseOne")}: {missing.map((group) => group.name).join(", ")}
            </p>
          ) : null}
        </div>
      }
    >
      {mediaUrl(item.image_url) && !dataSaver ? (
        <img
          src={mediaUrl(item.image_url) ?? ""}
          alt=""
          loading="lazy"
          decoding="async"
          className="mt-3 h-52 w-full rounded-xl object-cover"
        />
      ) : null}

      <div className="mt-3 space-y-2">
        <div className="flex items-center justify-between gap-3">
          <p className="flex items-center gap-2 text-lg font-semibold text-brand-700">
            <VegMark
              tags={item.dietary_tags}
              label={item.dietary_tags.includes("NON_VEG") ? t("nonVeg") : t("veg")}
            />
            {formatPaisa(basePaisa)}
          </p>
          <div className="flex items-center gap-1 rounded-full border border-stone-200 p-1">
            <button
              type="button"
              onClick={() => setQuantity((value) => Math.max(1, value - 1))}
              disabled={quantity <= 1}
              className="h-10 w-10 rounded-full text-xl leading-none text-stone-600 disabled:opacity-30"
              aria-label="Decrease quantity"
            >
              −
            </button>
            <span className="w-8 text-center text-base font-semibold" aria-live="polite">
              {quantity}
            </span>
            <button
              type="button"
              onClick={() => setQuantity((value) => Math.min(99, value + 1))}
              className="h-10 w-10 rounded-full text-xl leading-none text-stone-600"
              aria-label="Increase quantity"
            >
              +
            </button>
          </div>
        </div>

        <DietBadges tags={item.dietary_tags} lang={lang} max={6} />
        <AllergenWarning allergens={item.allergen_warnings} label={t("contains")} />
      </div>

      {item.modifier_groups.map((group) => {
        if (isSpiceGroup(group)) {
          return (
            <section key={group.id} className="mt-5">
              <SectionHeading
                title={t("spiceLevel")}
                required={group.is_required}
                requiredLabel={t("required")}
              />
              <div className="mt-2 grid grid-cols-2 gap-2">
                {group.options
                  .filter((option) => option.is_available)
                  .map((option) => {
                    const checked = (selections[group.id] ?? []).includes(option.id);
                    return (
                      <button
                        key={option.id}
                        type="button"
                        aria-pressed={checked}
                        onClick={() => toggle(group, option)}
                        className={`rounded-xl border px-3.5 py-2.5 text-base font-medium transition ${
                          checked
                            ? "border-brand-600 bg-brand-50 text-brand-800"
                            : "border-stone-200 text-stone-600"
                        }`}
                      >
                        {spiceLabel(option.name, lang)}
                      </button>
                    );
                  })}
              </div>
            </section>
          );
        }

        const visible = group.options.filter(
          (option) => option.is_available && !isRemovalOption(option),
        );
        if (visible.length === 0) return null;

        return (
          <section key={group.id} className="mt-5">
            <SectionHeading
              title={group.name}
              hint={
                group.selection_type === "MULTI" && group.max_selections
                  ? `max ${group.max_selections}`
                  : group.selection_type === "MULTI"
                    ? t("addOns")
                    : undefined
              }
              required={group.is_required}
              requiredLabel={t("required")}
            />
            <ul className="mt-2 divide-y divide-stone-100 rounded-xl border border-stone-200">
              {visible.map((option) => {
                const checked = (selections[group.id] ?? []).includes(option.id);
                const delta = nprToPaisa(option.price_delta_npr);
                const max = group.max_selections ?? Number.MAX_SAFE_INTEGER;
                const atLimit =
                  group.selection_type === "MULTI" &&
                  !checked &&
                  (selections[group.id]?.length ?? 0) >= max;

                return (
                  <li key={option.id}>
                    <label
                      className={`flex cursor-pointer items-center justify-between gap-3 px-3 py-2.5 ${
                        atLimit ? "opacity-50" : ""
                      }`}
                    >
                      <span className="flex items-center gap-2.5">
                        <input
                          type={group.selection_type === "SINGLE" ? "radio" : "checkbox"}
                          name={`group-${group.id}`}
                          checked={checked}
                          disabled={atLimit}
                          onChange={() => toggle(group, option)}
                          className="h-4 w-4 accent-brand-600"
                        />
                        <span className="text-base text-stone-800">{option.name}</span>
                      </span>
                      <span className="text-sm font-medium text-stone-500">
                        {delta > 0 ? `+${formatPaisa(delta)}` : ""}
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}

      {removalOptions.length > 0 ? (
        <section className="mt-5">
          <SectionHeading title={t("removeIngredients")} />
          <div className="mt-2 flex flex-wrap gap-2">
            {removalOptions.map(({ group, option }) => {
              const checked = (selections[group.id] ?? []).includes(option.id);
              return (
                <button
                  key={option.id}
                  type="button"
                  aria-pressed={checked}
                  onClick={() => toggle(group, option)}
                  className={`rounded-full border px-3.5 py-2 text-sm font-medium transition ${
                    checked
                      ? "border-red-200 bg-red-50 text-red-700 line-through"
                      : "border-stone-200 text-stone-600"
                  }`}
                >
                  {option.name}
                </button>
              );
            })}
          </div>
        </section>
      ) : null}

      <section className="mt-5">
        <label htmlFor="kitchen-note" className="text-sm font-semibold text-stone-700">
          {t("kitchenNote")}
        </label>
        <textarea
          id="kitchen-note"
          value={notes}
          onChange={(event) => setNotes(event.target.value.slice(0, 280))}
          rows={2}
          maxLength={280}
          placeholder={t("kitchenNotePlaceholder")}
          className="mt-1.5 w-full resize-none rounded-xl border border-stone-200 px-3.5 py-2.5 text-base outline-none placeholder:text-stone-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20"
        />
      </section>
    </Sheet>
  );
}

function SectionHeading({
  title,
  hint,
  required,
  requiredLabel,
}: {
  title: string;
  hint?: string;
  required?: boolean;
  requiredLabel?: string;
}) {
  return (
    <div className="flex items-baseline justify-between gap-2">
      <h3 className="text-sm font-semibold uppercase tracking-wide text-stone-700">
        {title}
        {required ? (
          <span className="ml-1.5 rounded bg-brand-50 px-1 py-0.5 text-[10px] font-semibold normal-case tracking-normal text-brand-700">
            {requiredLabel}
          </span>
        ) : null}
      </h3>
      {hint ? <span className="text-[11px] text-stone-400">{hint}</span> : null}
    </div>
  );
}
