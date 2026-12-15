export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? __API_BASE_URL__;

/** Decimals arrive as strings from the API; never parse them into floats for math. */
export type ModifierOption = {
  id: string;
  name: string;
  price_delta_npr: string;
  is_default: boolean;
  is_available: boolean;
};

export type ModifierGroup = {
  id: string;
  name: string;
  selection_type: "SINGLE" | "MULTI";
  is_required: boolean;
  max_selections: number | null;
  options: ModifierOption[];
};

export type MenuItem = {
  id: string;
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
  modifier_groups: ModifierGroup[];
};

export type MenuCategory = {
  id: string;
  name: string;
  name_ne: string | null;
  sort_order: number;
  items: MenuItem[];
};

export type Restaurant = {
  id: string;
  name: string;
  slug: string;
  address: string | null;
  phone: string | null;
  currency: string;
  vat_percent: string;
  service_charge_percent: string;
  primary_color: string;
  accent_color: string;
  logo_url: string | null;
  is_active: boolean;
};

export type MenuContext = {
  restaurant: Restaurant;
  mode: "dine_in" | "takeaway";
  table: { table_number: string; label: string | null } | null;
  categories: MenuCategory[];
  revision: string;
};

export type OrderLinePayload = {
  menu_item_id: string;
  quantity: number;
  modifier_option_ids: string[];
  spice?: string | null;
  notes?: string | null;
};

export type OrderPayload = {
  mode: "dine_in" | "takeaway";
  table_token?: string | null;
  customer_name?: string | null;
  customer_phone?: string | null;
  notes?: string | null;
  /** Stable per submission attempt; a replay returns the first order. */
  idempotency_key?: string | null;
  items: OrderLinePayload[];
};

export type OrderResult = {
  id: string;
  order_number: string;
  status: string;
  session_id: string;
  table_number: string | null;
  mode: string;
  subtotal_npr: string;
  item_count: number;
  created_at: string;
};

export type BillLine = {
  order_number: string;
  name: string;
  name_ne: string | null;
  quantity: number;
  unit_price_npr: string;
  line_total_npr: string;
  modifiers: { group?: string; name?: string; price_delta_npr?: string }[];
  spice: string | null;
  notes: string | null;
};

export type Bill = {
  id: string;
  session_id: string;
  mode: string;
  table_number: string | null;
  lines: BillLine[];
  subtotal_npr: string;
  discount_npr: string;
  service_charge_npr: string;
  vat_npr: string;
  grand_total_npr: string;
  status: string;
  payment_method: string | null;
  created_at: string;
  paid_at: string | null;
};

export type SessionOrder = {
  id: string;
  order_number: string;
  status: string;
  created_at: string;
  lines: BillLine[];
};

export type SessionTracker = {
  session_id: string;
  mode: "dine_in" | "takeaway";
  table_number: string | null;
  table_label: string | null;
  status: string;
  created_at: string;
  customer_name: string | null;
  restaurant: Restaurant;
  orders: SessionOrder[];
  bill: {
    id: string;
    status: string;
    payment_method: string | null;
    subtotal_npr: string;
    discount_npr: string;
    service_charge_npr: string;
    vat_npr: string;
    grand_total_npr: string;
    paid_at: string | null;
  } | null;
  totals: {
    subtotal_npr: string;
    discount_npr: string;
    service_charge_npr: string;
    vat_npr: string;
    grand_total_npr: string;
  };
};

/** The server answered, but refused the request. */
export class ApiError extends Error {
  readonly status: number;
  /** Machine-readable detail code, e.g. `SUBSCRIPTION_GRACE_PERIOD`. */
  readonly code: string | null;

  constructor(status: number, message: string, code: string | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export function subscriptionBlock(
  error: unknown,
): "GRACE_PERIOD" | "EXPIRED" | null {
  if (!(error instanceof ApiError)) return null;
  if (error.code === "SUBSCRIPTION_GRACE_PERIOD") return "GRACE_PERIOD";
  if (error.code === "SUBSCRIPTION_EXPIRED") return "EXPIRED";
  return null;
}

/** The request never produced a response: offline, DNS failure, timeout. */
export class NetworkError extends Error {
  constructor(message = "No connection") {
    super(message);
    this.name = "NetworkError";
  }
}

function detailMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    const message = (detail as { message?: unknown }).message;
    if (typeof message === "string" && message.trim()) return message;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: unknown } | undefined;
    if (first && typeof first.msg === "string") return first.msg;
  }
  if (status === 404) return "We could not find this restaurant or table.";
  if (status === 409) return "That action is no longer possible.";
  if (status === 429) return "Too many attempts. Please wait a moment.";
  if (status >= 500) return "The kitchen server is having trouble. Try again.";
  return "The request could not be completed. Please try again.";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { Accept: "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new NetworkError();
  }

  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      // Non-JSON error body.
    }
    const detail = (body as { detail?: unknown } | null)?.detail;
    const code =
      detail && typeof detail === "object" && typeof (detail as { code?: unknown }).code === "string"
        ? ((detail as { code: string }).code)
        : null;
    throw new ApiError(response.status, detailMessage(response.status, body), code);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function postJson<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export function mediaUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  if (/^https?:\/\//i.test(url) || url.startsWith("data:")) return url;
  // Bundled demo photos live in the frontend's public directory.
  if (url.startsWith("/assets/")) return url;
  return `${API_BASE_URL}${url}`;
}

export function fetchMenuContext(
  slug: string,
  options: { mode: "dine_in" | "takeaway"; tableToken?: string | null },
): Promise<MenuContext> {
  const params = new URLSearchParams({ mode: options.mode });
  if (options.tableToken) params.set("table", options.tableToken);
  return request<MenuContext>(
    `/api/public/r/${encodeURIComponent(slug)}/context?${params.toString()}`,
  );
}

export function submitOrder(slug: string, payload: OrderPayload): Promise<OrderResult> {
  return postJson<OrderResult>(`/api/public/r/${encodeURIComponent(slug)}/orders`, payload);
}

export function fetchSessionTracker(sessionId: string): Promise<SessionTracker> {
  return request<SessionTracker>(
    `/api/public/sessions/${encodeURIComponent(sessionId)}`,
  );
}

export function createBill(sessionId: string): Promise<Bill> {
  return postJson<Bill>(`/api/public/sessions/${encodeURIComponent(sessionId)}/bill`);
}

export function startEsewa(
  billId: string,
): Promise<{
  payment_url: string;
  fields: Record<string, string>;
  transaction_uuid: string;
  total_amount_npr: string;
}> {
  return postJson(`/api/public/bills/${encodeURIComponent(billId)}/esewa/initiate`);
}

export function startKhalti(billId: string): Promise<{
  pidx: string;
  payment_url: string;
  amount_paisa: number;
}> {
  return postJson(`/api/public/bills/${encodeURIComponent(billId)}/khalti/initiate`);
}

/**
 * The gateway redirect is only a claim. These calls make the server ask the
 * gateway and settle the bill, and they are the only way this app shows paid.
 */
export type EsewaVerifyPayload = {
  data?: string;
  transaction_uuid?: string;
  total_amount?: string;
};

export function verifyEsewaPayment(
  billId: string,
  payload: EsewaVerifyPayload,
): Promise<Bill> {
  return postJson<Bill>(
    `/api/public/bills/${encodeURIComponent(billId)}/esewa/verify`,
    payload,
  );
}

export function lookupKhaltiPayment(billId: string, pidx: string): Promise<Bill> {
  return postJson<Bill>(
    `/api/public/bills/${encodeURIComponent(billId)}/khalti/lookup`,
    { pidx },
  );
}
