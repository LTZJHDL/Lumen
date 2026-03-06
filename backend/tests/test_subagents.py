"""Tests for subagent JSON parsing with mocked LLM responses."""
import pytest
import json
from unittest.mock import AsyncMock, patch

from app.models.schemas import TokenEmbedding, CoreEmbedding, DetailEmbedding, Commit, AttentionOutput


def make_token(token_id="test-uuid", task_def="test task", status="ACTIVE"):
    return TokenEmbedding(
        token_id=token_id,
        status=status,
        core=CoreEmbedding(task_definition=task_def, current_summary="summary"),
        detail=DetailEmbedding(
            full_task_description="details",
            commit_history=[Commit(author="test", action="INIT", summary="init", diff_details="d")],
            current_result="some result",
        ),
    )


class TestAttentionAgent:
    @pytest.mark.asyncio
    @patch("app.subagents.attention_agent.call_llm")
    async def test_sparse_filter_object_format(self, mock_llm: AsyncMock):
        from app.subagents.attention_agent import attention_subagent
        t1 = make_token(token_id="query")
        t2 = make_token(token_id="candidate-1", task_def="related task")

        # Sparse returns object format, detail returns object format
        mock_llm.side_effect = [
            json.dumps({"filtered_ids": ["candidate-1"]}),
            json.dumps({"insights": [{"token_id": "candidate-1", "relevance_level": "HIGH", "reason": "r", "extracted_insight": "i"}]}),
        ]

        result = await attention_subagent(t1, [t1, t2], top_k=3)
        assert isinstance(result, AttentionOutput)
        assert result.query_token_id == "query"
        assert len(result.top_k_related_tokens) == 1

    @pytest.mark.asyncio
    @patch("app.subagents.attention_agent.call_llm")
    async def test_sparse_filter_array_format(self, mock_llm: AsyncMock):
        """Backwards compatibility: sparse returns a plain array."""
        from app.subagents.attention_agent import attention_subagent
        t1 = make_token(token_id="query")
        t2 = make_token(token_id="c1")

        mock_llm.side_effect = [
            json.dumps(["c1"]),  # old array format
            json.dumps({"insights": [{"token_id": "c1", "relevance_level": "MEDIUM", "reason": "r", "extracted_insight": "i"}]}),
        ]

        result = await attention_subagent(t1, [t1, t2])
        assert len(result.top_k_related_tokens) == 1

    @pytest.mark.asyncio
    @patch("app.subagents.attention_agent.call_llm")
    async def test_no_candidates(self, mock_llm: AsyncMock):
        from app.subagents.attention_agent import attention_subagent
        t1 = make_token(token_id="only")
        result = await attention_subagent(t1, [t1])
        assert result.top_k_related_tokens == []
        mock_llm.assert_not_called()

    @pytest.mark.asyncio
    @patch("app.subagents.attention_agent.call_llm")
    async def test_malformed_sparse_response(self, mock_llm: AsyncMock):
        from app.subagents.attention_agent import attention_subagent
        t1 = make_token(token_id="q")
        t2 = make_token(token_id="c")

        mock_llm.side_effect = [
            "not valid json{{{",  # malformed sparse
            json.dumps({"insights": []}),
        ]

        # Should fallback to keeping all candidates
        result = await attention_subagent(t1, [t1, t2])
        assert isinstance(result, AttentionOutput)


class TestCLSInitAgent:
    @pytest.mark.asyncio
    @patch("app.subagents.cls_agent.call_llm")
    async def test_parses_subtasks(self, mock_llm: AsyncMock):
        from app.subagents.cls_agent import cls_init_subagent
        mock_llm.return_value = json.dumps({
            "global_analysis": "Broken down into 2 tasks",
            "subtasks": [
                {"core_task_definition": "Task A", "detail_task_description": "Do A"},
                {"core_task_definition": "Task B", "detail_task_description": "Do B"},
            ]
        })
        tokens = await cls_init_subagent("build a website")
        assert len(tokens) == 2
        assert tokens[0].core.task_definition == "Task A"

    @pytest.mark.asyncio
    @patch("app.subagents.cls_agent.call_llm")
    async def test_malformed_json_returns_empty(self, mock_llm: AsyncMock):
        from app.subagents.cls_agent import cls_init_subagent
        mock_llm.return_value = "this is not json"
        tokens = await cls_init_subagent("goal")
        assert tokens == []


class TestFFNAgent:
    @pytest.mark.asyncio
    @patch("app.subagents.ffn_agent.call_llm")
    async def test_parses_output(self, mock_llm: AsyncMock):
        from app.subagents.ffn_agent import ffn_subagent
        token = make_token(token_id="t1")
        attention = AttentionOutput(query_token_id="t1", top_k_related_tokens=[])

        mock_llm.return_value = json.dumps({
            "token_id": "t1",
            "reasoning_process": "I thought about it",
            "new_result": "The answer is 42",
            "is_completed": True,
            "control_requests": []
        })

        result = await ffn_subagent(token, attention)
        assert result.token_id == "t1"
        assert result.is_completed is True
        assert result.new_result == "The answer is 42"

    @pytest.mark.asyncio
    @patch("app.subagents.ffn_agent.call_llm")
    async def test_malformed_returns_fallback(self, mock_llm: AsyncMock):
        from app.subagents.ffn_agent import ffn_subagent
        token = make_token(token_id="t1")
        attention = AttentionOutput(query_token_id="t1", top_k_related_tokens=[])
        mock_llm.return_value = "broken json"
        result = await ffn_subagent(token, attention)
        assert result.is_completed is False
        assert result.token_id == "t1"


class TestCLSReviewAgent:
    @pytest.mark.asyncio
    @patch("app.subagents.cls_review_agent.call_llm")
    async def test_parses_review(self, mock_llm: AsyncMock):
        from app.subagents.cls_review_agent import cls_review_subagent
        mock_llm.return_value = json.dumps({
            "global_reasoning": "Everything looks good",
            "tokens_to_cache": ["t1"],
            "new_global_summary": "Progress made"
        })
        result = await cls_review_subagent([], [], global_goal="test goal")
        assert result.tokens_to_cache == ["t1"]
        assert "good" in result.global_reasoning

    @pytest.mark.asyncio
    @patch("app.subagents.cls_review_agent.call_llm")
    async def test_malformed_returns_empty_cache(self, mock_llm: AsyncMock):
        from app.subagents.cls_review_agent import cls_review_subagent
        mock_llm.return_value = "not json"
        result = await cls_review_subagent([], [])
        assert result.tokens_to_cache == []


class TestSynthesisAgent:
    @pytest.mark.asyncio
    @patch("app.subagents.synthesis_agent.call_llm")
    async def test_parses_synthesis(self, mock_llm: AsyncMock):
        from app.subagents.synthesis_agent import synthesis_subagent
        mock_llm.return_value = json.dumps({
            "reasoning": "Combined results",
            "final_answer": "The comprehensive answer"
        })
        result = await synthesis_subagent("goal", [])
        assert result.final_answer == "The comprehensive answer"

    @pytest.mark.asyncio
    @patch("app.subagents.synthesis_agent.call_llm")
    async def test_malformed_returns_fallback(self, mock_llm: AsyncMock):
        from app.subagents.synthesis_agent import synthesis_subagent
        mock_llm.return_value = "broken"
        token = make_token()
        result = await synthesis_subagent("goal", [token])
        assert "test task" in result.final_answer  # fallback concatenation


class TestTaskFormatAgent:
    @pytest.mark.asyncio
    @patch("app.subagents.task_format_agent.call_llm")
    async def test_parses_formatted_task(self, mock_llm: AsyncMock):
        from app.subagents.task_format_agent import task_format_subagent
        mock_llm.return_value = json.dumps({
            "core_task_definition": "Formatted task",
            "detail_task_description": "Detailed description"
        })
        result = await task_format_subagent("rough input")
        assert result.core_task_definition == "Formatted task"

    @pytest.mark.asyncio
    @patch("app.subagents.task_format_agent.call_llm")
    async def test_malformed_uses_raw_input(self, mock_llm: AsyncMock):
        from app.subagents.task_format_agent import task_format_subagent
        mock_llm.return_value = "not json"
        result = await task_format_subagent("my raw task")
        assert result.core_task_definition == "my raw task"
