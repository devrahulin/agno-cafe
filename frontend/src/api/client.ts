import type {
  ApiErrorBody,
  AuthSessionResponse,
  HealthResponse,
  KdsBatchesResponse,
  MenuItemRead,
  OrderRead,
  ParseOrderResponse,
  PortalType,
  QrVerifyResponse,
  SlotCheckResponse,
  TimeSlotRead,
} from "../types/api";

export class ApiClientError extends Error {
  status: number;
  body: ApiErrorBody;

  constructor(status: number, body: ApiErrorBody) {
    super(body.message || `API Error (${status})`);
    this.status = status;
    this.body = body;
  }
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!res.ok) {
    let body: ApiErrorBody = {
      error_code: `HTTP_${res.status}`,
      message: res.statusText || "Request failed",
    };
    try {
      body = (await res.json()) as ApiErrorBody;
    } catch {
      // keep fallback error body
    }
    throw new ApiClientError(res.status, body);
  }
  return (await res.json()) as T;
}

export const api = {
  getHealth: () => requestJson<HealthResponse>("/api/health"),

  login: (payload: { portal: PortalType; username: string; password: string }) =>
    requestJson<AuthSessionResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  registerStudent: (payload: {
    username: string;
    display_name: string;
    password: string;
  }) =>
    requestJson<AuthSessionResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getMe: (token: string) =>
    requestJson<AuthSessionResponse>("/api/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    }),

  getMenu: () => requestJson<MenuItemRead[]>("/api/menu"),

  getSlots: (params: {
    orderComplexity: number;
    maxPrepMinutes: number;
    referenceTime?: string;
  }) => {
    const q = new URLSearchParams({
      order_complexity: String(params.orderComplexity),
      max_prep_minutes: String(params.maxPrepMinutes),
    });
    if (params.referenceTime) q.set("reference_time", params.referenceTime);
    return requestJson<TimeSlotRead[]>(`/api/slots?${q.toString()}`);
  },

  checkSlot: (payload: {
    slot_id: string;
    items: Array<{ menu_item_id: number; quantity: number }>;
    reference_time?: string;
  }) =>
    requestJson<SlotCheckResponse>("/api/slots/check", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  parseOrder: (payload: { text: string; reference_time?: string }) =>
    requestJson<ParseOrderResponse>("/api/nlp/parse-order", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  createOrder: (payload: {
    student_id: string;
    student_name: string;
    raw_input_text: string;
    slot_id: string;
    reference_time?: string;
    items: Array<{ menu_item_id: number; quantity: number; modifiers: string[] }>;
  }) =>
    requestJson<OrderRead>("/api/orders", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listOrders: (studentId?: string) => {
    const q = studentId ? `?student_id=${encodeURIComponent(studentId)}` : "";
    return requestJson<OrderRead[]>(`/api/orders${q}`);
  },

  updateOrderStatus: (orderId: number, status: "CONFIRMED" | "PREPARING" | "READY") =>
    requestJson<OrderRead>(`/api/orders/${orderId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  getKdsBatches: (referenceTime?: string) => {
    const q = referenceTime
      ? `?reference_time=${encodeURIComponent(referenceTime)}`
      : "";
    return requestJson<KdsBatchesResponse>(`/api/kds/batches${q}`);
  },

  verifyQr: (payload: { token: string; reference_time?: string }) =>
    requestJson<QrVerifyResponse>("/api/kds/verify-qr", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
