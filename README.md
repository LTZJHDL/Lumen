# Lumen

A multi-agent collaboration system inspired by the Transformer neural network architecture. It decomposes complex tasks into parallel subtasks processed by specialized LLM agents, using an iterative attention-FFN-review loop to converge on comprehensive solutions.

## Architecture

The system maps Transformer concepts to multi-agent orchestration:

| Transformer Concept | Lumen Mapping |
|---|---|
| **Token** | A subtask with its own lifecycle (ACTIVE → VERIFYING → CACHED) |
| **Embedding** | Full lifecycle context: task definition, commit history, current result |
| **CLS Token** | Global orchestrator — decomposes goals, reviews progress, produces final answer |
| **Attention** | Sparse filter + detail ranking for inter-task information exchange |
| **FFN** | Execution engine — advances each subtask with chain-of-thought reasoning |
| **Residual/Position** | Git-like commit log tracking all state changes (no overwrites) |

For detailed architecture documentation, see [`docs/architecture.md`](docs/architecture.md).

## Features

- **Parallel multi-agent processing**: All active tokens run Attention + FFN concurrently
- **Dynamic task decomposition**: CLS agent breaks goals into 3-7 independent subtasks
- **Delta initialization**: Update goals mid-run to spawn additional tasks without disrupting existing work
- **Auto-convergence**: Engine detects when all work is complete and synthesizes a final answer
- **Hot-reloadable prompts**: Edit agent prompts via the UI Prompt Lab — changes take effect immediately
- **Per-agent API routing**: Configure different LLM providers/models for each agent stage
- **Reference tokens**: Inject context documents that inform attention but don't participate in FFN
- **Manual task injection**: Add custom subtasks at any point during execution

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

Edit `backend/.env` with your API credentials:

```
OPENAI_API_KEY='your-api-key-here'
OPENAI_BASE_URL='https://api.openai.com/v1'
DEFAULT_MODEL='gpt-4o'
```

Works with any OpenAI-compatible API (OpenAI, DeepSeek, etc.).

### 4. Frontend setup

```bash
cd frontend-v2
npm install
```

### 5. Start the application

**Linux/macOS:**
```bash
./start.sh
```

**Windows (PowerShell):**
```powershell
.\start.ps1
```

**Or start manually:**
```bash
# Terminal 1 — Backend
cd backend && uvicorn main:app --reload

# Terminal 2 — Frontend
cd frontend-v2 && npm run dev
```

Open http://localhost:5173 in your browser.

## Usage

1. Enter a complex goal in the **Global Objectives** text area
2. Click **Initialize Task** — the CLS agent decomposes it into subtasks
3. Click **Step Iteration** to run one Attention → FFN → Review cycle, or **Auto Run** for multiple
4. Watch tokens progress through ACTIVE → VERIFYING → CACHED states
5. Click any token card to inspect its full reasoning chain, result, and commit history
6. When all work tokens are cached, the system converges and displays a synthesized **Final Answer**

## Project Structure

```
lumen/
├── backend/
│   ├── main.py                  # FastAPI app + API endpoints
│   ├── app/
│   │   ├── api/                 # Config & prompt REST routes
│   │   ├── core/                # Settings, logging
│   │   ├── engine/              # MacroEngine orchestration loop
│   │   ├── models/              # Pydantic schemas
│   │   ├── prompts/             # Jinja2 markdown prompt templates
│   │   ├── subagents/           # Agent implementations
│   │   └── utils/               # LLM client wrapper
│   ├── tests/                   # pytest test suite
│   ├── requirements.txt
│   └── .env.example
├── frontend-v2/
│   ├── src/
│   │   ├── api/                 # Typed API client
│   │   ├── components/          # Vue 3 components
│   │   ├── types/               # TypeScript interfaces
│   │   └── App.vue
│   └── package.json
├── docs/                        # Architecture & design documents
├── start.sh                     # Linux/macOS launcher
├── start.ps1                    # Windows launcher
└── .gitignore
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|---|---|---|
| `OPENAI_API_KEY` | API key for the LLM provider | (required) |
| `OPENAI_BASE_URL` | Base URL for the API | `https://api.openai.com/v1` |
| `DEFAULT_MODEL` | Default model for all agents | `gpt-4o` |
| `CORS_ORIGINS` | Allowed CORS origins (comma-separated) | `*` |
| `LOG_LEVEL` | Logging level (DEBUG, INFO, WARNING, ERROR) | `INFO` |
| `SUBAGENT_CONFIGS` | JSON string of per-agent overrides | `{}` |

### Per-Agent Overrides

Via the Settings UI or `SUBAGENT_CONFIGS` env var, you can assign different models/providers to each agent stage:

```json
{
  "ffn": {"model": "gpt-4o", "api_key": "sk-...", "base_url": "https://..."},
  "attention_sparse": {"model": "gpt-4o-mini"}
}
```

## Known Limitations

- **No persistence**: All state is in-memory. Refreshing the page or restarting the server loses all progress.
- **SPLIT/MERGE not implemented**: Agents can request task splits/merges, but the engine only logs these — actual execution is not yet built.
- **Single session**: Only one global engine instance. No multi-user or session management.
- **No streaming**: API calls are blocking; long-running iterations show no intermediate progress.

## License

MIT
