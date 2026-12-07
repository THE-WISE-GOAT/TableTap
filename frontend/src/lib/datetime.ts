export const KATHMANDU_TZ = "Asia/Kathmandu";

/** Format an API timestamp in Nepal time (Asia/Kathmandu). */
export function formatKathmandu(
  value: string | null | undefined,
  options: Intl.DateTimeFormatOptions = { dateStyle: "medium" },
): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: KATHMANDU_TZ,
    ...options,
  }).format(date);
}

export function formatKathmanduDateTime(value: string | null | undefined): string {
  return formatKathmandu(value, { dateStyle: "medium", timeStyle: "short" });
}

/** Whole days remaining, rounded up, never negative. */
export function remainingDays(value: string | null | undefined): number {
  if (!value) return 0;
  const ms = new Date(value).getTime() - Date.now();
  return Math.max(0, Math.ceil(ms / 86_400_000));
}

/** "3 days, 4 hours" / "42 minutes" for grace-period countdowns. */
export function remainingText(value: string | null | undefined): string {
  if (!value) return "no time left";
  const ms = new Date(value).getTime() - Date.now();
  if (ms <= 0) return "ended";
  const totalMinutes = Math.ceil(ms / 60_000);
  const days = Math.floor(totalMinutes / (60 * 24));
  const hours = Math.floor((totalMinutes % (60 * 24)) / 60);
  const minutes = totalMinutes % 60;
  if (days > 0) return `${days} day${days === 1 ? "" : "s"}, ${hours} hour${hours === 1 ? "" : "s"}`;
  if (hours > 0) return `${hours} hour${hours === 1 ? "" : "s"}, ${minutes} min`;
  return `${minutes} min`;
}

export function planLabel(code: string | null | undefined): string {
  switch (code) {
    case "1M":
      return "1 Month";
    case "3M":
      return "3 Months";
    case "6M":
      return "6 Months";
    case "1Y":
      return "1 Year";
    default:
      return code ?? "No plan";
  }
}
