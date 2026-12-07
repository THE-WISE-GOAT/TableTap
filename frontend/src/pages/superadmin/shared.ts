import type { Tone } from "../staff/ui";
import type { SuperadminRestaurant } from "./superadminApi";

export type TenantStatus = "ACTIVE" | "GRACE_PERIOD" | "EXPIRED" | "SUSPENDED";

export const PLAN_OPTIONS = [
  { code: "1M", label: "1 Month", price: 1500 },
  { code: "3M", label: "3 Months", price: 4000 },
  { code: "6M", label: "6 Months", price: 7500 },
  { code: "1Y", label: "1 Year", price: 14000 },
] as const;

export function planPrice(code: string | null | undefined): number {
  return PLAN_OPTIONS.find((plan) => plan.code === code)?.price ?? 0;
}

export function tenantStatus(
  restaurant: SuperadminRestaurant,
): TenantStatus {
  if (!restaurant.subscription) return "EXPIRED";
  if (restaurant.subscription.manual_cutoff) return "SUSPENDED";
  return restaurant.subscription.status;
}

export function statusTone(status: TenantStatus): Tone {
  if (status === "ACTIVE") return "success";
  if (status === "GRACE_PERIOD") return "warn";
  return "danger";
}

export function statusLabel(status: TenantStatus): string {
  return status.replace("_", " ");
}

export function paymentMethodLabel(method: string): string {
  switch (method) {
    case "BANK_TRANSFER":
      return "Bank Transfer";
    case "ESEWA_QR":
      return "eSewa QR";
    case "KHALTI_QR":
      return "Khalti QR";
    case "CASH":
      return "Cash";
    default:
      return method;
  }
}
