export type AppRole = "student" | "kds" | "manager";
export type PortalType = "student" | "cafe";
export type OutletId = "canteen" | "cafe_1" | "cafe_2";

export interface AuthSessionResponse {
  access_token: string;
  portal: PortalType;
  user_id: string;
  display_name: string;
  staff_role: string;
  outlet: OutletId;
  default_view: AppRole;
  allowed_views: AppRole[];
}

export interface MenuItemRead {
  id: number;
  slug: string;
  name: string;
  outlet: OutletId;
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
  outlet: OutletId;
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
  window_label: string | null;
  available_points: number | null;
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
  outlet: OutletId;
  outlet_label?: string;
  pickup_location?: string;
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

export interface AbsaAspectItem {
  aspect: string;
  polarity: "positive" | "neutral" | "negative";
  confidence: number;
  matched_terms: string[];
}

export interface ReviewRead {
  id: number;
  menu_item_id: number;
  dish_name: string;
  raw_text: string;
  aspects: AbsaAspectItem[];
  created_at: string;
}

export interface AbsaSummaryResponse {
  outlet: OutletId;
  alerts: Array<{
    menu_item_id: number;
    dish_name: string;
    negative_count: number;
    message: string;
  }>;
  dish_scores: Array<{
    menu_item_id: number;
    dish_name: string;
    aspects: Record<string, { positive: number; negative: number; neutral: number }>;
  }>;
  recent_reviews: ReviewRead[];
}

export interface CampusNoticeRead {
  id?: number;
  title: string;
  raw_text: string;
  event_type: string;
  start_date: string;
  end_date: string;
  affected_departments: string[];
  footfall_multiplier: number;
  confidence: number;
}

export interface ForecastResponse {
  outlet: OutletId;
  active_notice_title: string;
  active_notice_multiplier: number;
  total_predicted_units: number;
  baseline_mae: number;
  nlp_mae: number;
  baseline_rmse: number;
  nlp_rmse: number;
  waste_reduction_pct: number;
  dishes: Array<{
    menu_item_id: number;
    dish_name: string;
    category: string;
    baseline_units: number;
    recommended_units: number;
    delta_units: number;
    avg_absa_quality: number;
  }>;
}

export interface QueueSimResponse {
  surge_students: number;
  slot_capacity_points: number;
  avg_wait_fifo_min: number;
  avg_wait_agno_min: number;
  wait_reduction_pct: number;
  peak_queue_fifo: number;
  peak_queue_agno: number;
  timeline: Array<{
    slot: string;
    fifo_queue: number;
    agno_queue: number;
    fifo_wait_min: number;
    agno_wait_min: number;
  }>;
}
