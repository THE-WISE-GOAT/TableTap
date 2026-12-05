/**
 * NPR display and integer-paisa helpers.
 *
 * `en-IN` grouping matches Nepal's lakh/crore convention:
 * 12345678.90 -> "रू 1,23,45,678.90".
 *
 * The client computes totals only to preview them; the server recomputes every
 * price from its own menu rows when the order is placed.
 */
const npr = new Intl.NumberFormat("en-IN", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatNpr(amount: string | number): string {
  const value = typeof amount === "string" ? Number(amount) : amount;
  if (!Number.isFinite(value)) return "रू —";
  return `रू ${npr.format(value)}`;
}

/** Parse a decimal NPR string into integer paisa without float drift. */
export function nprToPaisa(value: string | number): number {
  const text = typeof value === "number" ? value.toFixed(2) : value.trim();
  const match = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(text);
  if (!match) {
    const fallback = Number(text);
    return Number.isFinite(fallback) ? Math.round(fallback * 100) : 0;
  }
  const [, sign, rupees, cents = ""] = match;
  const minor = Number(rupees) * 100 + Number((cents + "00").slice(0, 2));
  return sign === "-" ? -minor : minor;
}

export function formatPaisa(paisa: number): string {
  return formatNpr((paisa / 100).toFixed(2));
}
