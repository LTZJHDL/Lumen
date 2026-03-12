from typing import List

from pydantic import BaseModel

from app.models.engine_types import SessionSnapshot, SessionState, SessionSummary


class SessionHistoryResponse(BaseModel):
    snapshots: List[SessionSnapshot]


class SessionListResponse(BaseModel):
    sessions: List[SessionSummary]


class SessionCreateResponse(BaseModel):
    session: SessionState


class AsyncJobResponse(BaseModel):
    job: object
