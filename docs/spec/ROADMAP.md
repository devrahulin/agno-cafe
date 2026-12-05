# Implementation Roadmap — Agno Food

**Project:** Agno Food (Group 12)  
**Strategy:** Vertical-slice delivery — keep a runnable end-to-end demo alive after every phase while progressively upgrading intelligence and research rigor.

---

## Phase 1: Skeleton, Schema, & End-to-End Ordering Loop
**Goal:** Working app shell where a deterministic order goes from Student UI → 5-Min Slot Check → KDS → Signed QR Verification.

- **Deliverables:**
  - Repository setup (`backend/`, `frontend/`, `ml/`, `.gitignore`, `README.md`).
  - SQLModel schema (`MenuItem`, `TimeSlot`, `Order`, `OrderItem`, `Review`, `CampusNotice`, `DailySummaryLog`) + 18-item Indian campus canteen catalog with Hinglish aliases, complexity weights, and prep times.
  - `services/slot_balancer.py` (whole-order lead-time gate, complexity cap, atomic booking, nearest-3 slot recommendations).
  - `services/qr_tokens.py` (HMAC-SHA256 signing, verification, 10-min grace expiration).
  - `services/kds_stream.py` (SSE real-time broadcast).
  - React + Vite + Tailwind dual-surface shell with top **Role Switcher** (`Student` | `Kitchen KDS` | `Manager`), browsable 18-item menu + Active Cart, slot grid, QR pass, and dark KDS view with batch grouping.
- **Checkpoint:** `pytest` passes slot throttling, concurrency, and QR tamper/expiration tests; placing an order in Student view updates KDS live via SSE and verifies cleanly via QR.

---

## Phase 2: Code-Mixed NLP Order Parser & Voice-to-Chip UX
**Goal:** Replace starter parsing with the fast, schema-locked Hinglish + English Order Parser (`<150ms` live) and editable chip workflow.

- **Deliverables:**
  - `backend/app/nlp/interfaces.py` defining shared protocols across `fast_local` and `transformer` modes.
  - Curated Hinglish + English canteen order lexicon & `fast_local` Joint Intent/Slot-Filling engine (`order_parser.py`) supporting quantities, multi-item lists, clause-scoped modifiers (`crispy`, `kam sugar`, `extra spicy`, `less oil`, `parcel`, `half`, `bina pyaaz`), fuzzy typo recovery, and time expressions (`1:15 slot`, `1 30 pm`, `2 baje`, `abhi`, `15 min baad`).
  - Frontend **Voice/Text-to-Cart & Editable Confirmation Chips** with inline quantity steppers, modifier toggles, `unparsed_tokens` dish picker, **Web Speech API (`en-IN`)** mic capture, high-confidence auto-add-to-cart toggle, and deterministic `(dish + modifiers)` cart merging.
  - KDS aggregated batch modifier breakdown (`Masala Dosa ×7 [3 crispy, 2 less oil]`).
- **Checkpoint:** Golden test suite of 50+ realistic Hinglish/English edge-case orders passes entity extraction & slot parsing; live inference consistently `<150ms` on CPU.

---

## Phase 3: ABSA, Campus Notice Extractor, 60-Day Seeder & Manager Dashboard
**Goal:** Complete the operational feedback loop from reviews and circulars into demand/waste forecasting and queue simulation.

- **Deliverables:**
  - Deterministic `backend/app/db/seeder.py` (`SEED=42`) generating 60 days of orders, weather tags, Hinglish student reviews, exam/fest/half-day notices, and waste logs.
  - `nlp/absa.py` (5-aspect classifier: `food_quality`, `temperature`, `portion_size`, `price`, `wait_time` + dish-level quality alert rules).
  - `nlp/notice_extractor.py` (date range, event type, affected departments, footfall multiplier).
  - `services/forecaster.py` comparing **Baseline (No NLP)** vs. **Agno (With ABSA + Notice signals)** with per-dish prep recommendations and MAE/RMSE metrics.
  - `services/queue_sim.py` (Discrete-Event Simulator comparing FIFO Counter vs. Agno 5-Minute Load-Balanced slots).
  - Full Manager Dashboard (`/manager`) with interactive Review Tester, Circular Analyzer, Forecast Ablation charts, and Queue Simulator sliders.
- **Checkpoint:** End-to-end closed loop verified: negative dish review raises Manager alert; exam notice reduces predicted prep units; simulator outputs reproducible Wait-Time Reduction % and Peak Queue deltas.

---

## Phase 4: Offline Research Dataset & Transformer Benchmarking (`ml/`)
**Goal:** Produce Group 12's reproducible Section 4 academic evaluation tables without bloating the live runtime.

- **Deliverables:**
  - Leak-free split generator + annotated datasets in `ml/datasets/` for code-mixed orders, ABSA reviews, and campus notices.
  - Training & evaluation scripts in `ml/training/` and `ml/evaluation/` comparing baselines against fine-tuned `MuRIL` / `XLM-RoBERTa` (Order Parser), `IndicBERT` / `DeBERTa` (ABSA), and temporal NER (Notices).
  - Optional adapter loader (`NLP_MODE=transformer`) plugging local checkpoints into `backend/app/nlp/interfaces.py`.
  - Automated `ml/evaluation/run_benchmarks.py` producing JSON + Markdown tables for all 5 Section 4 rows (F1, Exact-Match, Latency, Macro-F1, Date/Event F1, MAE/RMSE ablation, Wait-Time Reduction %).
- **Checkpoint:** All Section 4 benchmark tables generated from deterministic scripts and checked against test splits with zero leakage.

---

## Phase 5: Integration Polish, Stress Verification & Demo Readiness
**Goal:** Harden UI states, run full test & build gates, and package a crisp 5-minute project walkthrough.

- **Deliverables:**
  - Edge-case polish (mobile responsiveness on `/student`, empty/error states, SSE auto-reconnect indicator, demo clock presets for peak break simulation).
  - End-to-end smoke script verifying backend `pytest`, frontend `tsc` + Vite build, and seeded startup.
  - `README.md` setup instructions + reproducible 5-minute live demo script.
- **Checkpoint:** Clean fresh clone startup runs locally with zero external API keys; all tests and builds pass.
