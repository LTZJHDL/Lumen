# Lumen

Lumen is a multi-agent collaboration system inspired by Transformer architecture. It breaks complex goals into parallel subtasks, runs iterative Attention -> FFN -> CLS review loops, and now persists each session independently with asynchronous background execution.

## Architecture

| Transformer Concept | Lumen Mapping |
|---|---|
| **Token** | A subtask with its own lifecycle (`ACTIVE -> VERIFYING -> CACHED` or `ARCHIVED`) |
| **Embedding** | Full lifecycle context: task definition, commit history, current result |
| **CLS Token** | Global orchestrator that decomposes goals, approves structural operations, and synthesizes final answers |
| **Attention** | Sparse filter + detail ranking for inter-task information exchange |
| **FFN** | Execution engine that advances each token and can emit structural control requests |
| **Residual / Position** | Git-like commit log tracking all state changes without overwrite |

For more detail, see [docs/architecture.md](docs/architecture.md).

## Features

- Multi-session workspace with SQLite-backed persistence
- Session-scoped async jobs for `start`, `iterate`, and `auto_run`
- Per-session history snapshots with restore
- Structured control operations: `split`, `merge`, `revert`, `cherry-pick`
- Raw-content copy for final answers and token results
- Shared prompt lab and per-agent model routing
- Reference tokens and manual task injection

## Prerequisites

- Python 3.10+
- Node.js 18+

## Setup

### 1. Clone the repository

```bash
git clone <repo-url>
cd lumen
```

### 2. Backend setup

```bash
cd backend
python -m venv venv

# Linux/macOS
source venv/bin/activate
# Windows
.\venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
```

Edit `backend/.env` with your provider settings:

```env
OPENAI_API_KEY='your-api-key-here'
OPENAI_BASE_URL='https://api.openai.com/v1'
DEFAULT_MODEL='gpt-4o'
SQLITE_DB_PATH='C:/share_workspace/Lumen/backend/data/lumen.sqlite3'
```

Any OpenAI-compatible API can be used.

### 4. Frontend setup

```bash
cd frontend-v2
npm install
```

### 5. Start the application

**Linux/macOS**
```bash
./start.sh
```

**Windows (PowerShell)**
```powershell
.\start.ps1
```

**Manual start**
```bash
# Terminal 1 — Backend
cd backend && uvicorn main:app --reload

# Terminal 2 — Frontend
cd frontend-v2 && npm run dev
```

Open <http://localhost:5173>.

## Usage

1. Create or select a session from the session sidebar.
2. Enter a goal in **Global Objectives**.
3. Use **Initialize Task**, **Step Iteration**, or **Auto Run**.
4. Watch jobs progress per session while other sessions remain available.
5. Inspect tokens, commit history, and snapshots.
6. Restore a snapshot when needed, or copy raw final/token content directly.

## Project Structure

```text
lumen/
├── backend/
│   ├── main.py
│   ├── app/
│   │   ├── api/          # session, config, and prompt routes
│   │   ├── core/         # settings and logging
│   │   ├── engine/       # macro engine, session manager, control execution
│   │   ├── models/       # Pydantic models and structured control requests
│   │   ├── persistence/  # SQLite repository
│   │   ├── prompts/      # markdown prompt templates
│   │   ├── subagents/    # agent implementations
│   │   └── utils/        # LLM client wrapper
│   ├── tests/
│   └── .env.example
├── frontend-v2/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── types/
│   │   └── App.vue
├── docs/
├── start.sh
├── start.ps1
└── .gitignore
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|---|---|---|
| `OPENAI_API_KEY` | API key for the LLM provider | required |
| `OPENAI_BASE_URL` | Base URL for the provider | `https://api.openai.com/v1` |
| `DEFAULT_MODEL` | Default model for all agents | `gpt-4o` |
| `SQLITE_DB_PATH` | SQLite database path for session persistence | `backend/data/lumen.sqlite3` |
| `CORS_ORIGINS` | Allowed CORS origins (comma-separated) | `*` |
| `SUBAGENT_CONFIGS` | JSON string of per-agent overrides | `{}` |

### Per-Agent Overrides

```json
{
  "ffn": {"model": "gpt-4o", "api_key": "sk-...", "base_url": "https://..."},
  "attention_sparse": {"model": "gpt-4o-mini"}
}
```

## Current Notes

- Each session allows at most one running job at a time, but different sessions can run in parallel.
- Snapshot restore rewrites the current session head while preserving prior history.
- Structural operations are approved by the CLS review stage and executed automatically by the engine.
- There is still no live streaming UI; job progress is observed through polling.

## License

MIT
