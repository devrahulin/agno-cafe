# State & Memory Tracker — Agno Food

**Project:** Agno Food (Group 12)  
**Last Updated:** 2026-11-30  
**Current Phase:** Phase 3 Complete — Final Presentation-Ready Product Live (Student, KDS & Manager Analytics)

---

## 1. Current Status

- **Completed:**
  - **Phase 0:** All 6 specification files authored and aligned in `/docs/spec/`.
  - **Phase 1:** Full vertical-slice skeleton built and verified (dual-portal auth for Student `25901`–`25975` & Cafe `cafe 1`/`cafe 2`/`canteen`, multi-outlet scoping, 26-item `Canteen` + 26-item `Cafe 1` + 15-item `Cafe 2` catalogs, 5-min complexity load balancer, HMAC-SHA256 QR verification, live SSE batched KDS).
  - **Phase 2:** Code-Mixed NLP Order Parser & Voice-to-Chip UX completed:
    - Upgraded `backend/app/nlp/order_parser.py` (`FastLocalOrderParser`) with Hinglish/English number words (`ek`..`das`, `single`, `double`), clause-scoped modifier parsing preventing bleed across items, fuzzy typo similarity recovery (`needs_confirmation=True`), residual unknown token detection, and flexible slot extraction (`1:15`, `1 30 pm`, `2 baje`, `abhi`, `15 min baad`).
    - Upgraded `frontend/src/views/StudentView.tsx` confirmation tray with inline `[ − qty + ]` steppers, toggleable modifiers, `+ mod` selector, and quick dish resolution dropdown for `unparsed_tokens`.
    - Added 58-case golden Hinglish/English test suite in `backend/tests/test_order_parser_golden.py` covering `Canteen`, `Cafe 1`, and `Cafe 2` menus, entity extraction, modifier scoping, time parsing, fuzzy fallback, and `<150ms` CPU latency.
    - Replaced the fixed 12-pill `5-Min Pickup Window` grid in `StudentView.tsx` with a custom **`From` → `To` Pickup Time Window** selector (`<input type="time">`, `10m`/`15m`/`30m`/`45m` quick spans, live kitchen prep/capacity checks via `evaluate_custom_window_eligibility`, and `custom_start_time`/`custom_end_time` persistence on `Order`), and added explicit **When & Where** pickup instructions (`outlet_label` and `pickup_location`, e.g., `College Canteen — Express Pickup Counter` vs. `Cafe 1 — St. Agnes Student Service Centre Counter`) on the checkout summary, toast, Recent Orders, and **Express QR Pass**.
    - Added custom pickup window, pickup location, and `Cafe 2` menu unit/API tests in `tests/test_slot_balancer.py` and `tests/test_end_to_end_api.py`.
  - **Phase 3:** Full Manager Analytics, ABSA, Notice Extractor, 60-Day Seeder (`SEED=42`), Demand Forecast Ablation, Interactive Queue Simulator, and Student Quick Meal Feedback drawer completed and verified.
- **Verified Checks (2026-12-05):**
  - `frontend`: `npm run build` (`tsc -b && vite build`) → succeeded (`built in 7.00s`).
  - `backend`: `.venv/bin/ruff check app tests` → `All checks passed!`.
  - `backend`: `.venv/bin/pytest -v` → **87 passed** (86 prior + 4/4 `tests/test_phase3_analytics.py` after final `notice_extractor.py` fix).
- **Not Started:**
  - Phase 3–5 (ABSA + Notice Extractor + 60-day seeder + Forecast ablation + Queue Simulator + Manager UI, Phase 4 `ml/` transformer benchmarks, Phase 5 polish).

---

## 2. Locked Technical & Product Decisions

| Decision Area | Locked Choice | Source |
| :--- | :--- | :--- |
| **Target Deliverable** | Full vertical-slice web prototype + offline ML benchmark suite | `PRD.md` |
| **Language & Menu** | Romanized Hinglish + English; 26-item `Canteen` + 26-item `Cafe 1` + 15-item `Cafe 2` catalogs | `PRD.md` |
| **App Stack** | React (Vite + TypeScript + Tailwind v4) + FastAPI + SQLite + SSE | `ARCHITECTURE.md` |
| **NLP Runtime** | Pluggable Dual-Mode (`fast_local` `<150ms` live CPU; offline HF transformers in `ml/`) | `ARCHITECTURE.md` |
| **Voice & Cart UX** | Text-first + Web Speech API (`en-IN`) mic + incremental Active Cart (auto-adds `>=0.85` items + manual chips & menu quick-add) | `DESIGN.md` |
| **Slot & QR Rules** | Custom student `From`–`To` pickup windows mapped onto 5-min kitchen capacity buckets (prep lead-time + complexity pts); nearest-3 fallback; HMAC-SHA256 QR + 10-min grace from window end | `ARCHITECTURE.md` |
| **Auth & Checkout** | Dual-portal login screen (`Student Login` + quick registration vs. `Cafe Login` for KDS/Manager, PBKDF2 + HMAC sessions) + simulated checkout | `PRD.md` |
| **Data & Simulation** | Deterministic 60-day seeder (`SEED=42`) + Forecast ablation + interactive FIFO vs. Agno simulator | `ARCHITECTURE.md` |
| **Visual System** | Dual-surface: Warm Light UI (Student/Manager) + High-Contrast Dark UI (KDS) | `DESIGN.md` |
| **Runtime Independence** | 100% self-contained local execution; zero paid external API dependencies | `RULES.md` |

---

## 3. Open Questions / Blockers

- **None blocking.** Note: `uv`, `node` (`v22.23.5`), and `npm` (`10.9.9`) were installed in `~/.local/bin` on this host, so ensure `~/.local/bin` is on `PATH` when launching Vite or `uv` commands.

---

## 4. Last Session Log

- **2026-11-30:** Completed Phase 2 (`FastLocalOrderParser`, inline draft confirmation editing, unparsed dish picker, and 55-case golden Hinglish test suite).

---

## 5. Next Exact Step

1. Begin **Phase 3**:
   - Build deterministic 60-day synthetic canteen seeder (`SEED=42`) in `backend/app/db/seeder.py`.
   - Implement `nlp/absa.py` (5-aspect classifier + dish quality alerts) and `nlp/notice_extractor.py` (date range, event type, footfall multiplier).
   - Implement `services/forecaster.py` (Baseline vs. NLP-augmented MAE/RMSE ablation) and `services/queue_sim.py` (FIFO vs. Agno 5-minute slots).
   - Build full `/manager` analytics dashboard in `frontend/src/views/ManagerView.tsx` + live meal review drawer in `StudentView.tsx`.
