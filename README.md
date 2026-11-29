# Agno Food — Smart Campus Canteen & NLP Operations Platform

**Team:** Group 12  
**Specs:** See [`docs/spec/`](docs/spec/PRD.md) for the locked PRD, Architecture, Rules, Design System, Roadmap, and State Memory.

---

## Quick Start (Local Prototype)

### 1. Backend (FastAPI + SQLite)

```bash
cd backend
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```bash
cd backend
source .venv/bin/activate
pytest -v
```

### 2. Frontend (React + Vite + TypeScript + Tailwind)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (API requests proxy to `http://localhost:8000` in Vite dev mode).

---

## Current Milestone

- **Phase 0:** Specification docs complete (`/docs/spec/`).
- **Phase 1:** Core skeleton, 18-item menu seed, 5-minute complexity-weighted slot load balancer, HMAC-SHA256 QR verification, live SSE KDS, and dual-surface UI shell.
