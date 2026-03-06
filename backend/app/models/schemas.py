from typing import List, Optional, Literal
from pydantic import BaseModel, Field
from datetime import datetime, timezone
import uuid

# --- 1. Commit Definitions ---

class Commit(BaseModel):
    commit_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    author: str = Field(description="e.g., 'cls-ffn', 'subagent-ffn'")
    action: Literal['INIT', 'UPDATE', 'SPLIT_REQUEST', 'MERGE_REQUEST', 'MARK_DONE', 'SYSTEM_UPDATE']
    summary: str = Field(description="Short one-line summary for Core Embedding")
    diff_details: str = Field(description="Detailed reasoning or state changes for Detail Embedding")

# --- 2. Token Embedding Definitions ---

class CoreEmbedding(BaseModel):
    task_definition: str = Field(description="Concise description of the task")
    current_summary: str = Field(default="", description="Latest one-line summary of progress")
    recent_commits_summary: List[str] = Field(default_factory=list, description="List of recent commit summaries")

class DetailEmbedding(BaseModel):
    full_task_description: str = Field(description="Detailed requirements and background")
    commit_history: List[Commit] = Field(default_factory=list)
    current_result: str = Field(default="", description="Current detailed result or intermediate findings")

class TokenEmbedding(BaseModel):
    token_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    parent_id: Optional[str] = Field(default=None, description="UUID of the parent token, e.g., CLS_TOKEN_ID or the token it split from")
    status: Literal['ACTIVE', 'CACHED', 'FAILED', 'VERIFYING'] = Field(default='ACTIVE')
    is_reference: bool = Field(default=False, description="True if this token is a reference/context-only token, not a work token")

    core: CoreEmbedding
    detail: DetailEmbedding

# --- 3. Subagent I/O Definitions ---

class AttentionInsight(BaseModel):
    token_id: str
    relevance_level: Literal['HIGH', 'MEDIUM', 'LOW']
    reason: str
    extracted_insight: str

class AttentionOutput(BaseModel):
    query_token_id: str
    top_k_related_tokens: List[AttentionInsight]

class ControlRequest(BaseModel):
    type: Literal['SPLIT', 'MERGE', 'NEED_MORE_INFO', 'REVERT']
    details: str

class FFNOutput(BaseModel):
    token_id: str
    reasoning_process: str = Field(description="Chain of Thought reasoning")
    new_result: str = Field(description="Updated task result")
    is_completed: bool = Field(description="True if the task is completely solved")
    control_requests: List[ControlRequest] = Field(default_factory=list)

class ClsReviewOutput(BaseModel):
    global_reasoning: str = Field(description="Global state assessment reasoning")
    tokens_to_cache: List[str] = Field(default_factory=list, description="Token IDs to move to CACHED status")
    new_global_summary: str = Field(description="Updated overall system summary")

class SynthesisOutput(BaseModel):
    reasoning: str = Field(description="How token results combine to answer the original goal")
    final_answer: str = Field(description="Comprehensive final answer synthesized from all completed tokens")

class TaskFormatOutput(BaseModel):
    core_task_definition: str = Field(description="Precise one-sentence task definition")
    detail_task_description: str = Field(description="Detailed requirements, context, and expected output")
