# Agent Evaluation Workbench

A local-first web application pairing a tool-calling appointment-booking assistant (backed by a deterministic mock calendar) with a 40-scenario A/B evaluation harness and interactive dashboard.

## Tech Stack

- **Backend:** FastAPI (Python 3.11) + Pydantic + Uvicorn
- **Frontend:** React + TypeScript + Vite + Tailwind CSS
- **Storage:** SQLite (`data/workbench.db`) for evaluation runs, traces, and reports
- **LLM Integration:** OpenAI-compatible & Gemini APIs via `.env.local`, plus a zero-key **Deterministic Mock Mode** (`mock-v1-baseline` vs `mock-v2-improved`)

## Setup & Running Locally

### 1. Backend (FastAPI + SQLite)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # On macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

pytest -v                       # Run MockCalendar unit tests
python scripts/run_eval.py      # Run 40-scenario A/B evaluation via CLI
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev                     # Starts Vite dev server at http://localhost:5173 (proxies /api to :8000)
```

## Switching Between Mock Mode and Real LLM API Keys

By default (with no API keys set), the workbench runs in **Deterministic Mock Mode** using `mock-v1-baseline` and `mock-v2-improved`.

To enable real LLM models, create `.env.local` in the project root:

```env
# Option 1: OpenAI or any OpenAI-compatible endpoint
OPENAI_API_KEY=sk-...
# OPENAI_BASE_URL=https://api.openai.com/v1

# Option 2: Google Gemini
GEMINI_API_KEY=AIza...
```

Restart the FastAPI backend and the configured real models (`gpt-4o-mini`, `gpt-4o`, `gemini-2.5-flash`, `gemini-2.5-pro`) will appear in the model selector.
