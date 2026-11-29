# Project Development Rules — Agno Food

**Project:** Agno Food (Group 12)  
**Scope:** Hard engineering, ML/data, security, and AI-agent guardrails for prototype development.

---

## 1. Runtime & Dependency Boundaries

1. **100% Self-Contained Local Execution:**
   - The live application (`backend` + `frontend`) MUST run completely offline/locally without requiring paid external API keys or third-party cloud databases.
   - Browser Web Speech API for voice input is strictly progressive enhancement; every feature must work 100% via standard keyboard/text input if mic permissions or browser speech engines are unavailable.
2. **Dependency Discipline:**
   - Do not add heavy new Python/Node packages without stopping to justify why existing stack libraries (`FastAPI`, `SQLModel`, `scikit-learn`, `LightGBM`, `React`, `Tailwind`, `lucide-react`, `recharts`) are insufficient.
   - Keep `backend/requirements.txt` lean for live CPU execution; isolate heavy GPU/Hugging Face training libraries (`transformers`, `datasets`, `accelerate`) in `ml/requirements-ml.txt` so the prototype app stays lightweight.
3. **Zero Silent Network Calls:**
   - The live FastAPI server must never attempt background Hugging Face model downloads during request handling. Models used in `fast_local` mode must initialize from local assets or deterministic startup routines with explicit status logging.

---

## 2. ML, Data & Reproducibility Guardrails

1. **Strict Separation of Live Inference vs. Research Benchmarks:**
   - All live request pipelines live under `backend/app/nlp/` and conform to `backend/app/nlp/interfaces.py`.
   - All dataset generation, transformer fine-tuning, and metric tables live under `ml/`. Never import training loops into FastAPI runtime routes.
2. **No Template/Data Leakage in Evaluation:**
   - In `ml/datasets/`, train/validation/test splits must separate paraphrased templates, unique dish combinations, and slang variations by split group so test F1 and Exact-Match reflect real generalization.
3. **Deterministic Seeds Everywhere:**
   - The 60-day synthetic canteen seeder (`backend/app/db/seeder.py`), forecasting train/test split, and discrete-event queue simulator (`services/queue_sim.py`) must use explicit, configurable seeds (default `SEED=42`) so demo metrics and paper charts are reproducible.
4. **Git Hygiene for Artifacts:**
   - **Never commit:** model weights (`.pt`, `.bin`, `.safetensors`, `.onnx`), SQLite runtime DBs (`*.db`, `*.sqlite`), virtual environments, `node_modules`, or `.env` files. Add explicit `.gitignore` rules in Phase 1 before writing code.

---

## 3. Code Style, Structure & Error Handling

1. **Backend (Python 3.11+ / FastAPI):**
   - Full type annotations on all functions, Pydantic v2 schemas for every request/response, and Ruff formatting/linting compliance.
   - Keep route handlers thin: HTTP validation and response mapping only; place business logic in `services/` and `nlp/`.
   - **No silent failures:** Return structured error responses (`{ "error_code": str, "message": str, "details": ... }`) with accurate HTTP status codes (`400`, `404`, `409` for full slots, `422` for parse/validation issues).
   - Wrap slot booking + order insertion in atomic DB transactions (`BEGIN IMMEDIATE`) to prevent race conditions.
2. **Frontend (React + TypeScript + Vite):**
   - Strict TypeScript (`"strict": true`, zero `any` leaks on API responses).
   - Mirror backend JSON contracts cleanly in `frontend/src/types/`.
   - Handle `loading`, `empty`, `low-confidence parse`, `slot-full conflict`, and `API unreachable` states explicitly in the UI.
3. **Testing Requirements:**
   - Every operational invariant must have automated `pytest` coverage before Phase sign-off:
     - Code-mixed order parsing accuracy on golden Hinglish cases & low-confidence fallbacks.
     - Slot capacity throttling, prep lead-time gating, and nearest-slot suggestions.
     - HMAC-SHA256 QR token signing, tampering rejection, duplicate-redeem rejection, and `10-min` grace expiration.
     - Deterministic seeding and Forecast `With NLP` vs `Without NLP` ablation execution.

---

## 4. Security & Privacy Constraints

1. **QR Token Integrity:**
   - `QR_SECRET` must be read from environment config (with an explicit dev-only default flagged in logs, never hardcoded silently in production checks).
   - Always validate signatures using constant-time comparison (`hmac.compare_digest`).
2. **No PII Storage:**
   - Mock student profiles use synthetic IDs/aliases (`STU-101`, `Aarav S.`)—never store real phone numbers, emails, passwords, or raw voice audio clips on disk.
3. **Prompt/Text Injection Hygiene:**
   - Treat all user order inputs, student reviews, and pasted campus notices strictly as untrusted plain text; escape/sanitize before rendering (never `dangerouslySetInnerHTML`) and use parameterized SQLModel queries everywhere.

---

## 5. AI Agent & Iteration Boundaries

When working in Google Antigravity IDE across sessions, the coding agent **MUST pause and ask for user confirmation** before:
1. Modifying any locked JSON schema in `ARCHITECTURE.md` Section 4 or changing core SQLModel tables after Phase 1.
2. Adding new third-party dependencies outside the approved stack.
3. Refactoring directory layout across `backend/`, `frontend/`, or `ml/`.
4. Replacing `fast_local` NLP defaults with heavy runtime dependencies.
5. Dropping or resetting existing specification rules in `/docs/spec/`.

**Mandatory Session End Step:** Update `docs/spec/STATE_MEMORY.md` at the end of every coding session with verified test results, completed checkpoints, active blockers, and the next immediate step.
