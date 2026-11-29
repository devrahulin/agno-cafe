# State & Memory Tracker — Agno Food

**Project:** Agno Food (Group 12)  
**Last Updated:** 2026-11-29  
**Current Phase:** Phase 1 Complete — Ready for Phase 2 (Code-Mixed NLP Order Parser & Golden Benchmark)

---

## 1. Current Status

- **Completed:**
  - **Phase 0:** All 6 specification files authored and aligned in `/docs/spec/`.
  - **Phase 1:** Full vertical-slice skeleton built and verified:
    - Repo hygiene: `.gitignore`, `README.md`, `ml/` structure, `backend/pyproject.toml`, Python 3.12 `uv` venv (`backend/.venv`), Node `v22.23.5` + `npm` (`~/.local/bin`).
    - Backend (`backend/app/`): SQLModel tables (`MenuItem`, `TimeSlot`, `Order`, `OrderItem`, `Review`, `CampusNotice`, `DailySummaryLog`, `UserAccount`), portal authentication (`services/auth_service.py`, `routers/auth.py` with PBKDF2 + HMAC session tokens, Student accounts `25901`–`25975` using password `0007`, and Cafe accounts `cafe 1`, `cafe 2`, `canteen` using password `admin`), idempotent 18-item Hinglish-aliased Indian canteen catalog, atomic 5-min complexity load balancer (`services/slot_balancer.py`), HMAC-SHA256 QR token signing/verification with 10-min grace window (`services/qr_tokens.py`), live SSE broadcaster & batched KDS queries (`services/kds_stream.py`, `services/kds_queries.py`), starter `OrderParserEngine` (`nlp/order_parser.py`), and FastAPI routers (`auth`, `menu`, `slots`, `orders`, `kds`, `nlp`).
    - Frontend (`frontend/src/`): Dual-surface React + TypeScript + Tailwind v4 app starting on a dual-portal `LoginView` (`Student Login` + self-signup vs. `Cafe Login` for KDS/Manager), portal-gated `TopNav` + `Logout` + demo clock shift controls, `StudentView` with Voice/Text composer, Web Speech API `en-IN` mic, auto-add toggle, editable confirmation chips, 18-item browsable menu, persistent Active Cart with deterministic `(dish + modifiers)` merging, 5-min slot picker with nearest-slot fallback, and live QR pass; dark `KdsView` with SSE batch summaries, status transitions, and QR verification; `ManagerView` Phase 1 overview.
- **Verified Checks (2026-11-29):**
  - `backend`: `.venv/bin/ruff check app tests` → `All checks passed!`
  - `backend`: `.venv/bin/pytest -v` → `9 passed` (`test_menu_has_18_items`, `test_parse_order_and_kds_batch_flow`, `test_parse_voice_phrase_1_chai_2_samosa`, `test_qr_verify_success_and_replay_rejection`, `test_qr_tamper_rejected`, `test_qr_grace_window_boundary`, `test_prep_lead_time_blocks_immediate_slot_and_suggests_nearest`, `test_capacity_throttling_blocks_overload_and_suggests_alternatives`, `test_concurrent_booking_never_overbooks_slot`).
  - `backend`: Lifespan smoke check → `health=ok, menu=18, slots=39, kds_cols=11`.
  - `frontend`: `npm run build` (`tsc -b && vite build`) → succeeded with 0 TypeScript errors (`1.22s`).
- **Not Started:**
  - Phase 2–5 (`fast_local` Hinglish NLP upgrade + 50+ golden cases, Phase 3 ABSA + Notice Extractor + 60-day seeder + Forecast ablation + Queue Simulator + Manager UI, Phase 4 `ml/` transformer benchmarks, Phase 5 polish).

---

## 2. Locked Technical & Product Decisions

| Decision Area | Locked Choice | Source |
| :--- | :--- | :--- |
| **Target Deliverable** | Full vertical-slice web prototype + offline ML benchmark suite | `PRD.md` |
| **Language & Menu** | Romanized Hinglish + English; curated 18-item canteen catalog | `PRD.md` |
| **App Stack** | React (Vite + TypeScript + Tailwind v4) + FastAPI + SQLite + SSE | `ARCHITECTURE.md` |
| **NLP Runtime** | Pluggable Dual-Mode (`fast_local` `<150ms` live CPU; offline HF transformers in `ml/`) | `ARCHITECTURE.md` |
| **Voice & Cart UX** | Text-first + Web Speech API (`en-IN`) mic + incremental Active Cart (auto-adds `>=0.85` items + manual chips & menu quick-add) | `DESIGN.md` |
| **Slot & QR Rules** | Whole-order 5-min slots gated by max prep time + complexity pts; nearest-3 slot fallback; HMAC-SHA256 QR + 10-min grace | `ARCHITECTURE.md` |
| **Auth & Checkout** | Dual-portal login screen (`Student Login` + quick registration vs. `Cafe Login` for KDS/Manager, PBKDF2 + HMAC sessions) + simulated checkout | `PRD.md` |
| **Data & Simulation** | Deterministic 60-day seeder (`SEED=42`) + Forecast ablation + interactive FIFO vs. Agno simulator | `ARCHITECTURE.md` |
| **Visual System** | Dual-surface: Warm Light UI (Student/Manager) + High-Contrast Dark UI (KDS) | `DESIGN.md` |
| **Runtime Independence** | 100% self-contained local execution; zero paid external API dependencies | `RULES.md` |

---

## 3. Open Questions / Blockers

- **None blocking.** Note: `uv`, `node` (`v22.23.5`), and `npm` (`10.9.9`) were installed in `~/.local/bin` on this host, so ensure `~/.local/bin` is on `PATH` when launching Vite or `uv` commands.

---

## 4. Last Session Log

- **2026-11-29:** Completed Phase 1 implementation across `backend/` and `frontend/`, added Student & Cafe portal login screen (`LoginView` + `/api/auth/*` + `UserAccount`), synced `/docs/spec/`, and verified all backend/frontend build & test gates.

---

## 5. Next Exact Step

1. User can optionally start both servers locally to test the Phase 1 UI (`Student` → `Kitchen KDS` → `QR Verify`).
2. Begin **Phase 2**: upgrade `backend/app/nlp/order_parser.py` (fuzzy Hinglish typo tolerance, multi-clause modifier scoping, Hindi/English number-word parsing, relative time slots like `"abhi"`, `"15 min baad"`) and verify against a 50+ order golden Hinglish test suite (`<150ms` CPU latency).
