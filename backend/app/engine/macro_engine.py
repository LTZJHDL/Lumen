import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional

from app.engine.operation_executor import (
    active_work_tokens,
    append_commit,
    apply_cherry_pick,
    apply_merge,
    apply_revert,
    apply_split,
    create_reference_token,
    create_work_token,
    make_commit,
    update_token_result,
)
from app.models.control_requests import CherryPickRequest, MergeRequest, NeedMoreInfoRequest, RevertRequest, SplitRequest
from app.models.engine_types import ControlRequest, SessionJob, SessionState, TaskFormatOutput, TokenEmbedding
from app.subagents.attention_agent import attention_subagent
from app.subagents.cls_agent import cls_init_subagent
from app.subagents.cls_review_agent import cls_review_subagent
from app.subagents.ffn_agent import ffn_subagent
from app.subagents.synthesis_agent import synthesis_subagent


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MacroEngine:
    def __init__(
        self,
        *,
        session_id: str = '',
        title: str = 'Session',
        created_at: Optional[str] = None,
        updated_at: Optional[str] = None,
        tokens: Optional[Dict[str, TokenEmbedding]] = None,
        iteration: int = 0,
        global_status: str = 'IDLE',
        final_answer: Optional[str] = None,
        global_goal: str = '',
        top_k: int = 3,
    ):
        self.session_id = session_id
        self.title = title
        self.created_at = created_at or _utc_now()
        self.updated_at = updated_at or self.created_at
        self.tokens = tokens or {}
        self.iteration = iteration
        self.global_status = global_status
        self.final_answer = final_answer
        self.global_goal = global_goal
        self.top_k = top_k
        self.history_snapshots = []

    @classmethod
    def from_session_state(cls, state: SessionState) -> 'MacroEngine':
        return cls(
            session_id=state.session_id,
            title=state.title,
            created_at=state.created_at,
            updated_at=state.updated_at,
            tokens=state.tokens,
            iteration=state.iteration,
            global_status=state.global_status,
            final_answer=state.final_answer,
            global_goal=state.global_goal,
            top_k=state.top_k,
        )

    def to_session_state(self, *, current_job: Optional[SessionJob] = None) -> SessionState:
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

    async def initialize_task(self, user_goal: str, preserve_final_answer: bool = True) -> None:
        if preserve_final_answer and self.final_answer:
            title = f'Previous Answer (Iter {self.iteration})'
            reference = create_reference_token(title=title, content=self.final_answer)
            self.tokens[reference.token_id] = reference
        self.global_status = 'INITIALIZING'
        self.global_goal = user_goal
        existing_tokens = list(self.tokens.values()) if self.tokens else None
        new_tokens = await cls_init_subagent(user_goal, existing_tokens)
        for token in new_tokens:
            self.tokens[token.token_id] = token
        self.global_status = 'RUNNING'
        self.final_answer = None

    def add_reference_token(self, title: str, content: str) -> TokenEmbedding:
        token = create_reference_token(title=title, content=content)
        self.tokens[token.token_id] = token
        return token

    def delete_reference_token(self, token_id: str) -> None:
        token = self.tokens.get(token_id)
        if token is None:
            raise ValueError('Token not found.')
        if not token.is_reference:
            raise ValueError('Only reference tokens can be deleted via this operation.')
        del self.tokens[token_id]

    def add_manual_task(self, formatted_task: TaskFormatOutput) -> TokenEmbedding:
        token = create_work_token(
            task_definition=formatted_task.core_task_definition,
            detail_description=formatted_task.detail_task_description,
            parent_id=None,
            author='user',
            summary=f'Manual task: {formatted_task.core_task_definition}',
            diff_details=formatted_task.detail_task_description,
            current_result='',
        )
        self.tokens[token.token_id] = token
        if self.global_status == 'CONVERGED':
            self.global_status = 'RUNNING'
        return token

    def reset(self) -> None:
        self.tokens.clear()
        self.iteration = 0
        self.global_status = 'IDLE'
        self.final_answer = None
        self.global_goal = ''

    async def run_one_iteration(self) -> bool:
        if self.global_status == 'CONVERGED':
            return True
        if self.global_status != 'RUNNING':
            return False
        active_tokens = [token for token in active_work_tokens(self.tokens.values()) if token.status == 'ACTIVE']
        if not active_tokens:
            return await self._finalize_if_converged()
        next_iteration = self.iteration + 1
        attention_tasks = [attention_subagent(token, list(self.tokens.values()), top_k=self.top_k) for token in active_tokens]
        attention_results = await asyncio.gather(*attention_tasks)
        attention_map = {result.query_token_id: result for result in attention_results if result}
        ffn_tasks = [ffn_subagent(token, attention_map.get(token.token_id)) for token in active_tokens]
        ffn_outputs = await asyncio.gather(*ffn_tasks)
        self.iteration = next_iteration
        all_control_requests: List[ControlRequest] = []
        for output in ffn_outputs:
            token = self.tokens[output.token_id]
            update_token_result(token, output.new_result)
            new_commit = make_commit(
                author='ffn_subagent',
                action='UPDATE',
                summary=f'Iteration {self.iteration} Update',
                diff_details=output.reasoning_process,
                result_snapshot=output.new_result,
            )
            append_commit(token, new_commit)
            all_control_requests.extend(output.control_requests)
            if output.is_completed:
                token.status = 'VERIFYING'
        review_result = await cls_review_subagent(
            list(self.tokens.values()),
            all_control_requests,
            global_goal=self.global_goal,
        )
        self._apply_review_result(review_result.tokens_to_cache, review_result.operations_to_apply)
        for token_id, token in self.tokens.items():
            if token.status == 'VERIFYING' and token_id not in review_result.tokens_to_cache:
                token.status = 'ACTIVE'
        return await self._finalize_if_converged()

    async def run_auto_iterations(self, max_iterations: int = 5, should_stop=None, progress_callback=None) -> bool:
        for index in range(max_iterations):
            if should_stop and should_stop():
                return False
            is_converged = await self.run_one_iteration()
            if progress_callback:
                progress_callback(index + 1, max_iterations)
            if is_converged:
                return True
        return False

    async def _finalize_if_converged(self) -> bool:
        if not self._check_structural_convergence():
            return False
        synthesis_result = await synthesis_subagent(self.global_goal, list(self.tokens.values()))
        self.global_status = 'CONVERGED'
        self.final_answer = synthesis_result.final_answer
        return True

    def _apply_review_result(self, tokens_to_cache: List[str], operations: List[ControlRequest]) -> None:
        for token_id in tokens_to_cache:
            token = self.tokens.get(token_id)
            if token is None or token.status == 'CACHED':
                continue
            token.status = 'CACHED'
            done_commit = make_commit(
                author='cls_review_agent',
                action='MARK_DONE',
                summary=f'Token cached after iteration {self.iteration}',
                diff_details='CLS review approved this result as complete.',
                result_snapshot=token.detail.current_result,
            )
            append_commit(token, done_commit)
        for operation in operations:
            self._apply_operation(operation)

    def _apply_operation(self, operation: ControlRequest) -> None:
        if isinstance(operation, SplitRequest):
            apply_split(self.tokens, operation)
            return
        if isinstance(operation, MergeRequest):
            apply_merge(self.tokens, operation)
            return
        if isinstance(operation, RevertRequest):
            apply_revert(self.tokens, operation)
            return
        if isinstance(operation, CherryPickRequest):
            apply_cherry_pick(self.tokens, operation)
            return
        if isinstance(operation, NeedMoreInfoRequest):
            return
        raise ValueError(f'Unsupported operation type: {type(operation)!r}')

    def _check_structural_convergence(self) -> bool:
        work_tokens = active_work_tokens(self.tokens.values())
        if not work_tokens:
            return False
        return all(token.status == 'CACHED' for token in work_tokens)

