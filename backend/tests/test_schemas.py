"""Tests for Pydantic schema serialization and validation."""
import pytest
from app.models.schemas import (
    Commit, CoreEmbedding, DetailEmbedding, TokenEmbedding,
    AttentionInsight, AttentionOutput, ControlRequest, FFNOutput,
    ClsReviewOutput, SynthesisOutput, TaskFormatOutput,
)


class TestCommit:
    def test_default_fields(self):
        c = Commit(author="test", action="INIT", summary="s", diff_details="d")
        assert c.commit_id  # UUID auto-generated
        assert c.timestamp   # datetime auto-generated
        assert c.author == "test"
        assert c.action == "INIT"

    def test_roundtrip(self):
        c = Commit(author="a", action="UPDATE", summary="s", diff_details="d")
        data = c.model_dump()
        c2 = Commit(**data)
        assert c2.commit_id == c.commit_id


class TestTokenEmbedding:
    def test_default_status(self):
        t = TokenEmbedding(
            core=CoreEmbedding(task_definition="test task"),
            detail=DetailEmbedding(full_task_description="details"),
        )
        assert t.status == "ACTIVE"
        assert t.is_reference is False
        assert t.token_id  # UUID auto-generated

    def test_reference_token(self):
        t = TokenEmbedding(
            status="CACHED",
            is_reference=True,
            core=CoreEmbedding(task_definition="ref"),
            detail=DetailEmbedding(full_task_description="ref details"),
        )
        assert t.is_reference is True
        assert t.status == "CACHED"

    def test_serialization_roundtrip(self):
        t = TokenEmbedding(
            core=CoreEmbedding(task_definition="task", current_summary="summary", recent_commits_summary=["a"]),
            detail=DetailEmbedding(full_task_description="desc", current_result="result"),
        )
        json_str = t.model_dump_json()
        t2 = TokenEmbedding.model_validate_json(json_str)
        assert t2.token_id == t.token_id
        assert t2.core.task_definition == "task"
        assert t2.detail.current_result == "result"


class TestSubagentOutputs:
    def test_attention_insight(self):
        ai = AttentionInsight(
            token_id="uuid-1", relevance_level="HIGH",
            reason="related", extracted_insight="data"
        )
        assert ai.relevance_level == "HIGH"

    def test_ffn_output_with_control_requests(self):
        cr = ControlRequest(type="SPLIT", details="too complex")
        ffn = FFNOutput(
            token_id="t1", reasoning_process="thought",
            new_result="result", is_completed=False,
            control_requests=[cr]
        )
        assert len(ffn.control_requests) == 1
        assert ffn.control_requests[0].type == "SPLIT"

    def test_cls_review_output(self):
        out = ClsReviewOutput(
            global_reasoning="all good",
            tokens_to_cache=["t1", "t2"],
            new_global_summary="progress"
        )
        assert len(out.tokens_to_cache) == 2

    def test_synthesis_output(self):
        out = SynthesisOutput(reasoning="combined", final_answer="answer")
        assert out.final_answer == "answer"

    def test_task_format_output(self):
        out = TaskFormatOutput(
            core_task_definition="do something",
            detail_task_description="in detail"
        )
        assert out.core_task_definition == "do something"
