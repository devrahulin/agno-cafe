export type AppRole = "student" | "kds" | "manager";
export type PortalType = "student" | "cafe";

export interface AuthSessionResponse {
  access_token: string;
  portal: PortalType;
  user_id: string;
  display_name: string;
  staff_role: string;
  default_view: AppRole;
  allowed_views: AppRole[];
}

export interface MenuItemRead {
  id: number;
  slug: string;
  name: string;
  category: string;
  price_inr: number;
  prep_minutes: number;
  complexity_weight: number;
  aliases: string[];
  allowed_modifiers: string[];
  is_available: boolean;
}

export interface TimeSlotRead {
  slot_id: string;
  start_time: string;
  end_time: string;
  label: string;
  max_capacity_points: number;
  used_capacity_points: number;
  remaining_points: number;
  status: "OPEN" | "THROTTLED" | "CLOSED";
  is_lead_time_ok: boolean;
  is_eligible: boolean;
  block_reason: string | null;
}

export interface SlotCheckResponse {
  eligible: boolean;
  reason: string | null;
  message: string;
  slot_id: string;
  order_complexity: number;
  required_lead_minutes: number;
  nearest_slots: TimeSlotRead[];
}

export interface ParsedOrderItem {
  menu_item_id: number;
  dish_name: string;
  quantity: number;
  modifiers: string[];
  confidence: number;
  matched_span: string;
}

export interface ParseOrderResponse {
  intent: string;
  items: ParsedOrderItem[];
  requested_slot: string | null;
  unparsed_tokens: string[];
  overall_confidence: number;
  needs_confirmation: boolean;
  latency_ms: number;
  engine_mode: string;
}

export interface OrderItemRead {
  id: number;
  menu_item_id: number;
  dish_name: string;
  quantity: number;
  modifiers: string[];
  unit_price_inr: number;
  complexity_subtotal: number;
}

export type OrderStatus =
  | "CONFIRMED"
  | "PREPARING"
  | "READY"
  | "PICKED_UP"
  | "HOLD_EXPIRED";

export interface OrderRead {
  id: number;
  order_code: string;
  student_id: string;
  student_name: string;
  raw_input_text: string;
  slot_id: string;
  slot_label: string;
  slot_end_time: string;
  grace_expires_at: string;
  total_price_inr: number;
  total_complexity: number;
  status: OrderStatus;
  qr_token: string;
  created_at: string;
  picked_up_at: string | null;
  items: OrderItemRead[];
}

export interface KdsDishBatch {
  menu_item_id: number;
  dish_name: string;
  total_quantity: number;
  active_quantity: number;
  modifier_breakdown: Record<string, number>;
}

export interface KdsSlotColumn {
  slot_id: string;
  label: string;
  start_time: string;
  end_time: string;
  max_capacity_points: number;
  used_capacity_points: number;
  status: string;
  batches: KdsDishBatch[];
  orders: OrderRead[];
}

export interface KdsBatchesResponse {
  reference_time: string;
  columns: KdsSlotColumn[];
}

export interface QrVerifyResponse {
  valid: boolean;
  code:
    | "VERIFIED"
    | "INVALID_FORMAT"
    | "INVALID_SIGNATURE"
    | "ORDER_NOT_FOUND"
    | "ALREADY_REDEEMED"
    | "EXPIRED_HOLD";
  message: string;
  order_code: string | null;
  slot_id: string | null;
  order: OrderRead | null;
}

export interface HealthResponse {
  status: string;
  nlp_mode: string;
  demo_reference_time: string;
}

export interface CartItem {
  key: string;
  menu_item_id: number;
  dish_name: string;
  unit_price_inr: number;
  prep_minutes: number;
  complexity_weight: number;
  quantity: number;
  modifiers: string[];
  allowed_modifiers: string[];
}

export interface ApiErrorBody {
  error_code: string;
  message: string;
  details?: {
    slot_id?: string;
    nearest_slots?: TimeSlotRead[];
  } | null;
}
