from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, Field

from app.models.control_requests import ControlRequest


TOKEN_STATUS = Literal['ACTIVE', 'CACHED', 'FAILED', 'VERIFYING', 'ARCHIVED']
SESSION_STATUS = Literal['IDLE', 'INITIALIZING', 'RUNNING', 'CONVERGED']
JOB_STATUS = Literal['QUEUED', 'RUNNING', 'COMPLETED', 'FAILED', 'STOPPED']
COMMIT_ACTION = Literal[
    'INIT',
    'UPDATE',
    'SPLIT',
    'MERGE',
    'REVERT',
    'CHERRY_PICK',
    'MARK_DONE',
    'SYSTEM_UPDATE',
    'ARCHIVE',
]


class Commit(BaseModel):
    commit_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    author: str
    action: COMMIT_ACTION
    summary: str
    diff_details: str
    result_snapshot: str = ''
    source_token_id: Optional[str] = None
    source_commit_id: Optional[str] = None


class CoreEmbedding(BaseModel):
    task_definition: str
    current_summary: str = ''
    recent_commits_summary: List[str] = Field(default_factory=list)


class DetailEmbedding(BaseModel):
    full_task_description: str
    commit_history: List[Commit] = Field(default_factory=list)
    current_result: str = ''


class TokenEmbedding(BaseModel):
    token_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    parent_id: Optional[str] = None
    status: TOKEN_STATUS = 'ACTIVE'
    is_reference: bool = False
    core: CoreEmbedding
    detail: DetailEmbedding


class AttentionInsight(BaseModel):
    token_id: str
    relevance_level: Literal['HIGH', 'MEDIUM', 'LOW']
    reason: str
    extracted_insight: str


class AttentionOutput(BaseModel):
    query_token_id: str
    top_k_related_tokens: List[AttentionInsight]


class FFNOutput(BaseModel):
    token_id: str
    reasoning_process: str
    new_result: str
    is_completed: bool
    control_requests: List[ControlRequest] = Field(default_factory=list)


class ClsReviewOutput(BaseModel):
    global_reasoning: str
    tokens_to_cache: List[str] = Field(default_factory=list)
    new_global_summary: str
    operations_to_apply: List[ControlRequest] = Field(default_factory=list)


class SynthesisOutput(BaseModel):
    reasoning: str
    final_answer: str


class TaskFormatOutput(BaseModel):
    core_task_definition: str
    detail_task_description: str


class SessionJob(BaseModel):
    job_id: str
    session_id: str
    job_type: Literal['START', 'ITERATE', 'AUTO_RUN']
    status: JOB_STATUS
    progress_current: int = 0
    progress_total: int = 0
    stop_requested: bool = False
    last_error: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None


class SessionSnapshot(BaseModel):
    snapshot_id: str
    session_id: str
    iteration: int
    global_status: SESSION_STATUS
    final_answer: Optional[str] = None
    created_at: str


class SessionState(BaseModel):
    session_id: str
    title: str
    iteration: int
    global_status: SESSION_STATUS
    global_goal: str
    final_answer: Optional[str]
    top_k: int
    tokens: Dict[str, TokenEmbedding]
    current_job: Optional[SessionJob] = None
    created_at: str
    updated_at: str


class SessionSummary(BaseModel):
    session_id: str
    title: str
    global_goal: str
    global_status: SESSION_STATUS
    iteration: int
    created_at: str
    updated_at: str
    current_job: Optional[SessionJob] = None
