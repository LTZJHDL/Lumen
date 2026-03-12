"""Tests for session persistence and async session coordination."""
import asyncio
from pathlib import Path
import uuid

import pytest

from app.engine.session_manager import SessionBusyError, SessionManager
from app.models.engine_types import Commit, CoreEmbedding, DetailEmbedding, SessionState, TokenEmbedding
from app.persistence.session_repository import SessionRepository, utc_now


class FakeEngine:
    def __init__(self, state: SessionState):
        self.session_id = state.session_id
        self.title = state.title
        self.iteration = state.iteration
        self.global_status = state.global_status
        self.global_goal = state.global_goal
        self.final_answer = state.final_answer
        self.top_k = state.top_k
        self.tokens = state.tokens
        self.created_at = state.created_at
        self.updated_at = state.updated_at

    async def initialize_task(self, user_goal: str, preserve_final_answer: bool = True):
        await asyncio.sleep(0.05)
        self.global_goal = user_goal
        self.global_status = 'RUNNING'

    async def run_one_iteration(self):
        await asyncio.sleep(0.05)
        self.iteration += 1
        self.global_status = 'CONVERGED' if self.iteration >= 2 else 'RUNNING'
        if self.global_status == 'CONVERGED':
            self.final_answer = 'done'
        return self.global_status == 'CONVERGED'

    def add_reference_token(self, title: str, content: str):
        token = TokenEmbedding(
            status='CACHED',
            is_reference=True,
            core=CoreEmbedding(task_definition=title, current_summary=content),
            detail=DetailEmbedding(full_task_description=title, current_result=content),
        )
        self.tokens[token.token_id] = token
        return token

    def delete_reference_token(self, token_id: str):
        del self.tokens[token_id]

    def add_manual_task(self, formatted_task):
        token = TokenEmbedding(
            core=CoreEmbedding(task_definition=formatted_task.core_task_definition, current_summary='manual'),
            detail=DetailEmbedding(full_task_description=formatted_task.detail_task_description, current_result=''),
        )
        self.tokens[token.token_id] = token
        return token

    def reset(self):
        self.tokens = {}
        self.iteration = 0
        self.global_status = 'IDLE'
        self.global_goal = ''
        self.final_answer = None

    def to_session_state(self, *, current_job=None):
        return SessionState(
            session_id=self.session_id,
            title=self.title,
            iteration=self.iteration,
            global_status=self.global_status,
            global_goal=self.global_goal,
            final_answer=self.final_answer,
            top_k=self.top_k,
            tokens=self.tokens,
            current_job=current_job,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )


@pytest.fixture
def repository() -> SessionRepository:
    tmp_dir = Path(__file__).resolve().parent / '.tmp'
    tmp_dir.mkdir(exist_ok=True)
    db_path = tmp_dir / f'{uuid.uuid4()}.sqlite3'
    return SessionRepository(str(db_path))


class TestSessionRepository:
    def test_roundtrip_state(self, repository: SessionRepository):
        state = repository.create_session('Demo')
        token = TokenEmbedding(
            core=CoreEmbedding(task_definition='task', current_summary='summary'),
            detail=DetailEmbedding(
                full_task_description='details',
                current_result='result',
                commit_history=[
                    Commit(author='test', action='UPDATE', summary='updated', diff_details='detail', result_snapshot='result')
                ],
            ),
        )
        state.tokens[token.token_id] = token
        state.global_status = 'RUNNING'
        state.updated_at = utc_now()
        repository.save_session_state(state)

        loaded = repository.get_session_state(state.session_id)
        assert loaded.tokens[token.token_id].detail.current_result == 'result'
        assert loaded.global_status == 'RUNNING'

    def test_marks_stale_jobs_failed(self):
        tmp_dir = Path(__file__).resolve().parent / '.tmp'
        tmp_dir.mkdir(exist_ok=True)
        db_path = tmp_dir / f'{uuid.uuid4()}.sqlite3'
        repo = SessionRepository(str(db_path))
        state = repo.create_session('Stale')
        job = repo.create_job(state.session_id, 'ITERATE', 1)
        repo.mark_job_running(state.session_id, job.job_id)

        restarted = SessionRepository(str(db_path))
        loaded = restarted.get_job(state.session_id, job.job_id)
        assert loaded.status == 'FAILED'
        assert 'restarted' in loaded.last_error.lower()


class TestSessionManager:
    @pytest.mark.asyncio
    async def test_same_session_rejects_parallel_jobs(self, repository: SessionRepository):
        manager = SessionManager(repository, engine_factory=FakeEngine)
        session = manager.create_session('Demo')
        await manager.enqueue_start(session.session_id, 'goal', True)
        with pytest.raises(SessionBusyError):
            await manager.enqueue_iteration(session.session_id)
        await manager._get_runtime(session.session_id).task

    @pytest.mark.asyncio
    async def test_different_sessions_run_in_parallel(self, repository: SessionRepository):
        manager = SessionManager(repository, engine_factory=FakeEngine)
        first = manager.create_session('First')
        second = manager.create_session('Second')

        first_job = await manager.enqueue_auto_run(first.session_id, 2)
        second_job = await manager.enqueue_auto_run(second.session_id, 2)
        await asyncio.gather(
            manager._get_runtime(first.session_id).task,
            manager._get_runtime(second.session_id).task,
        )

        assert repository.get_job(first.session_id, first_job.job_id).status == 'COMPLETED'
        assert repository.get_job(second.session_id, second_job.job_id).status == 'COMPLETED'
        assert manager.get_session_state(first.session_id).global_status == 'CONVERGED'
        assert manager.get_session_state(second.session_id).global_status == 'CONVERGED'

    @pytest.mark.asyncio
    async def test_restore_snapshot_appends_new_head(self, repository: SessionRepository):
        manager = SessionManager(repository, engine_factory=FakeEngine)
        session = manager.create_session('Restore')
        await manager.enqueue_auto_run(session.session_id, 2)
        await manager._get_runtime(session.session_id).task
        snapshots = manager.list_snapshots(session.session_id)
        target = snapshots[-1]

        restored = await manager.restore_snapshot(session.session_id, target.snapshot_id)
        updated_snapshots = manager.list_snapshots(session.session_id)

        assert restored.iteration == target.iteration
        assert len(updated_snapshots) == len(snapshots) + 1

