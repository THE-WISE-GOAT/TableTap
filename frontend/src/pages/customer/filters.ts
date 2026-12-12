import type { MenuItem } from "../../lib/api";
import type { Lang, StringKey } from "../../lib/i18n";

export type DietFilterId = "lactose" | "sugar" | "vegan" | "vegetarian" | "gluten";

export type DietFilter = {
  id: DietFilterId;
  labelKey: StringKey;
  tags: string[];
};

/** Each pill maps to one or more dietary tags; Vegan also satisfies Vegetarian. */
export const DIET_FILTERS: DietFilter[] = [
  { id: "lactose", labelKey: "lactoseFree", tags: ["LACTOSE_FREE"] },
  { id: "sugar", labelKey: "lowSugar", tags: ["LOW_SUGAR", "DIABETIC_FRIENDLY"] },
  { id: "vegan", labelKey: "vegan", tags: ["VEGAN"] },
  { id: "vegetarian", labelKey: "vegetarian", tags: ["VEGETARIAN", "VEGAN"] },
  { id: "gluten", labelKey: "glutenFree", tags: ["GLUTEN_FREE"] },
];

const TAG_LABELS: Record<string, { en: string; ne: string }> = {
  LACTOSE_FREE: { en: "Lactose-free", ne: "ल्याक्टोज-रहित" },
  LOW_SUGAR: { en: "Low sugar", ne: "कम चिनी" },
  DIABETIC_FRIENDLY: { en: "Diabetic-friendly", ne: "मधुमेह-मैत्री" },
  VEGAN: { en: "Vegan", ne: "भिगन" },
  VEGETARIAN: { en: "Vegetarian", ne: "शाकाहारी" },
  GLUTEN_FREE: { en: "Gluten-free", ne: "ग्लुटेन-रहित" },
  NUT_FREE: { en: "Nut-free", ne: "नट-रहित" },
  NON_VEG: { en: "Non-veg", ne: "मासाहारी" },
  HALAL: { en: "Halal", ne: "हलाल" },
  SPICY: { en: "Spicy", ne: "पिरो" },
};

/** Turn a seed allergen such as "milk" into the warning label diners expect. */
const ALLERGEN_LABELS: Record<string, string> = {
  milk: "Dairy",
  dairy: "Dairy",
  nuts: "Nuts",
  nut: "Nuts",
  gluten: "Gluten",
  egg: "Egg",
  soy: "Soy",
  sesame: "Sesame",
  fish: "Fish",
  mustard: "Mustard",
  oats: "Oats",
  millet: "Millet",
};

export function allergenLabel(allergen: string): string {
  return (
    ALLERGEN_LABELS[allergen.toLowerCase()] ??
    allergen.charAt(0).toUpperCase() + allergen.slice(1)
  );
}

export function dietaryLabel(tag: string, lang: Lang): string {
  const entry = TAG_LABELS[tag];
  if (entry) return entry[lang];
  return tag
    .toLowerCase()
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function tagTone(tag: string): string {
  switch (tag) {
    case "VEGAN":
    case "VEGETARIAN":
      return "bg-emerald-50 text-emerald-700 ring-emerald-600/20";
    case "GLUTEN_FREE":
      return "bg-amber-50 text-amber-800 ring-amber-600/20";
    case "LACTOSE_FREE":
      return "bg-sky-50 text-sky-700 ring-sky-600/20";
    case "LOW_SUGAR":
    case "DIABETIC_FRIENDLY":
      return "bg-violet-50 text-violet-700 ring-violet-600/20";
    case "NUT_FREE":
    case "HALAL":
      return "bg-teal-50 text-teal-700 ring-teal-600/20";
    case "NON_VEG":
      return "bg-rose-50 text-rose-700 ring-rose-600/20";
    case "SPICY":
      return "bg-orange-50 text-orange-700 ring-orange-600/20";
    default:
      return "bg-stone-100 text-stone-600 ring-stone-500/20";
  }
}

/** Stable order for allergen chips, familiar first. */
export const ALLERGEN_ORDER = [
  "gluten",
  "milk",
  "egg",
  "nuts",
  "sesame",
  "soy",
  "fish",
  "mustard",
  "oats",
  "millet",
];

/** Hide any dish whose allergen warnings include a selected allergen. */
export function matchesAllergens(item: MenuItem, avoid: string[]): boolean {
  if (avoid.length === 0) return true;
  const warnings = item.allergen_warnings.map((warning) => warning.trim().toLowerCase());
  return !avoid.some((allergen) => warnings.includes(allergen.toLowerCase()));
}

/** All selected pills must match (AND); a pill matches any of its tags. */
export function matchesDiet(item: MenuItem, active: DietFilterId[]): boolean {
  if (active.length === 0) return true;
  return active.every((id) => {
    const filter = DIET_FILTERS.find((f) => f.id === id);
    if (!filter) return true;
    return filter.tags.some((tag) => item.dietary_tags.includes(tag));
  });
}

export function matchesSearch(item: MenuItem, query: string, lang: Lang): boolean {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  const haystack = [
    item.name,
    item.name_ne ?? "",
    item.description ?? "",
    item.description_ne ?? "",
    ...item.dietary_tags.map((tag) => dietaryLabel(tag, lang)),
    ...item.allergen_warnings,
  ]
    .join(" ")
    .toLowerCase();
  return needle.split(/\s+/).every((word) => haystack.includes(word));
}

export function displayName(item: MenuItem, lang: Lang): string {
  return lang === "ne" && item.name_ne ? item.name_ne : item.name;
}

export function displayDescription(item: MenuItem, lang: Lang): string {
  return lang === "ne" && item.description_ne
    ? item.description_ne
    : (item.description ?? "");
}
