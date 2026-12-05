# Design System & UX Specification — Agno Food

**Project:** Agno Food (Group 12)  
**Design Philosophy:** Dual-Surface Operational Clarity — warm, tactile speed for students and analysts; uncompromising high-contrast legibility for kitchen staff under rush pressure.

---

## 1. Login Gate & Authenticated Header Shell

- **Entry Screen (`LoginView`):**
  - Clean dual-portal card on Warm Campus Paper (`#FAF8F5`) with a **2-Tab Portal Toggle** (`Student Login` in Saffron vs. `Cafe Login` in Dark Kitchen Slate).
  - **Student Login:** Roll ID + password sign-in (`25901`–`25975`) and `New Student` self-registration toggle.
  - **Cafe Login:** Staff/Manager ID + password sign-in (`cafe 1`, `cafe 2`, `canteen`).
- **Top Navigation Bar (`56px` height, authenticated):**
  - Left: **Agno Food** brand mark + live simulated canteen clock (`12:55 PM • Peak Break` with `+5m` and reset controls).
  - Center: For **Cafe** sessions, a **2-Pill Workspace Switcher** (`Kitchen KDS` | `Manager`); for **Student** sessions, a signed-in Roll ID badge (`Student 25901 (25901)`).
  - Right: `NLP Mode` indicator pill + **`Logout`** button returning cleanly to the Login screen.
- **Typography:**
  - **UI & Headings:** `Plus Jakarta Sans` (fallback `Inter`, `system-ui`) — crisp, approachable, high legibility at small pill sizes.
  - **Times, Quantities, Slot Counters, QR Codes, Metrics:** `JetBrains Mono` (`tabular-nums`) so numbers never jitter as live slot counts update.

---

## 2. Dual-Surface Color Tokens

### Surface A: Student & Manager Light Theme (Warm Campus Paper)
Designed to feel energetic, inviting, and clear during daytime campus usage and analytical review.

| Token | Value | Usage |
| :--- | :--- | :--- |
| `--bg-canvas` | `#FAF8F5` | Warm off-white page background |
| `--bg-surface` | `#FFFFFF` | Cards, order box, dashboard panels |
| `--bg-subtle` | `#F3EFEA` | Input tracks, inactive slot pills, table headers |
| `--border-default` | `#E6E0D8` | Crisp 1px structural borders |
| `--text-primary` | `#18181B` | Primary headings & dish names |
| `--text-secondary` | `#52525B` | Modifiers, timestamps, helper copy |
| `--accent-primary` | `#EA580C` | Primary CTA, Saffron brand accent (hover `#C2410C`) |
| `--accent-soft` | `#FFF7ED` | Selected slot / active chip background |
| `--status-success` | `#10B981` | Open slot, positive ABSA aspect, valid QR |
| `--status-warning` | `#F59E0B` | Slot >=80% full, low-confidence parse chip |
| `--status-danger` | `#EF4444` | Slot full/throttled, negative ABSA alert, expired QR |

### Surface B: Kitchen Display System (KDS) High-Contrast Dark Theme
Designed for fast visual scanning across a steamy/bright kitchen monitor with zero glare fatigue.

| Token | Value | Usage |
| :--- | :--- | :--- |
| `--kds-bg` | `#0B0F17` | Deep slate-obsidian canvas |
| `--kds-surface` | `#131A26` | Slot column & batch summary cards |
| `--kds-elevated` | `#1C2536` | Active order cards inside a slot |
| `--kds-border` | `#273248` | High-clarity card separators |
| `--kds-text` | `#F8FAFC` | Crisp white dish names & quantities |
| `--kds-muted` | `#94A3B8` | Order codes & student initials |
| `--kds-batch-accent` | `#38BDF8` | Grouped dish totals (`Masala Dosa ×7`) |
| `--kds-ready` | `#22C55E` | `READY` status / verified QR confirmation |
| `--kds-urgent` | `#FB923C` | Current active 5-min window highlight |
| `--kds-expired` | `#F43F5E` | `HOLD_EXPIRED` (>10 min overdue) badge |

---

## 3. Surface-Specific Layouts & Interaction States

### 3.1 Student Pre-Order, Voice-to-Cart & Express QR View (`/student`)
Mobile-first centered container (`max-width: 720px` on desktop, full-bleed cards on mobile):

1. **Code-Mixed Voice & Text Composer (Hero Card):**
   - Large auto-expanding text area with live placeholder cycling realistic Hinglish examples (`"1 chai 2 samosa"`, `"2 masala dosa crispy, 1:15 slot"`).
   - **Mic Button** (`Web Speech API`, `en-IN` locale): pulsing saffron ring + live interim transcript while listening; gracefully disabled with tooltip if unsupported.
   - **Auto-Add Toggle** (`Auto-add voice to cart` ON by default for `>=0.85` confidence items; safely falls back to manual confirmation when confidence is low or tokens are unparsed).
   - **Quick Sample Chips** below input + live parse latency pill (e.g., `Parsed in 14 ms`).
2. **Parsed Preview & Editable Confirmation Chips:**
   - Parsed items display as interactive chips (`[ − 2 + ] Samosa`, `[ − 1 + ] Masala Chai`) with modifier pills (`crispy ×`, `+ Add modifier`) and confidence dots (green `>=0.85`, amber `<0.85`).
   - One-tap **`Add to Cart`** button (or automatic toast confirmation `"Added 1× Masala Chai, 2× Samosa to cart"` when auto-add triggers); `unparsed_tokens` surface in a dismissible amber bar with dish autocomplete.
3. **Browsable Quick-Add Menu & Persistent Active Cart:**
   - Compact category-filterable grid of the 18 canteen dishes with price, prep time, complexity badge, and `+ Add` button.
   - **Active Cart Panel:** Aggregates items added from voice, text, or menu taps (merging matching `menu_item_id + modifiers`), showing live item count, total ₹, total complexity points, quantity steppers, and `"Clear Cart"`.
4. **Custom Pickup Time Window Picker (`From` → `To`):**
   - Replaces fixed 5-minute pill buttons with two custom `<input type="time">` controls (**From** and **To**, plus quick `10m`/`15m`/`30m`/`45m` span helpers) and 12-hour window preview (`8:30 AM – 6:30 PM`).
   - Live availability indicator evaluates the custom range dynamically against kitchen prep lead time and 5-minute capacity buckets:
     - **Eligible:** Emerald confirmation bar (`1:10 PM - 1:25 PM (15 min) • 25 pts free`).
     - **Blocked / Full / Invalid Range:** Red alert explaining why (e.g., inverted range, too soon for dish prep time, or kitchen full) with 1-click **"Switch to <time> (<X> pts free)"** fallback buttons.
5. **Express QR Pickup Pass & Post-Meal Review:**
   - After simulated checkout (`Pay ₹150 (Demo)`), transitions smoothly into a **High-Contrast QR Pass Card**: explicit **"Order Confirmed • Pickup Instructions"** box telling the student both **when** (`1:10 – 1:25 PM`, grace until `1:35 PM`) and **where** (`College Canteen — Express Pickup Counter` or `Cafe 1 — St. Agnes Student Service Centre Counter`), scannable QR code, Order Code (`#AF-104`), and live status pill synced via SSE (`CONFIRMED` → `PREPARING` → `READY` → `PICKED_UP`).
   - Collapsible **Quick Meal Review** drawer on picked-up orders to test live ABSA extraction.

### 3.2 Kitchen Display System (`/kds`)
Full-bleed widescreen layout (`min-height: calc(100vh - 56px)`):

1. **Top KDS Control Strip:**
   - Live SSE connection pill (`● LIVE`), current 5-minute window indicator, and **Express QR Verify Input/Button** (supports pasting/entering order token or clicking a mock `"Simulate Scan"` on any ready order for rapid demo testing).
   - Verification banner displays large green **`VERIFIED — HANDOVER #AF-104`** or red **`HOLD/EXPIRED`** / **`INVALID SIGNATURE`** feedback for 4 seconds.
2. **Horizontal 5-Minute Slot Columns (Current + Next 3 Windows):**
   - Column Header: Slot time (`1:15 – 1:20 PM`), load meter (`22 / 25 pts`), countdown timer.
   - **Pinned Top "Batch Prep Summary" Card per Column:** Aggregates identical dishes across all orders in that slot so cooks prepare in bulk:
     - `Masala Dosa ×7` → `3× crispy • 2× plain • 2× less oil`
     - `Masala Chai ×5` → `4× kam sugar • 1× regular`
   - **Individual Order Ticket Cards below Batch Summary:** Compact cards showing `#AF-104`, items, modifiers, and 1-tap state advance button (`Start Prep` → `Mark Ready`).

### 3.3 Manager Analytics, Notice & Forecast Dashboard (`/manager`)
Structured 4-tab or 2×2 modular executive grid (`max-width: 1280px`):

1. **KPI Summary Strip:** Today's Predicted Orders, Est. Waste Saved (kg / %), Active Quality Alerts count, Average Peak Wait Reduction (%).
2. **ABSA Dish Quality Monitor:**
   - Alert banner for any dish crossing the negative threshold (e.g., `Masala Dosa: Temperature & Food Quality negative spike (4 reviews today)`).
   - 5-Aspect heatmap/stacked bar per dish (`Food Quality`, `Temperature`, `Portion Size`, `Price`, `Wait Time`) + **Live Review Tester** input to see instant aspect extraction.
3. **Campus Notice Extractor & Demand Impact:**
   - Textarea + preset circular buttons (`Exam Week`, `Half-Day Rain/Suspension`, `Tech Fest`).
   - Extracted structured chips (`Event: EXAM`, `Dates: Nov 30–Dec 4`, `Impact: 0.60× Footfall`) side-by-side with updated daily prep adjustments.
4. **Demand Forecast Ablation & Queue Simulator:**
   - **Forecast Chart:** Predicted vs. Actual/Baseline prep units per dish + clear **MAE & RMSE comparison card (`With NLP Signals` vs. `Without NLP Signals`)**.
   - **Interactive Queue Simulator:** Run/compare **FIFO Counter vs. Agno 5-Minute Slots** with slider controls (break arrival surge size, kitchen capacity) showing overlaid wait-time curves and `Wait-Time Reduction (%)` / `Peak Queue Length` KPIs.
