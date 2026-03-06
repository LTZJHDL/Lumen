import asyncio
import copy
from typing import List, Dict, Optional
from app.models.schemas import TokenEmbedding, CoreEmbedding, DetailEmbedding, Commit, ControlRequest, TaskFormatOutput
from app.subagents.cls_agent import cls_init_subagent
from app.subagents.attention_agent import attention_subagent
from app.subagents.ffn_agent import ffn_subagent
from app.subagents.cls_review_agent import cls_review_subagent
from app.subagents.synthesis_agent import synthesis_subagent

class MacroEngine:
    def __init__(self):
        self.tokens: Dict[str, TokenEmbedding] = {}
        self.iteration: int = 0
        self.global_status: str = "IDLE"
        self.history_snapshots = [] # purely for visualization
        self.final_answer: Optional[str] = None
        self.global_goal: str = ""
        self.top_k: int = 3  # Sparse attention top-k parameter

    async def initialize_task(self, user_goal: str, preserve_final_answer: bool = True):
        """
        Dynamically initializes tasks. If tokens already exist, it acts as a delta initialization,
        allowing the system to spawn new tasks based on the new/updated user goal.
        If preserve_final_answer is True and there's an existing final_answer, it is saved
        as a reference token before re-initialization.
        """
        # Preserve old final answer as a reference token if applicable
        if preserve_final_answer and self.final_answer:
            title = f"Previous Answer (Iter {self.iteration})"
            self.add_reference_token(title, self.final_answer)

        self.global_status = "INITIALIZING"
        self.global_goal = user_goal

        existing_tokens = list(self.tokens.values()) if self.tokens else None
        new_tokens = await cls_init_subagent(user_goal, existing_tokens)

        for t in new_tokens:
            self.tokens[t.token_id] = t

        self.global_status = "RUNNING"
        self.final_answer = None  # Reset final answer after re-initializing
        self._snapshot()

    def add_reference_token(self, title: str, content: str) -> TokenEmbedding:
        """
        Creates a reference token (status=CACHED, is_reference=True) with the given title and content.
        Reference tokens provide context to attention but do not participate in FFN processing.
        """
        init_commit = Commit(
            author="user",
            action="INIT",
            summary=f"Reference: {title}",
            diff_details="Reference document added. Full content available in current_result."
        )
        token = TokenEmbedding(
            status="CACHED",
            is_reference=True,
            core=CoreEmbedding(
                task_definition=title,
                current_summary=content[:100] + "..." if len(content) > 100 else content,
            ),
            detail=DetailEmbedding(
                full_task_description=title,
                commit_history=[init_commit],
                current_result=content,
            ),
        )
        self.tokens[token.token_id] = token
        return token

    def _check_structural_convergence(self) -> bool:
        """All work tokens are CACHED → converged. No work tokens → False."""
        work_tokens = [t for t in self.tokens.values() if not t.is_reference]
        if not work_tokens:
            return False
        return all(t.status == "CACHED" for t in work_tokens)

    def add_manual_task(self, formatted_task: TaskFormatOutput) -> TokenEmbedding:
        """
        Creates a new ACTIVE work token from a formatted task.
        If the engine is CONVERGED, transitions back to RUNNING.
        """
        init_commit = Commit(
            author="user",
            action="INIT",
            summary=f"Manual task: {formatted_task.core_task_definition}",
            diff_details=formatted_task.detail_task_description
        )
        token = TokenEmbedding(
            status="ACTIVE",
            is_reference=False,
            core=CoreEmbedding(
                task_definition=formatted_task.core_task_definition,
                current_summary="Pending — manually added task",
            ),
            detail=DetailEmbedding(
                full_task_description=formatted_task.detail_task_description,
                commit_history=[init_commit],
                current_result="",
            ),
        )
        self.tokens[token.token_id] = token

        # If engine was converged, transition back to RUNNING
        if self.global_status == "CONVERGED":
            self.global_status = "RUNNING"

        return token

    async def run_one_iteration(self) -> bool:
        """
        Runs exactly one iteration of Attention -> FFN -> CLS Review.
        Returns `True` if converged, `False` otherwise.
        Convergence is structural: all work tokens must be CACHED.
        When converged, the Synthesis Agent produces the final answer.
        """
        if self.global_status == "CONVERGED":
            return True
        if self.global_status != "RUNNING":
            return False

        active_tokens = [t for t in self.tokens.values() if t.status == "ACTIVE"]

        if not active_tokens:
            # No active tokens — check structural convergence
            if self._check_structural_convergence():
                synthesis_result = await synthesis_subagent(self.global_goal, list(self.tokens.values()))
                self.global_status = "CONVERGED"
                self.final_answer = synthesis_result.final_answer
                self._snapshot()
                return True
            # Not converged (only ref tokens, or VERIFYING/FAILED tokens remain) — nothing to do
            return False

        next_iteration = self.iteration + 1

        # Phase 1: Attention (Parallel for all active tokens — may raise)
        attention_tasks = [attention_subagent(t, list(self.tokens.values()), top_k=self.top_k) for t in active_tokens]
        attention_results = await asyncio.gather(*attention_tasks)

        # Map token_id to AttentionOutput
        attention_map = {res.query_token_id: res for res in attention_results if res}

        # Phase 2: FFN (Parallel — may raise)
        ffn_tasks = []
        for t in active_tokens:
            insight = attention_map.get(t.token_id)
            ffn_tasks.append(ffn_subagent(t, insight))

        ffn_outputs = await asyncio.gather(*ffn_tasks)

        # Attention + FFN both succeeded — now safe to commit the iteration
        self.iteration = next_iteration

        all_control_requests: List[ControlRequest] = []

        # Update tokens with FFN results
        for ffn_out in ffn_outputs:
            token = self.tokens[ffn_out.token_id]

            # Create a Commit
            new_commit = Commit(
                author="ffn_subagent",
                action="UPDATE",
                summary=f"Iteration {self.iteration} Update",
                diff_details=ffn_out.reasoning_process
            )

            token.detail.commit_history.append(new_commit)
            token.detail.current_result = ffn_out.new_result
            token.core.current_summary = ffn_out.new_result[:100] + "..." # basic summary
            token.core.recent_commits_summary.append(new_commit.summary)
            if len(token.core.recent_commits_summary) > 5:
                token.core.recent_commits_summary.pop(0)

            all_control_requests.extend(ffn_out.control_requests)

            # The token asks to be completed, but only CLS review can finalize it to CACHED
            if ffn_out.is_completed:
                token.status = "VERIFYING"

        # Phase 3: CLS Review — token lifecycle management only
        review_result = await cls_review_subagent(
            list(self.tokens.values()),
            all_control_requests,
            global_goal=self.global_goal
        )

        # Enact CLS Decisions
        for t_id in review_result.tokens_to_cache:
            if t_id in self.tokens:
                self.tokens[t_id].status = "CACHED"

        # NOTE: SPLIT/MERGE control requests are logged in review_result.global_reasoning
        # but not yet executed by the engine. Future implementation needed.

        # Revert VERIFYING tokens not approved by CLS back to ACTIVE
        for t_id, token in self.tokens.items():
            if token.status == "VERIFYING" and t_id not in review_result.tokens_to_cache:
                token.status = "ACTIVE"

        # Structural convergence check after CLS Review
        if self._check_structural_convergence():
            synthesis_result = await synthesis_subagent(self.global_goal, list(self.tokens.values()))
            self.global_status = "CONVERGED"
            self.final_answer = synthesis_result.final_answer

        self._snapshot()
        return self.global_status == "CONVERGED"

    async def run_auto_iterations(self, max_iterations: int = 5) -> bool:
        """
        Automatically runs up to `max_iterations` or until convergence.
        Returns True if it converged, False if it hit the limit.
        """
        for _ in range(max_iterations):
            is_converged = await self.run_one_iteration()
            if is_converged:
                return True
        return False

    def _snapshot(self):
        # Store a copy of current state for the frontend to query history
        self.history_snapshots.append({
            "iteration": self.iteration,
            "status": self.global_status,
            "tokens": copy.deepcopy(list(self.tokens.values())),
            "final_answer": self.final_answer
        })
