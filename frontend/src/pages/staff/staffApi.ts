import { API_BASE_URL } from "../../lib/api";

export { API_BASE_URL };

export type Role = "ADMIN" | "STAFF";

export type StaffUser = {
  id: string;
  full_name: string;
  email: string;
  role: Role;
  avatar_url?: string | null;
};

export type LoginResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: StaffUser;
  restaurant: {
    id: string;
    name: string;
    slug: string;
    address: string | null;
    phone: string | null;
    currency: string;
    vat_percent: string;
    service_charge_percent: string;
    primary_color?: string;
    accent_color?: string;
    logo_url?: string | null;
    is_active: boolean;
  };
};

export type KdsLine = {
  name: string;
  name_ne: string | null;
  quantity: number;
  modifiers: string[];
  spice: string | null;
  notes: string | null;
  dietary_tags: string[];
  allergen_warnings: string[];
  line_total_npr: string;
};

export type KdsOrder = {
  id: string;
  order_number: string;
  status: "PENDING" | "ACCEPTED" | "PREPARING" | "READY" | "SERVED" | "CANCELLED";
  mode: "dine_in" | "takeaway";
  table_number: string | null;
  table_label: string | null;
  session_id: string;
  notes: string | null;
  customer_name: string | null;
  customer_phone: string | null;
  /** PAID / PENDING / UNPAID / FAILED, from the session bill. */
  payment_status: "PAID" | "PENDING" | "UNPAID" | "FAILED";
  payment_method: string | null;
  grand_total_npr: string;
  amount_due_npr: string;
  created_at: string;
  updated_at: string;
  lines: KdsLine[];
  subtotal_npr: string;
};

export type ActiveBill = {
  id: string;
  session_id: string;
  mode: "dine_in" | "takeaway";
  table_number: string | null;
  table_label: string | null;
  customer_name: string | null;
  customer_phone: string | null;
  status: string;
  payment_method: string | null;
  subtotal_npr: string;
  service_charge_npr: string;
  vat_npr: string;
  grand_total_npr: string;
  created_at: string;
  paid_at: string | null;
};

export type StockItem = {
  id: string;
  name: string;
  name_ne: string | null;
  category_name: string;
  base_price_npr: string;
  is_available: boolean;
  dietary_tags: string[];
};

export type RestaurantTable = {
  id: string;
  table_number: string;
  label: string | null;
  is_active: boolean;
  is_takeaway?: boolean;
  qr_token: string;
  customer_url: string;
};

export type AdminOption = {
  id: string;
  name: string;
  price_delta_npr: string;
  is_default: boolean;
  is_available: boolean;
  sort_order: number;
};

export type AdminGroup = {
  id: string;
  name: string;
  selection_type: "SINGLE" | "MULTI";
  is_required: boolean;
  max_selections: number | null;
  sort_order: number;
  options: AdminOption[];
  item_count: number;
};

export type AdminItem = {
  id: string;
  category_id: string;
  name: string;
  name_ne: string | null;
  description: string | null;
  description_ne: string | null;
  base_price_npr: string;
  image_url: string | null;
  is_available: boolean;
  dietary_tags: string[];
  allergen_warnings: string[];
  spice_customizable: boolean;
  modifier_group_ids: string[];
};

export type AdminCategory = {
  id: string;
  name: string;
  name_ne: string | null;
  sort_order: number;
  items: AdminItem[];
};

export type AdminMenu = {
  categories: AdminCategory[];
  modifier_groups: AdminGroup[];
};

export type StaffMember = {
  id: string;
  full_name: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
};

export type RestaurantSettings = {
  name: string;
  slug: string;
  currency: string;
  vat_percent: string;
  service_charge_percent: string;
  primary_color: string;
  accent_color: string;
  logo_url: string | null;
  receipt_header: string | null;
  receipt_footer: string | null;
  esewa_product_code: string | null;
  esewa_secret_key_set: boolean;
  khalti_secret_key_set: boolean;
  esewa_env: string;
  khalti_env: string;
};

export type TopDish = {
  name: string;
  quantity: number;
  revenue_npr: string;
};

export type Analytics = {
  date: string;
  timezone: string;
  currency: string;
  revenue_npr: string;
  paid_bills: number;
  orders: number;
  items_sold: number;
  average_bill_npr: string;
  dine_in_npr: string;
  takeaway_npr: string;
  service_charge_npr: string;
  vat_npr: string;
  top_dishes: TopDish[];
};

// ---------------------------------------------------------------------------
// SaaS subscription and billing
// ---------------------------------------------------------------------------
export type PlanOut = {
  id: string;
  code: string;
  name: string;
  duration_days: number;
  price_npr: string;
  is_active: boolean;
};

export type SaasPaymentMethod =
  | "BANK_TRANSFER"
  | "ESEWA_QR"
  | "KHALTI_QR"
  | "CASH";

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

export type SubscriptionState = "ACTIVE" | "GRACE_PERIOD" | "EXPIRED" | "SUSPENDED";

export type AdminSubscriptionStatus = {
  restaurant_id: string;
  restaurant_name: string;
  plan: PlanOut | null;
  status: SubscriptionState;
  starts_at: string | null;
  ends_at: string | null;
  grace_ends_at: string | null;
  manual_cutoff: boolean;
  available_plans: PlanOut[];
  payments: SaasPayment[];
};

export class StaffApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "StaffApiError";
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
  if (status === 401) return "Your session expired. Sign in again.";
  if (status === 403) return "Your role cannot do that.";
  if (status === 404) return "That item no longer exists.";
  if (status === 409) return "That already exists.";
  if (status >= 500) return "The server had a problem. Try again.";
  return "The request could not be completed.";
}

async function send<T>(
  path: string,
  token: string | null,
  init: RequestInit = {},
): Promise<T> {
  const isForm = init.body instanceof FormData;
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !isForm) headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  } catch {
    throw new StaffApiError(0, "Cannot reach the server. Check the connection.");
  }

  if (response.status === 401) {
    // A wrong password on the login form has no token to expire; only a
    // previously authenticated request should sign the tab out.
    if (token) window.dispatchEvent(new Event("tabletap:staff-unauthorized"));
    throw new StaffApiError(401, "Your session expired. Sign in again.");
  }

  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      // Non-JSON error body.
    }
    throw new StaffApiError(response.status, errorMessage(response.status, body));
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

async function sendBlob(
  path: string,
  token: string,
): Promise<Blob> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
  } catch {
    throw new StaffApiError(0, "Cannot reach the server. Check the connection.");
  }
  if (response.status === 401) {
    window.dispatchEvent(new Event("tabletap:staff-unauthorized"));
    throw new StaffApiError(401, "Your session expired. Sign in again.");
  }
  if (!response.ok) {
    throw new StaffApiError(response.status, "The file could not be downloaded.");
  }
  return response.blob();
}

const enc = encodeURIComponent;

export function mediaUrl(url: string | null): string | null {
  if (!url) return null;
  if (/^https?:\/\//i.test(url) || url.startsWith("data:")) return url;
  if (url.startsWith("/assets/")) return url;
  return `${API_BASE_URL}${url}`;
}

// ---------------------------------------------------------------------------
// Auth
// ---------------------------------------------------------------------------
export function login(
  slug: string,
  email: string,
  password: string,
): Promise<LoginResponse> {
  return send<LoginResponse>("/api/auth/login", null, {
    method: "POST",
    body: JSON.stringify({ email, password, restaurant_slug: slug }),
  });
}

export function updateMyProfile(
  token: string,
  fullName: string,
): Promise<StaffUser> {
  return send("/api/auth/me", token, {
    method: "PATCH",
    body: JSON.stringify({ full_name: fullName }),
  });
}

export function changeMyPassword(
  token: string,
  currentPassword: string,
  newPassword: string,
): Promise<{ message: string; access_token: string; expires_in: number }> {
  return send("/api/auth/me/password", token, {
    method: "POST",
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  });
}

export function uploadMyAvatar(
  token: string,
  file: File,
): Promise<StaffUser> {
  const body = new FormData();
  body.append("file", file);
  return send("/api/auth/me/avatar", token, { method: "POST", body });
}

// ---------------------------------------------------------------------------
// Staff floor
// ---------------------------------------------------------------------------
export function fetchKdsOrders(
  token: string,
  slug: string,
): Promise<{ orders: KdsOrder[]; server_time: string }> {
  return send(`/api/staff/r/${enc(slug)}/orders`, token);
}

export function updateOrderStatus(
  token: string,
  orderId: string,
  status: string,
  options?: { collectPayment?: boolean },
): Promise<unknown> {
  return send(`/api/staff/orders/${enc(orderId)}/status`, token, {
    method: "PATCH",
    body: JSON.stringify({
      status,
      collect_payment: options?.collectPayment ?? false,
    }),
  });
}

export function fetchBills(
  token: string,
  slug: string,
  includePaid: boolean,
): Promise<ActiveBill[]> {
  return send(
    `/api/staff/r/${enc(slug)}/bills?include_paid=${includePaid ? "true" : "false"}`,
    token,
  );
}

export function settleCashBill(token: string, billId: string): Promise<unknown> {
  return send(`/api/staff/bills/${enc(billId)}/cash`, token, { method: "POST" });
}

export function fetchStock(token: string, slug: string): Promise<StockItem[]> {
  return send(`/api/staff/r/${enc(slug)}/menu/stock`, token);
}

export function setItemAvailability(
  token: string,
  slug: string,
  itemId: string,
  isAvailable: boolean,
): Promise<{ id: string; name: string; is_available: boolean }> {
  return send(`/api/staff/r/${enc(slug)}/menu/items/${enc(itemId)}/availability`, token, {
    method: "PATCH",
    body: JSON.stringify({ is_available: isAvailable }),
  });
}

// ---------------------------------------------------------------------------
// Tables and QR
// ---------------------------------------------------------------------------
export function fetchTables(
  token: string,
  slug: string,
): Promise<RestaurantTable[]> {
  return send(`/api/staff/r/${enc(slug)}/tables`, token);
}

export function createTable(
  token: string,
  slug: string,
  payload: { table_number: string; label: string | null },
): Promise<RestaurantTable> {
  return send(`/api/staff/r/${enc(slug)}/tables`, token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateTable(
  token: string,
  slug: string,
  tableId: string,
  payload: { label?: string | null; is_active?: boolean },
): Promise<RestaurantTable> {
  return send(`/api/staff/r/${enc(slug)}/tables/${enc(tableId)}`, token, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchQrBlob(
  token: string,
  slug: string,
  tableId: string,
  format: "svg" | "png",
): Promise<Blob> {
  const suffix = format === "png" ? "/qr.png?size=2048" : "/qr.svg";
  return sendBlob(`/api/staff/r/${enc(slug)}/tables/${enc(tableId)}${suffix}`, token);
}

export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------------------------------------------------------------------------
// Admin menu
// ---------------------------------------------------------------------------
export function fetchAdminMenu(
  token: string,
  slug: string,
): Promise<AdminMenu> {
  return send(`/api/admin/r/${enc(slug)}/menu`, token);
}

export function createCategory(
  token: string,
  slug: string,
  payload: { name: string; name_ne?: string | null; sort_order?: number },
): Promise<AdminCategory> {
  return send(`/api/admin/r/${enc(slug)}/categories`, token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateCategory(
  token: string,
  categoryId: string,
  payload: { name?: string; name_ne?: string | null; sort_order?: number },
): Promise<AdminCategory> {
  return send(`/api/admin/categories/${enc(categoryId)}`, token, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteCategory(
  token: string,
  categoryId: string,
): Promise<void> {
  return send(`/api/admin/categories/${enc(categoryId)}`, token, {
    method: "DELETE",
  });
}

export type ItemPayload = {
  category_id: string;
  name: string;
  name_ne: string | null;
  description: string | null;
  description_ne: string | null;
  base_price_npr: string;
  is_available: boolean;
  dietary_tags: string[];
  allergen_warnings: string[];
  spice_customizable: boolean;
  modifier_group_ids: string[];
};

export function createItem(
  token: string,
  slug: string,
  payload: ItemPayload,
): Promise<AdminItem> {
  return send(`/api/admin/r/${enc(slug)}/items`, token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateItem(
  token: string,
  itemId: string,
  payload: Partial<ItemPayload>,
): Promise<AdminItem> {
  return send(`/api/admin/items/${enc(itemId)}`, token, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteItem(token: string, itemId: string): Promise<void> {
  return send(`/api/admin/items/${enc(itemId)}`, token, { method: "DELETE" });
}

export function uploadItemImage(
  token: string,
  slug: string,
  itemId: string,
  file: File,
): Promise<AdminItem> {
  const body = new FormData();
  body.append("file", file);
  return send(`/api/admin/r/${enc(slug)}/items/${enc(itemId)}/image`, token, {
    method: "POST",
    body,
  });
}

export function createModifierGroup(
  token: string,
  slug: string,
  payload: {
    name: string;
    selection_type: "SINGLE" | "MULTI";
    is_required: boolean;
    max_selections: number | null;
  },
): Promise<AdminGroup> {
  return send(`/api/admin/r/${enc(slug)}/modifier-groups`, token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteModifierGroup(
  token: string,
  groupId: string,
): Promise<void> {
  return send(`/api/admin/modifier-groups/${enc(groupId)}`, token, {
    method: "DELETE",
  });
}

export function createModifierOption(
  token: string,
  groupId: string,
  payload: {
    name: string;
    price_delta_npr: string;
    is_default?: boolean;
    is_available?: boolean;
  },
): Promise<AdminGroup> {
  return send(`/api/admin/modifier-groups/${enc(groupId)}/options`, token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateModifierOption(
  token: string,
  optionId: string,
  payload: {
    name?: string;
    price_delta_npr?: string;
    is_default?: boolean;
    is_available?: boolean;
  },
): Promise<AdminGroup> {
  return send(`/api/admin/modifier-options/${enc(optionId)}`, token, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteModifierOption(
  token: string,
  optionId: string,
): Promise<void> {
  return send(`/api/admin/modifier-options/${enc(optionId)}`, token, {
    method: "DELETE",
  });
}

// ---------------------------------------------------------------------------
// Team, settings and analytics
// ---------------------------------------------------------------------------
export function fetchStaffMembers(
  token: string,
  slug: string,
): Promise<StaffMember[]> {
  return send(`/api/admin/r/${enc(slug)}/staff`, token);
}

export function createStaffMember(
  token: string,
  slug: string,
  payload: {
    full_name: string;
    email: string;
    password: string;
    role: Role;
  },
): Promise<StaffMember> {
  return send(`/api/admin/r/${enc(slug)}/staff`, token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateStaffMember(
  token: string,
  userId: string,
  payload: {
    full_name?: string;
    role?: Role;
    is_active?: boolean;
    password?: string;
  },
): Promise<StaffMember> {
  return send(`/api/admin/staff/${enc(userId)}`, token, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function resetStaffPassword(
  token: string,
  userId: string,
  newPassword: string,
): Promise<StaffMember> {
  return send(`/api/admin/staff/${enc(userId)}/password`, token, {
    method: "POST",
    body: JSON.stringify({ new_password: newPassword }),
  });
}

export function fetchSettings(
  token: string,
  slug: string,
): Promise<RestaurantSettings> {
  return send(`/api/admin/r/${enc(slug)}/settings`, token);
}

export function updateSettings(
  token: string,
  slug: string,
  payload: {
    vat_percent?: string;
    service_charge_percent?: string;
    primary_color?: string;
    accent_color?: string;
    logo_url?: string;
    receipt_header?: string;
    receipt_footer?: string;
    esewa_product_code?: string;
    esewa_secret_key?: string;
    khalti_secret_key?: string;
  },
): Promise<RestaurantSettings> {
  return send(`/api/admin/r/${enc(slug)}/settings`, token, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchAnalytics(
  token: string,
  slug: string,
  date: string,
): Promise<Analytics> {
  return send(`/api/admin/r/${enc(slug)}/analytics?date=${enc(date)}`, token);
}

export function fetchSubscriptionStatus(
  token: string,
): Promise<AdminSubscriptionStatus> {
  return send("/api/admin/subscription/status", token);
}

export function requestRenewal(
  token: string,
  payload: {
    plan_code: string;
    payment_method: SaasPaymentMethod;
    reference_code: string;
    notes?: string | null;
    proof?: File | null;
  },
): Promise<SaasPayment> {
  const body = new FormData();
  body.append("plan_code", payload.plan_code);
  body.append("payment_method", payload.payment_method);
  body.append("reference_code", payload.reference_code);
  if (payload.notes) body.append("notes", payload.notes);
  if (payload.proof) body.append("proof", payload.proof);
  return send("/api/admin/subscription/renew", token, {
    method: "POST",
    body,
  });
}

export function downloadAnalyticsCsv(
  token: string,
  slug: string,
  date: string,
): Promise<Blob> {
  return sendBlob(
    `/api/admin/r/${enc(slug)}/analytics/export.csv?date=${enc(date)}`,
    token,
  );
}
