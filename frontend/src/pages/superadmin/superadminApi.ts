import { API_BASE_URL } from "../../lib/api";

export type SuperadminUser = {
  id: string;
  email: string;
  full_name: string;
  avatar_url?: string | null;
};

export type TenantAdmin = {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
};

export type SubscriptionSummary = {
  plan_code: string | null;
  plan_name: string | null;
  status: "ACTIVE" | "GRACE_PERIOD" | "EXPIRED";
  starts_at: string | null;
  ends_at: string | null;
  grace_ends_at: string | null;
  manual_cutoff: boolean;
};

export type SuperadminRestaurant = {
  id: string;
  name: string;
  slug: string;
  address: string | null;
  phone: string | null;
  vat_percent: string;
  service_charge_percent: string;
  primary_color: string;
  accent_color: string;
  logo_url: string | null;
  starter_template: string | null;
  is_active: boolean;
  created_at: string;
  admin: TenantAdmin | null;
  subscription: SubscriptionSummary | null;
};

export type StarterTemplate = {
  code: string;
  name: string;
  description: string;
  primary_color: string;
  accent_color: string;
  vat_percent: string;
  service_charge_percent: string;
  tables: number;
  categories: number;
  items: number;
  groups: number;
};

export type PlanOut = {
  id: string;
  code: string;
  name: string;
  duration_days: number;
  price_npr: string;
  is_active: boolean;
};

export type SaasPayment = {
  id: string;
  restaurant_id: string;
  restaurant_name: string | null;
  restaurant_slug: string | null;
  subscription_id: string | null;
  plan_id: string;
  plan_code: string | null;
  amount_npr: string;
  payment_method: string;
  reference_code: string;
  proof_image_url: string | null;
  status: "PENDING" | "APPROVED" | "REJECTED";
  notes: string | null;
  reviewed_at: string | null;
  created_at: string;
};

export type SuperadminLoginResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
  admin: SuperadminUser;
};

export type DemoAdminTokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: TenantAdmin & { role: "ADMIN" };
  restaurant: {
    id: string;
    name: string;
    slug: string;
    address: string | null;
    phone: string | null;
    currency: string;
    vat_percent: string;
    service_charge_percent: string;
    is_active: boolean;
  };
};

export class SuperadminApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "SuperadminApiError";
    this.status = status;
  }
}

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: unknown } | undefined;
    if (first && typeof first.msg === "string") return first.msg;
  }
  if (status === 401) return "Your platform session expired. Sign in again.";
  if (status === 403) return "This account is not a platform superadmin.";
  if (status === 404) return "That record no longer exists.";
  if (status === 409) return "That already exists or conflicts with a current state.";
  if (status >= 500) return "The platform server had a problem. Try again.";
  return "The request could not be completed.";
}

async function send<T>(
  path: string,
  token: string | null,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  } catch {
    throw new SuperadminApiError(0, "Cannot reach the server. Check the connection.");
  }

  if (response.status === 401 && token) {
    window.dispatchEvent(new Event("tabletap:superadmin-unauthorized"));
    throw new SuperadminApiError(401, "Your platform session expired. Sign in again.");
  }

  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      // Non-JSON error body.
    }
    throw new SuperadminApiError(response.status, errorMessage(response.status, body));
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function superadminLogin(
  email: string,
  password: string,
): Promise<SuperadminLoginResponse> {
  return send("/api/superadmin/auth/login", null, {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function updateSuperadminProfile(
  token: string,
  fullName: string,
): Promise<SuperadminUser> {
  return send("/api/superadmin/auth/profile", token, {
    method: "PATCH",
    body: JSON.stringify({ full_name: fullName }),
  });
}

export function changeSuperadminPassword(
  token: string,
  currentPassword: string,
  newPassword: string,
): Promise<{ message: string; access_token: string; expires_in: number }> {
  return send("/api/superadmin/auth/password", token, {
    method: "POST",
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  });
}

export function uploadSuperadminAvatar(
  token: string,
  file: File,
): Promise<SuperadminUser> {
  const body = new FormData();
  body.append("file", file);
  return send("/api/superadmin/auth/avatar", token, { method: "POST", body });
}

export function resetAdminPassword(
  token: string,
  restaurantId: string,
  newPassword: string,
): Promise<{ message: string; admin_email: string }> {
  return send(
    `/api/superadmin/restaurants/${encodeURIComponent(restaurantId)}/admin-password`,
    token,
    {
      method: "POST",
      body: JSON.stringify({ new_password: newPassword }),
    },
  );
}

export function fetchRestaurants(token: string): Promise<SuperadminRestaurant[]> {
  return send("/api/superadmin/restaurants", token);
}

export function createRestaurant(
  token: string,
  payload: {
    name: string;
    slug: string;
    address: string | null;
    phone: string | null;
    vat_percent: string;
    service_charge_percent: string;
    plan_code: string;
    template_code: string | null;
    admin: { full_name: string; email: string; password: string };
  },
): Promise<SuperadminRestaurant> {
  return send("/api/superadmin/restaurants", token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchStarterTemplates(token: string): Promise<StarterTemplate[]> {
  return send("/api/superadmin/starter-templates", token);
}

export function updateRestaurantStatus(
  token: string,
  restaurantId: string,
  payload: { manual_cutoff?: boolean; is_active?: boolean; admin_password?: string },
): Promise<SuperadminRestaurant> {
  return send(`/api/superadmin/restaurants/${encodeURIComponent(restaurantId)}/status`, token, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function assignSubscription(
  token: string,
  restaurantId: string,
  planCode: string,
): Promise<unknown> {
  return send(
    `/api/superadmin/restaurants/${encodeURIComponent(restaurantId)}/subscriptions`,
    token,
    {
      method: "POST",
      body: JSON.stringify({ plan_code: planCode }),
    },
  );
}

export function fetchPayments(
  token: string,
  status?: "PENDING" | "APPROVED" | "REJECTED",
): Promise<SaasPayment[]> {
  const suffix = status ? `?status=${status}` : "";
  return send(`/api/superadmin/payments${suffix}`, token);
}

export function reviewPayment(
  token: string,
  paymentId: string,
  payload: { status: "APPROVED" | "REJECTED"; notes?: string | null },
): Promise<SaasPayment> {
  return send(`/api/superadmin/payments/${encodeURIComponent(paymentId)}`, token, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function demoAdminToken(token: string): Promise<DemoAdminTokenResponse> {
  return send("/api/superadmin/demo-admin-token", token, { method: "POST" });
}
