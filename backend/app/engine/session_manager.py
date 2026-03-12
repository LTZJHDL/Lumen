import asyncio
import inspect
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional

from app.engine.macro_engine import MacroEngine
from app.models.engine_types import SessionJob, SessionSnapshot, SessionState, SessionSummary, TaskFormatOutput
from app.persistence.session_repository import SessionRepository, utc_now


class SessionBusyError(RuntimeError):
    pass


@dataclass
class SessionRuntime:
    engine: MacroEngine
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    task: Optional[asyncio.Task] = None


class SessionManager:
    def __init__(self, repository: SessionRepository, engine_factory: Callable[[SessionState], MacroEngine] = MacroEngine.from_session_state):
        self.repository = repository
        self.engine_factory = engine_factory
        self._runtimes: dict[str, SessionRuntime] = {}

    def list_sessions(self) -> list[SessionSummary]:
        return self.repository.list_sessions()

    def create_session(self, title: Optional[str] = None) -> SessionState:
        session_title = title or f"Session {datetime.now().strftime('%H:%M:%S')}"
        state = self.repository.create_session(session_title)
        self._runtimes[state.session_id] = SessionRuntime(engine=self.engine_factory(state))
        return state

    def get_session_state(self, session_id: str) -> SessionState:
        state = self.repository.get_session_state(session_id)
        if session_id not in self._runtimes:
            self._runtimes[session_id] = SessionRuntime(engine=self.engine_factory(state))
        return state

    def list_snapshots(self, session_id: str) -> list[SessionSnapshot]:
        self.get_session_state(session_id)
        return self.repository.list_snapshots(session_id)

    async def restore_snapshot(self, session_id: str, snapshot_id: str) -> SessionState:
        runtime = self._get_runtime(session_id)
        self._ensure_idle(runtime)
        async with runtime.lock:
            state = self.repository.restore_snapshot(session_id, snapshot_id)
            runtime.engine = self.engine_factory(state)
            return state

    async def update_engine_config(self, session_id: str, top_k: int) -> SessionState:
        return await self._mutate_idle_session(session_id, lambda engine: setattr(engine, 'top_k', max(1, min(top_k, 20))))

    async def add_reference_token(self, session_id: str, title: str, content: str) -> SessionState:
        return await self._mutate_idle_session(session_id, lambda engine: engine.add_reference_token(title, content))

    async def delete_reference_token(self, session_id: str, token_id: str) -> SessionState:
        return await self._mutate_idle_session(session_id, lambda engine: engine.delete_reference_token(token_id))

    async def add_manual_task(self, session_id: str, formatted_task: TaskFormatOutput) -> tuple[SessionState, str]:
        token_id_holder: dict[str, str] = {}

        def mutate(engine: MacroEngine) -> None:
            token = engine.add_manual_task(formatted_task)
            token_id_holder['token_id'] = token.token_id

        state = await self._mutate_idle_session(session_id, mutate)
        return state, token_id_holder['token_id']

    async def reset_session(self, session_id: str) -> SessionState:
        runtime = self._get_runtime(session_id)
        self._ensure_idle(runtime)
        async with runtime.lock:
            current_state = self.repository.get_session_state(session_id)
            runtime.engine = self.engine_factory(current_state)
            previous_top_k = runtime.engine.top_k
            runtime.engine.reset()
            runtime.engine.top_k = previous_top_k
            return self._persist_runtime(runtime)

    async def delete_session(self, session_id: str) -> None:
        runtime = self._get_runtime(session_id)
        self._ensure_idle(runtime)
        async with runtime.lock:
            self.repository.delete_session(session_id)
            self._runtimes.pop(session_id, None)

    async def enqueue_start(self, session_id: str, user_goal: str, preserve_final_answer: bool) -> SessionJob:
        return await self._enqueue_job(session_id, 'START', {'user_goal': user_goal, 'preserve_final_answer': preserve_final_answer}, 1)

    async def enqueue_iteration(self, session_id: str) -> SessionJob:
        return await self._enqueue_job(session_id, 'ITERATE', {}, 1)

    async def enqueue_auto_run(self, session_id: str, max_steps: int) -> SessionJob:
        return await self._enqueue_job(session_id, 'AUTO_RUN', {'max_steps': max_steps}, max_steps)

    def stop_active_job(self, session_id: str) -> SessionJob:
        self.get_session_state(session_id)
        job = self.repository.get_active_job(session_id)
        if job is None:
            raise KeyError('No active job')
        return self.repository.request_stop(session_id, job.job_id)

    async def _enqueue_job(self, session_id: str, job_type: str, payload: dict[str, Any], progress_total: int) -> SessionJob:
        runtime = self._get_runtime(session_id)
        async with runtime.lock:
            self._ensure_idle(runtime)
            job = self.repository.create_job(session_id, job_type, progress_total)
            runtime.task = asyncio.create_task(self._run_job(session_id, job.job_id, job_type, payload))
            runtime.task.add_done_callback(self._consume_task_exception)
            return self.repository.get_job(session_id, job.job_id)

    async def _run_job(self, session_id: str, job_id: str, job_type: str, payload: dict[str, Any]) -> None:
        runtime = self._get_runtime(session_id)
        async with runtime.lock:
            self.repository.mark_job_running(session_id, job_id)
            try:
                if job_type == 'START':
                    await runtime.engine.initialize_task(payload['user_goal'], payload['preserve_final_answer'])
                    self._persist_runtime(runtime)
                    self.repository.update_job_progress(session_id, job_id, 1, 1)
                    self.repository.mark_job_completed(session_id, job_id)
                elif job_type == 'ITERATE':
                    await runtime.engine.run_one_iteration()
                    self._persist_runtime(runtime)
                    self.repository.update_job_progress(session_id, job_id, 1, 1)
                    self.repository.mark_job_completed(session_id, job_id)
                elif job_type == 'AUTO_RUN':
                    await self._run_auto_job(runtime, session_id, job_id, payload['max_steps'])
                else:
                    raise ValueError(f'Unsupported job type: {job_type}')
            except Exception as exc:
                self.repository.mark_job_failed(session_id, job_id, str(exc))
                runtime.engine = self.engine_factory(self.repository.get_session_state(session_id))
                raise
            finally:
                runtime.task = None

    async def _run_auto_job(self, runtime: SessionRuntime, session_id: str, job_id: str, max_steps: int) -> None:
        for index in range(max_steps):
            job = self.repository.get_job(session_id, job_id)
            if job.stop_requested:
                self.repository.mark_job_stopped(session_id, job_id)
                return
            await runtime.engine.run_one_iteration()
            self._persist_runtime(runtime)
            self.repository.update_job_progress(session_id, job_id, index + 1, max_steps)
            if runtime.engine.global_status == 'CONVERGED':
                self.repository.mark_job_completed(session_id, job_id)
                return
        self.repository.mark_job_completed(session_id, job_id)

    async def _mutate_idle_session(self, session_id: str, mutator: Callable[[MacroEngine], Any]) -> SessionState:
        runtime = self._get_runtime(session_id)
        self._ensure_idle(runtime)
        async with runtime.lock:
            result = mutator(runtime.engine)
            if inspect.isawaitable(result):
                await result
            return self._persist_runtime(runtime)

    def _persist_runtime(self, runtime: SessionRuntime) -> SessionState:
        runtime.engine.updated_at = utc_now()
        state = runtime.engine.to_session_state(current_job=None)
        self.repository.save_session_state(state)
        return self.repository.get_session_state(runtime.engine.session_id)

    def _get_runtime(self, session_id: str) -> SessionRuntime:
        runtime = self._runtimes.get(session_id)
        if runtime is not None:
            return runtime
        state = self.repository.get_session_state(session_id)
        runtime = SessionRuntime(engine=self.engine_factory(state))
        self._runtimes[session_id] = runtime
        return runtime

    def _ensure_idle(self, runtime: SessionRuntime) -> None:
        if runtime.task is not None and not runtime.task.done():
            raise SessionBusyError('Session already has a running job.')


    @staticmethod
    def _consume_task_exception(task: asyncio.Task) -> None:
        try:
            task.exception()
        except asyncio.CancelledError:
            return

