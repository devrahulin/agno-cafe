# Product Requirements Document (PRD) — Agno Food

**Project:** Agno Food — NLP-Driven Smart Canteen Queue, Code-Mixed Pre-Order & Waste Optimization Platform  
**Team:** Group 12  
**Status:** Pre-Build Specification (Prototype v1)

---

## 1. Product Vision & Problem Statement

Campus canteens suffer acute congestion during short academic breaks (10–20 minutes) alongside high daily perishable food waste. Existing digital menu apps fail for four reasons:

1. **Rigid Ordering UX:** Tap-heavy menus feel slower than shouting an order at the counter, while standard English NLP breaks on code-mixed student inputs (e.g., `"2 masala dosa crispy, 1 chai kam sugar, 1:15 slot"`).
2. **Unstructured Feedback Blind Spots:** Star ratings hide *why* a dish goes unsold (taste vs. temperature vs. portion vs. wait time).
3. **Blind Demand Forecasting:** Canteen prep ignores unstructured college circulars (mid-sem exams, afternoon suspension, cultural fests) that drive 30–60% daily footfall swings.
4. **Uncoordinated Kitchen Surges:** Unthrottled digital pre-orders simply move the queue from the billing counter to the pickup counter.

**Agno Food** solves this with a closed operational loop: three NLP pipelines (Code-Mixed Order Parser, Aspect-Based Sentiment Analysis, and Campus Notice Extractor) directly feed a **5-Minute Complexity-Weighted Slot Load Balancer**, a **Batched Kitchen Display System (KDS)**, **Express QR Pickup**, and a **Demand & Waste Forecasting Dashboard**.

---

## 2. Target Personas & Portal Access

The app opens on a **Dual-Portal Login Screen** (`Student Login` vs. `Cafe Login` with seeded campus accounts and Student registration) so Student ordering stays isolated from Cafe kitchen/management tools:

| Role | Primary Need | Prototype Surface |
| :--- | :--- | :--- |
| **Student** | Order in <15 seconds using natural Hinglish/English text or voice, pick a reliable break slot, and skip the line at pickup. | Student Pre-Order & QR Pass View (`Student Login` portal) |
| **Kitchen Staff** | View grouped item batches per 5-minute window (with modifier counts) and verify pickup tokens in <5 seconds. | Kitchen Display System (KDS) (`Cafe Login` portal) |
| **Canteen Manager** | Spot dish quality drops early via ABSA, ingest college circulars automatically, optimize prep batches to cut waste, and compare queue savings. | Manager Analytics, Notice & Forecast Dashboard (`Cafe Login` portal) |

---

## 3. Core User Flows (MVP Prototype)

### Flow A: Student Login → Code-Mixed Voice/Text Add-to-Cart → Slot Check → Express QR Pass (Student)
1. Student signs in on the **Student Login** portal (via Campus Roll ID + password or quick new-student registration) and either speaks/types in Romanized Hinglish/English (e.g., `"1 chai 2 samosa"`, `"2 masala dosa crispy, 1:15 slot"`) via text or the browser mic (`Web Speech API`, `en-IN`), or taps `+ Add` on the browsable 26-item canteen menu.
2. System parses the natural-language input via `/api/nlp/parse-order` in `<150ms` and renders **editable confirmation chips** (Dish, Qty, Modifiers, Target Slot, Confidence badge).
   - High-confidence parsed items (`>=0.85`) can **auto-add directly to the Active Cart** (when voice auto-add is enabled) or be added with one tap (`Add to Cart`), while low-confidence or unparsed items pause in the confirmation tray for quick review.
   - Subsequent voice/text commands (e.g., `"aur 1 masala dosa crispy"`) **append and merge** matching `(dish + modifiers)` entries into the same Active Cart rather than overwriting earlier items.
3. Student picks a custom **From – To Pickup Time Window** (or lets a spoken time hint like `"1:15 slot"` prefill it), which is evaluated dynamically by the **5-Minute Load Balancer** against the Active Cart's total complexity weight and `max(prep_minutes)`:
   - If the chosen time window is full or violates prep lead time, the UI explains why and highlights the **nearest available pickup times**.
4. Student confirms simulated checkout → backend reserves an eligible internal 5-minute kitchen bucket within the custom range and generates a cryptographically signed **HMAC-SHA256 QR token** valid through `pickup_to + 10-minute` grace window.

### Flow B: Batched Preparation → Express QR Verification (Kitchen Staff)
1. Live KDS receives new orders immediately via **SSE** (Server-Sent Events).
2. Orders are organized into **5-minute slot columns** and **batched by identical dish** (e.g., `Masala Dosa ×7 [3 crispy, 2 less oil]`).
3. Kitchen staff mark batches/orders `Preparing` → `Ready`.
4. At pickup, staff verify the student's QR token (scan or paste/click test verify in prototype); valid tokens mark the order `Picked Up`. Tokens past `slot_end + 10 min` transition to `Hold/Expired`.

### Flow C: Post-Meal Review → ABSA Quality Alert (Student → Manager)
1. After pickup (or via the demo review box), student submits a short informal Hinglish/English review (e.g., `"dosa thanda tha aur sambhar watery, par delivery fast"`).
2. ABSA pipeline classifies polarity (`positive` / `neutral` / `negative`) across five operational aspects: `Food Quality`, `Temperature`, `Portion Size`, `Price`, `Wait Time`.
3. Repeated negative sentiment on non-queue aspects (e.g., Temperature/Quality on Masala Dosa) raises a **Kitchen Quality Alert** on the Manager Dashboard recommending recipe check or batch reduction.

### Flow D: Campus Circular Extraction → Forecast & Queue Simulation (Manager)
1. Manager pastes or uploads text from an unstructured college notice (e.g., `"Mid-semester exams 14–18 Nov; afternoon lectures suspended"`).
2. Notice Extractor extracts `date_range`, `affected_scope`, `event_type`, and estimated `footfall_multiplier` (e.g., `0.55x`).
3. Forecasting Dashboard updates prep quantities using historical 60-day seeded orders + weather + ABSA scores + extracted notice multiplier, showing **MAE/RMSE comparison (With vs. Without NLP signals)**.
4. Queue Simulation tab runs an interactive **FIFO Baseline vs. Agno 5-Minute Load-Balanced Simulation**, reporting **Average Wait-Time Reduction (%)** and **Peak Queue Length**.

---

## 4. Prototype MVP Scope vs. Explicit Non-Goals

### In Scope (Prototype v1)
- Curated **26-item Canteen**, **26-item Cafe 1**, and **15-item Cafe 2** outlet menus featuring browsable quick-add cards, Hinglish aliases, complexity weights, prep times, and allowed modifiers.
- Romanized Hinglish + English code-mixed order parsing (text-first + browser Web Speech API `en-IN` mic).
- Incremental **Active Cart** + editable confirmation chips (with optional auto-add for high-confidence voice/text captures and item/modifier merging) before simulated checkout.
- 5-Minute Complexity-Weighted Slot Load Balancer (whole-order assignment + nearest-slot suggestions + 10-min QR grace window).
- Live SSE-backed Batched KDS + HMAC-SHA256 signed QR verification.
- 5-Aspect ABSA pipeline + Dish Quality Alerts.
- Campus Notice Temporal/Event Extractor + footfall impact multiplier.
- Deterministic 60-day synthetic dataset seeder + Forecasting Ablation (`With NLP` vs. `Without NLP`) + Interactive Queue Simulator (`FIFO` vs. `Agno`).
- Offline Python benchmark suite evaluating Section 4 research metrics (F1, Exact-Match, Latency, Macro-F1, MAE/RMSE, Wait-Time %).
- 100% self-contained local execution (zero paid external API keys).

### Explicit Non-Goals (Out of Scope for Prototype v1)
- Real payment gateways (Razorpay, Stripe, UPI deep links).
- Production authentication/SSO/OTP or multi-tenant SaaS onboarding.
- Multi-script Devanagari/regional-script OCR or server-side Whisper audio streaming.
- Splitting a single order across multiple pickup slots.
- Live external weather APIs or ERP/inventory accounting integrations.

---

## 5. Acceptance Criteria (Definition of Prototype Done)

1. **Voice/Text-to-Cart Parsing Loop:** Speaking or entering `"1 chai 2 samosa"` followed by `"2 masala dosa crispy 1:15 slot"` parses each utterance in `<150ms`, merges all items into the Active Cart cleanly, checks slot capacity, and issues a verifiable HMAC QR token.
2. **Capacity Throttling:** Filling a 5-minute slot past its complexity limit blocks additional orders for that slot and surfaces the nearest valid slots.
3. **Live KDS Batching:** Confirming an order updates the KDS without page refresh and increments the grouped dish batch count in the matching 5-minute column.
4. **QR Lifecycle:** Verifying a valid token marks the order `Picked Up`; tampering with the signature fails verification; checking a token after `slot_end + 10 min` flags `Hold/Expired`.
5. **Closed-Loop Analytics:** Submitting a negative ABSA review updates dish-level aspect scores/alerts; parsing a notice updates the forecast multiplier and visibly changes recommended prep quantities.
6. **Research Reproducibility:** Running the offline evaluation script produces reproducible numbers (seeded) for Order Parser F1/Exact-Match/Latency, ABSA Aspect & Sentiment Macro-F1, Notice Extraction Precision/Recall/F1, Forecast MAE/RMSE ablation, and Queue Simulation wait-time reduction.
