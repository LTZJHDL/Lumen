"""Tests for MacroEngine core logic."""
import pytest
from app.engine.macro_engine import MacroEngine
from app.models.schemas import (
    TokenEmbedding, CoreEmbedding, DetailEmbedding, Commit, TaskFormatOutput,
)


def make_token(status="ACTIVE", is_reference=False, task_def="test task"):
    return TokenEmbedding(
        status=status,
        is_reference=is_reference,
        core=CoreEmbedding(task_definition=task_def, current_summary="summary"),
        detail=DetailEmbedding(
            full_task_description="details",
            commit_history=[Commit(author="test", action="INIT", summary="init", diff_details="d")],
            current_result="result",
        ),
    )


class TestStructuralConvergence:
    def test_no_tokens_not_converged(self):
        engine = MacroEngine()
        assert engine._check_structural_convergence() is False

    def test_all_cached_converged(self):
        engine = MacroEngine()
        t = make_token(status="CACHED")
        engine.tokens[t.token_id] = t
        assert engine._check_structural_convergence() is True

    def test_mixed_status_not_converged(self):
        engine = MacroEngine()
        t1 = make_token(status="CACHED")
        t2 = make_token(status="ACTIVE")
        engine.tokens[t1.token_id] = t1
        engine.tokens[t2.token_id] = t2
        assert engine._check_structural_convergence() is False

    def test_only_reference_tokens_not_converged(self):
        engine = MacroEngine()
        t = make_token(status="CACHED", is_reference=True)
        engine.tokens[t.token_id] = t
        assert engine._check_structural_convergence() is False

    def test_reference_tokens_ignored_in_convergence(self):
        engine = MacroEngine()
        ref = make_token(status="CACHED", is_reference=True)
        work = make_token(status="CACHED", is_reference=False)
        engine.tokens[ref.token_id] = ref
        engine.tokens[work.token_id] = work
        assert engine._check_structural_convergence() is True


class TestAddManualTask:
    def test_creates_active_token(self):
        engine = MacroEngine()
        fmt = TaskFormatOutput(core_task_definition="manual task", detail_task_description="details")
        token = engine.add_manual_task(fmt)
        assert token.status == "ACTIVE"
        assert token.is_reference is False
        assert token.core.task_definition == "manual task"
        assert token.token_id in engine.tokens

    def test_transitions_converged_to_running(self):
        engine = MacroEngine()
        engine.global_status = "CONVERGED"
        fmt = TaskFormatOutput(core_task_definition="task", detail_task_description="d")
        engine.add_manual_task(fmt)
        assert engine.global_status == "RUNNING"

    def test_does_not_change_running_status(self):
        engine = MacroEngine()
        engine.global_status = "RUNNING"
        fmt = TaskFormatOutput(core_task_definition="task", detail_task_description="d")
        engine.add_manual_task(fmt)
        assert engine.global_status == "RUNNING"


class TestAddReferenceToken:
    def test_creates_reference_token(self):
        engine = MacroEngine()
        token = engine.add_reference_token("test ref", "some content")
        assert token.is_reference is True
        assert token.status == "CACHED"
        assert token.core.task_definition == "test ref"
        assert token.detail.current_result == "some content"
        assert token.token_id in engine.tokens

    def test_long_content_truncated_in_summary(self):
        engine = MacroEngine()
        content = "x" * 200
        token = engine.add_reference_token("ref", content)
        assert len(token.core.current_summary) < len(content)


class TestRunOneIteration:
    @pytest.mark.asyncio
    async def test_idle_returns_false(self):
        engine = MacroEngine()
        engine.global_status = "IDLE"
        result = await engine.run_one_iteration()
        assert result is False

    @pytest.mark.asyncio
    async def test_converged_returns_true(self):
        engine = MacroEngine()
        engine.global_status = "CONVERGED"
        result = await engine.run_one_iteration()
        assert result is True

    @pytest.mark.asyncio
    async def test_initializing_returns_false(self):
        engine = MacroEngine()
        engine.global_status = "INITIALIZING"
        result = await engine.run_one_iteration()
        assert result is False
