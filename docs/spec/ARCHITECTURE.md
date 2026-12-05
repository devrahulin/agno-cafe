# Architecture & Technical Specifications — Agno Food

**Project:** Agno Food (Group 12)  
**Target Environment:** 100% self-contained local execution (CPU-compatible live runtime; GPU/Colab optional for offline transformer fine-tuning)

---

## 1. Tech Stack

| Layer | Technology | Rationale |
| :--- | :--- | :--- |
| **Frontend** | React 18 + TypeScript + Vite + Tailwind CSS | Fast hot-reload, strict types for NLP payloads, lightweight dual-surface styling (Student/Manager Light + KDS Dark). |
| **QR Rendering/Scan** | `qrcode.react` (generation) + manual/simulated scan input | Zero external hardware required for demo; supports real QR render + instant verification trigger. |
| **Backend API** | Python 3.11+ + FastAPI + Pydantic v2 | Shared Python ecosystem for web API, NLP inference, forecasting, and discrete-event simulation. |
| **Database** | SQLite + SQLModel / SQLAlchemy 2.0 | Zero-daemon single-file DB; deterministic re-seeding in <2 seconds. |
| **Real-Time KDS** | Server-Sent Events (SSE) via FastAPI `StreamingResponse` | Unidirectional live push to KDS and slot occupancy bars with simpler reconnection than WebSockets. |
| **Live NLP Mode** | Pluggable Dual-Mode Engine (`fast_local` default) | `<150ms` CPU inference using hybrid fuzzy lexicon/CRF/distilled ONNX or TF-IDF+linear heads. |
| **Research NLP Mode** | PyTorch + Hugging Face Transformers (`MuRIL`, `XLM-RoBERTa`, `IndicBERT`, `DeBERTa`) | Offline training, fine-tuning, and benchmarking using identical JSON schemas. |
| **Forecast & Sim** | `scikit-learn` / `LightGBM` + pure-Python Discrete-Event Queue Simulator | Fast local training on 60-day seeded history; exact FIFO vs. 5-min load-balanced comparisons. |

---

## 2. Repository Folder Structure

```text
Agno Food/
├── docs/
│   └── spec/                   # 6 locked specification documents
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI entrypoint, CORS, lifespan seeder check
│   │   ├── config.py           # Env settings (NLP_MODE, QR_SECRET, DB_URL, SEED)
│   │   ├── db/
│   │   │   ├── database.py     # SQLite engine & session dependency
│   │   │   ├── models.py       # SQLModel tables (MenuItem, Order, Slot, Review, Notice, WasteLog)
│   │   │   └── seeder.py       # Deterministic 60-day synthetic campus dataset seeder
│   │   ├── schemas/            # Strict Pydantic v2 API & NLP contracts
│   │   ├── nlp/
│   │   │   ├── interfaces.py   # Abstract base classes / protocols for the 3 NLP pipelines
│   │   │   ├── order_parser.py # Code-mixed intent + slot filling (fast_local + transformer adapter)
│   │   │   ├── absa.py         # 5-aspect ABSA engine + dish quality alert aggregator
│   │   │   └── notice_extractor.py # Temporal + event + footfall impact extractor
│   │   ├── services/
│   │   │   ├── slot_balancer.py # 5-min complexity load balancer & nearest-slot recommender
│   │   │   ├── qr_tokens.py    # HMAC-SHA256 token sign & verify (with 10-min grace logic)
│   │   │   ├── kds_stream.py   # In-memory SSE pub/sub broadcaster for KDS & slot updates
│   │   │   ├── forecaster.py   # Demand & waste forecaster (Baseline vs. NLP-augmented ablation)
│   │   │   └── queue_sim.py    # Discrete-event simulator (FIFO vs. Agno 5-min slots)
│   │   └── routers/            # auth.py, orders.py, kds.py, nlp.py, analytics.py, menu.py
│   ├── tests/                  # pytest unit, auth, slot-edge-case, and QR verification tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                # Typed fetch client + SSE hook
│   │   ├── types/              # TypeScript mirrors of backend Pydantic schemas
│   │   ├── components/         # Shared TopNav, QRBadge, StatusPill, EditableChip
│   │   ├── views/
│   │   │   ├── LoginView.tsx   # Dual-portal Student & Cafe login + student quick signup
│   │   │   ├── StudentView.tsx # Voice/text bar, editable chips, menu quick-add, Active Cart, slot picker, QR pass
│   │   │   ├── KdsView.tsx     # High-contrast dark batched 5-min KDS + QR verify drawer
│   │   │   └── ManagerView.tsx # ABSA alerts, Notice parser, Forecast ablation, Queue simulator
│   │   └── App.tsx
│   └── package.json
└── ml/
    ├── datasets/               # Versioned small curated JSONL benchmarks + dataset generator scripts
    ├── training/               # Fine-tuning scripts for MuRIL/XLM-R, IndicBERT/DeBERTa, Notice NER
    ├── evaluation/             # Section 4 benchmark runner (outputs JSON + markdown tables)
    └── checkpoints/            # Git-ignored local trained weights / ONNX exports
```

---

## 3. Core Data Models (SQLite / SQLModel)

1. **`MenuItem`**: `id`, `slug`, `name`, `category`, `price_inr`, `prep_minutes` (int), `complexity_weight` (int, 1–5), `aliases_json` (Hinglish variants, e.g. `["chai", "cutting chai", "adrak chai"]`), `allowed_modifiers_json`, `is_available`.
2. **`TimeSlot`**: `slot_id` (e.g. `"2026-11-29T13:15"`), `start_time`, `end_time`, `max_capacity_points` (default `25`), `used_capacity_points` (derived/cached), `status` (`OPEN` | `THROTTLED` | `CLOSED`).
3. **`Order`**: `id`, `order_code`, `student_id`, `student_name`, `raw_input_text`, `slot_id`, `total_price_inr`, `total_complexity`, `status` (`CONFIRMED` | `PREPARING` | `READY` | `PICKED_UP` | `HOLD_EXPIRED`), `qr_payload`, `qr_signature`, `created_at`, `picked_up_at`.
4. **`OrderItem`**: `id`, `order_id`, `menu_item_id`, `quantity`, `modifiers_json` (`["crispy", "less oil"]`), `unit_price_inr`, `complexity_subtotal`.
5. **`Review`**: `id`, `order_id` (nullable for quick demo entry), `menu_item_id`, `raw_text`, `aspects_json` (array of `{aspect, polarity, confidence}`), `created_at`.
6. **`CampusNotice`**: `id`, `title`, `raw_text`, `event_type` (`EXAM` | `HALF_DAY` | `FEST` | `HOLIDAY` | `NORMAL`), `start_date`, `end_date`, `affected_departments`, `footfall_multiplier` (float), `confidence`, `created_at`.
7. **`DailySummaryLog`** (60-day seeded history + daily rollups): `date`, `menu_item_id`, `units_ordered`, `units_prepared`, `units_wasted`, `weather_condition` (`SUNNY` | `RAINY` | `HUMID` | `MILD`), `avg_absa_quality`, `notice_multiplier`.
8. **`UserAccount`**: `id`, `username` (unique Roll/Staff ID), `display_name`, `portal` (`student` | `cafe`), `staff_role` (`student` | `kds` | `manager`), `password_hash` (salted PBKDF2-HMAC-SHA256), `created_at`. Authenticated via `POST /api/auth/login`, `POST /api/auth/register`, and HMAC-SHA256 bearer session tokens (`GET /api/auth/me`).

---

## 4. NLP Layer Contracts (Dual-Mode Interface)

Every NLP engine exposes an identical Python interface and HTTP contract regardless of whether `NLP_MODE=fast_local` (default prototype runtime) or `NLP_MODE=transformer` (fine-tuned local checkpoint).

### 4.1 Order Parser (`POST /api/nlp/parse-order`)
**Request:**
```json
{
  "text": "2 masala dosa crispy, 1 chai kam sugar, 1:15 slot",
  "reference_time": "2026-11-29T12:55:00"
}
```
**Response:**
```json
{
  "intent": "place_order",
  "items": [
    {
      "menu_item_id": 1,
      "dish_name": "Masala Dosa",
      "quantity": 2,
      "modifiers": ["crispy"],
      "confidence": 0.94,
      "matched_span": "2 masala dosa crispy"
    },
    {
      "menu_item_id": 8,
      "dish_name": "Masala Chai",
      "quantity": 1,
      "modifiers": ["less_sugar"],
      "confidence": 0.91,
      "matched_span": "1 chai kam sugar"
    }
  ],
  "requested_slot": "13:15",
  "unparsed_tokens": [],
  "overall_confidence": 0.92,
  "needs_confirmation": true,
  "latency_ms": 18.4,
  "engine_mode": "fast_local"
}
```
- **Fallback & Cart Merge Rule:** If `overall_confidence < 0.70` or an item cannot be matched to the catalog, return matched candidates + `unparsed_tokens` so the Student UI flags the specific chip for manual confirmation instead of auto-adding or silently dropping items. When adding parsed items (`>= 0.85` auto-add on voice or explicit `Add to Cart`) into the frontend **Active Cart**, items merge deterministically by key `(menu_item_id, sorted(modifiers))`, and a spoken `requested_slot` updates the cart's target slot selection if provided.

### 4.2 Aspect-Based Sentiment Analysis (`POST /api/nlp/analyze-review`)
**Response:**
```json
{
  "menu_item_id": 1,
  "dish_name": "Masala Dosa",
  "aspects": [
    {"aspect": "temperature", "polarity": "negative", "confidence": 0.89},
    {"aspect": "food_quality", "polarity": "negative", "confidence": 0.85},
    {"aspect": "wait_time", "polarity": "positive", "confidence": 0.90}
  ],
  "alert_triggered": true,
  "alert_reason": "3+ negative temperature/quality reviews in last 24h",
  "latency_ms": 14.2
}
```
Allowed aspects: `food_quality`, `temperature`, `portion_size`, `price`, `wait_time`.

### 4.3 Campus Notice Extractor (`POST /api/nlp/extract-notice`)
**Response:**
```json
{
  "event_type": "EXAM",
  "start_date": "2026-11-30",
  "end_date": "2026-12-04",
  "affected_departments": ["ALL_UG"],
  "time_window": "afternoon_suspended",
  "footfall_multiplier": 0.60,
  "confidence": 0.88,
  "latency_ms": 11.7
}
```

---

## 5. Operational Engines

### 5.1 Custom Pickup Window & 5-Minute Slot Load Balancer (`services/slot_balancer.py`)
- **Custom Student Range + Kitchen Bucket Granularity:** Students pick an arbitrary `From` → `To` pickup window (5 to 120 minutes) within canteen hours (`08:30` to `18:30`). The load balancer maps that window onto fixed 5-minute kitchen capacity buckets for batched prep and load smoothing.
- **Whole-order rule:** All items in an order share an eligible internal `slot_id` within the chosen `From`–`To` range (storing exact `custom_start_time` and `custom_end_time` on `Order` for display and QR expiry).
- **Prep lead-time gate:** `earliest_slot_start >= now + max(item.prep_minutes) + 2 min buffer`.
- **Complexity check:** Order complexity = `sum(item.complexity_weight * qty)`. A bucket is valid iff `slot.used_capacity_points + order_complexity <= slot.max_capacity_points` (default `25`).
- **Rejection & suggestion:** If no 5-minute bucket inside the chosen window passes lead-time and capacity checks, return `eligible: false`, a human-readable `reason` (`INVALID_TIME_RANGE` | `OUTSIDE_CANTEEN_HOURS` | `SLOT_FULL` | `INSUFFICIENT_PREP_TIME`), and the **top 3 nearest eligible slots** ordered by proximity.
- **Concurrency safety:** Slot capacity check + `Order` creation execute inside a single SQLite transaction (`BEGIN IMMEDIATE`) to avoid double-booking under concurrent requests.

### 5.2 Express QR Verification (`services/qr_tokens.py`)
- **Payload:** `{ "order_id": int, "order_code": str, "slot_id": str, "exp_ts": int }`, where `exp_ts = effective_end_ts + 600` (`custom_end_time` or `slot_end_time`, plus 10-minute grace window).
- **Signature:** Base64url-encoded JSON + `.` + `HMAC-SHA256(payload, QR_SECRET)`.
- **Verification logic:**
  1. Constant-time signature check (`hmac.compare_digest`). Invalid → `INVALID_SIGNATURE`.
  2. Already `PICKED_UP` → `ALREADY_REDEEMED`.
  3. Current time > `exp_ts` → transition order to `HOLD_EXPIRED` and return `EXPIRED_HOLD`.
  4. Valid → transition order to `PICKED_UP`, stamp `picked_up_at`, emit SSE update to KDS.

### 5.3 Live KDS Streaming (`services/kds_stream.py`)
- `GET /api/kds/stream` pushes JSON events (`order_created`, `order_status_updated`, `slot_capacity_updated`).
- KDS computes grouped dish batches per 5-minute slot on read/update so kitchen staff see both individual order cards and aggregated dish totals (e.g., `Masala Dosa ×7: 3× crispy, 2× plain, 2× less oil`).

### 5.4 Demand & Waste Forecaster (`services/forecaster.py`)
- Trains two comparable regression models on the 60-day history (`DailySummaryLog` + `Review` + `CampusNotice`):
  1. **Baseline Model (No NLP):** day-of-week, historical rolling sales, weather condition.
  2. **Agno NLP-Augmented Model:** Baseline features + rolling dish ABSA sentiment scores + extracted `footfall_multiplier`.
- Outputs per-dish recommended prep units for the target date, expected waste reduction, and holdout **MAE / RMSE** comparison.

### 5.5 Queue Simulator (`services/queue_sim.py`)
- Discrete-event simulation driven by seeded student arrival waves (mirroring campus break spikes, e.g., 12:15 and 13:10 peaks).
- Compares:
  - **FIFO Counter Baseline:** Unthrottled arrivals into shared kitchen prep + billing counter queue.
  - **Agno 5-Minute Load-Balanced:** Complexity-capped slot smoothing + pre-batched prep + 5-second QR pickup.
- Returns `avg_wait_min_fifo`, `avg_wait_min_agno`, `wait_reduction_pct`, `peak_queue_fifo`, `peak_queue_agno`, and time-series bucket data for charting.
