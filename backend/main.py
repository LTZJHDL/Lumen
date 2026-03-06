from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any

from app.core.config import settings
from app.core.logging_config import setup_logging, get_logger
from app.engine.macro_engine import MacroEngine
from app.subagents.task_format_agent import task_format_subagent
from app.api.config_routes import router as config_router
from app.api.prompt_routes import router as prompt_router

# Initialize logging
setup_logging()
logger = get_logger("api")

app = FastAPI(title="Lumen Backend API")

# CORS configuration
cors_origins = settings.CORS_ORIGINS
if cors_origins == "*":
    allow_origins = ["*"]
else:
    allow_origins = [o.strip() for o in cors_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(config_router)
app.include_router(prompt_router)

# Global engine instance for MVP (In a real app, you'd manage sessions)
engine = MacroEngine()

class TaskRequest(BaseModel):
    user_goal: str | None = None
    preserve_final_answer: bool = True

@app.post("/api/start")
async def start_task(req: TaskRequest):
    """
    Initializes the engine with a complex user goal.
    If already initialized, it updates the goal and spawns Delta-tasks to cover missed aspects.
    """
    goal = req.user_goal or engine.global_goal
    if not goal:
        raise HTTPException(status_code=400, detail="Global objective is empty.")

    try:
        await engine.initialize_task(goal, preserve_final_answer=req.preserve_final_answer)
        return {"status": "started", "message": "Engine initialized with subtasks."}
    except Exception as e:
        logger.error("Initialization failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Initialization failed: {str(e)}")

@app.post("/api/iterate")
async def run_iteration():
    """
    Forces the engine to run exactly one iteration of Attention -> FFN -> CLS Review.
    """
    if engine.global_status == "CONVERGED":
         return {"status": "converged", "message": "System has already converged."}

    try:
        is_converged = await engine.run_one_iteration()
        return {
            "status": "iterated",
            "iteration": engine.iteration,
            "is_converged": is_converged
        }
    except Exception as e:
        logger.error("Iteration failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Iteration failed: {str(e)}")

class AutoRunRequest(BaseModel):
    max_steps: int = 5

@app.post("/api/auto_run")
async def run_iterations_auto(req: AutoRunRequest):
    """
    Continuously iterates up to max_steps or until converged.
    """
    if engine.global_status == "CONVERGED":
         return {"status": "converged", "message": "System has already converged."}

    try:
        is_converged = await engine.run_auto_iterations(req.max_steps)
        return {
            "status": "auto_run_complete",
            "iteration": engine.iteration,
            "is_converged": is_converged,
            "final_answer": engine.final_answer
        }
    except Exception as e:
        logger.error("Auto run failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Auto run failed: {str(e)}")

@app.get("/api/state")
async def get_system_state() -> Dict[str, Any]:
    """
    Returns the current global state and all active/cached tokens.
    """
    return {
        "iteration": engine.iteration,
        "global_status": engine.global_status,
        "global_goal": engine.global_goal,
        "final_answer": engine.final_answer,
        "top_k": engine.top_k,
        "tokens": {tid: t.model_dump() for tid, t in engine.tokens.items()}
    }

@app.get("/api/history")
async def get_history() -> Dict[str, Any]:
    """
    Returns the history of states for visualization.
    """
    return {
        "snapshots": engine.history_snapshots
    }

@app.get("/health")
async def health_check():
    return {"status": "ok"}

class EngineConfigRequest(BaseModel):
    top_k: int | None = None

@app.post("/api/engine_config")
async def update_engine_config(req: EngineConfigRequest):
    """Updates engine runtime parameters like top_k."""
    if req.top_k is not None:
        engine.top_k = max(1, min(req.top_k, 20))
    return {"status": "success", "top_k": engine.top_k}

@app.post("/api/reset")
async def reset_engine():
    """Resets the engine to its initial IDLE state."""
    engine.tokens.clear()
    engine.iteration = 0
    engine.global_status = "IDLE"
    engine.final_answer = None
    engine.global_goal = ""
    engine.history_snapshots.clear()
    return {"status": "success", "message": "Engine reset."}

# --- Manual Task Creation ---

class ManualTaskRequest(BaseModel):
    raw_input: str

@app.post("/api/manual_task")
async def create_manual_task(req: ManualTaskRequest):
    """Formats a user's rough task input and creates a new ACTIVE work token."""
    try:
        existing_tokens = list(engine.tokens.values()) if engine.tokens else None
        formatted = await task_format_subagent(req.raw_input, existing_tokens)
        token = engine.add_manual_task(formatted)
        return {
            "status": "success",
            "token_id": token.token_id,
            "core_task_definition": formatted.core_task_definition,
            "detail_task_description": formatted.detail_task_description,
        }
    except Exception as e:
        logger.error("Manual task creation failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Manual task creation failed: {str(e)}")

# --- Reference Token CRUD ---

class ReferenceTokenRequest(BaseModel):
    title: str
    content: str

@app.post("/api/reference_token")
async def add_reference_token(req: ReferenceTokenRequest):
    """Adds a reference/context token that provides information to attention but is not processed by FFN."""
    token = engine.add_reference_token(req.title, req.content)
    return {"status": "success", "token_id": token.token_id}

@app.delete("/api/reference_token/{token_id}")
async def delete_reference_token(token_id: str):
    """Deletes a reference token. Only tokens with is_reference=True can be deleted via this endpoint."""
    token = engine.tokens.get(token_id)
    if not token:
        raise HTTPException(status_code=404, detail="Token not found.")
    if not token.is_reference:
        raise HTTPException(status_code=400, detail="Only reference tokens can be deleted via this endpoint.")
    del engine.tokens[token_id]
    return {"status": "success", "message": "Reference token deleted."}
