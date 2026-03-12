"""Tests for schema serialization and validation."""
from pydantic import TypeAdapter

from app.models.schemas import (
    AttentionInsight,
    AttentionOutput,
    CherryPickRequest,
    ClsReviewOutput,
    Commit,
    CoreEmbedding,
    DetailEmbedding,
    FFNOutput,
    MergeRequest,
    MergeTaskDefinition,
    NeedMoreInfoRequest,
    RevertRequest,
    SessionJob,
    SessionSnapshot,
    SessionState,
    SessionSummary,
    SplitRequest,
    SplitSubtask,
    SynthesisOutput,
    TaskFormatOutput,
    TokenEmbedding,
)


class TestCommit:
    def test_default_fields(self):
        commit = Commit(author='test', action='INIT', summary='s', diff_details='d')
        assert commit.commit_id
        assert commit.timestamp
        assert commit.result_snapshot == ''
        assert commit.source_commit_id is None

    def test_roundtrip(self):
        commit = Commit(
            author='a',
            action='CHERRY_PICK',
            summary='pick',
            diff_details='copied',
            result_snapshot='result',
            source_token_id='token-a',
            source_commit_id='commit-a',
        )
        cloned = Commit(**commit.model_dump())
        assert cloned.source_commit_id == 'commit-a'
        assert cloned.result_snapshot == 'result'


class TestTokenEmbedding:
    def test_default_status(self):
        token = TokenEmbedding(
            core=CoreEmbedding(task_definition='task'),
            detail=DetailEmbedding(full_task_description='details'),
        )
        assert token.status == 'ACTIVE'
        assert token.token_id

    def test_archived_status_roundtrip(self):
        token = TokenEmbedding(
            status='ARCHIVED',
            core=CoreEmbedding(task_definition='task', current_summary='archived'),
            detail=DetailEmbedding(full_task_description='details', current_result='result'),
        )
        parsed = TokenEmbedding.model_validate_json(token.model_dump_json())
        assert parsed.status == 'ARCHIVED'


class TestControlRequests:
    def test_split_request_parses(self):
        adapter = TypeAdapter(SplitRequest)
        request = adapter.validate_python(
            {
                'type': 'SPLIT',
                'target_token_id': 't1',
                'reason': 'too large',
                'subtasks': [
                    {
                        'core_task_definition': 'Part A',
                        'detail_task_description': 'Do part A',
                    }
                ],
            }
        )
        assert request.subtasks[0].core_task_definition == 'Part A'

    def test_other_request_models(self):
        merge = MergeRequest(
            type='MERGE',
            source_token_ids=['a', 'b'],
            reason='duplicate',
            merged_task=MergeTaskDefinition(
                core_task_definition='Merged',
                detail_task_description='Combine a and b',
            ),
        )
        revert = RevertRequest(
            type='REVERT',
            target_token_id='target',
            target_commit_id='commit-1',
            reason='rollback',
        )
        cherry_pick = CherryPickRequest(
            type='CHERRY_PICK',
            source_token_id='src',
            source_commit_id='commit-2',
            target_token_id='dst',
            reason='reuse result',
        )
        need_info = NeedMoreInfoRequest(
            type='NEED_MORE_INFO',
            target_token_id='t3',
            reason='blocked',
            missing_info='Need external API schema',
        )
        assert merge.source_token_ids == ['a', 'b']
        assert revert.target_commit_id == 'commit-1'
        assert cherry_pick.source_token_id == 'src'
        assert need_info.missing_info.startswith('Need')


class TestSubagentOutputs:
    def test_attention_output(self):
        insight = AttentionInsight(
            token_id='uuid-1',
            relevance_level='HIGH',
            reason='related',
            extracted_insight='data',
        )
        output = AttentionOutput(query_token_id='query', top_k_related_tokens=[insight])
        assert output.top_k_related_tokens[0].token_id == 'uuid-1'

    def test_ffn_output_with_structured_requests(self):
        request = SplitRequest(
            type='SPLIT',
            target_token_id='t1',
            reason='too complex',
            subtasks=[SplitSubtask(core_task_definition='sub', detail_task_description='detail')],
        )
        output = FFNOutput(
            token_id='t1',
            reasoning_process='thought',
            new_result='result',
            is_completed=False,
            control_requests=[request],
        )
        assert output.control_requests[0].type == 'SPLIT'

    def test_cls_review_output(self):
        review = ClsReviewOutput(
            global_reasoning='all good',
            tokens_to_cache=['t1'],
            new_global_summary='progress',
            operations_to_apply=[
                RevertRequest(
                    type='REVERT',
                    target_token_id='t1',
                    target_commit_id='c1',
                    reason='rollback',
                )
            ],
        )
        assert review.operations_to_apply[0].type == 'REVERT'

    def test_synthesis_output_and_task_format(self):
        synthesis = SynthesisOutput(reasoning='combined', final_answer='answer')
        formatted = TaskFormatOutput(
            core_task_definition='do something',
            detail_task_description='in detail',
        )
        assert synthesis.final_answer == 'answer'
        assert formatted.core_task_definition == 'do something'


class TestSessionModels:
    def test_session_state_and_summary(self):
        state = SessionState(
            session_id='session-1',
            title='Demo',
            iteration=2,
            global_status='RUNNING',
            global_goal='Goal',
            final_answer=None,
            top_k=3,
            tokens={},
            created_at='2026-03-12T00:00:00Z',
            updated_at='2026-03-12T00:00:00Z',
        )
        summary = SessionSummary(**state.model_dump(exclude={'tokens'}))
        assert summary.session_id == 'session-1'
        assert summary.global_status == 'RUNNING'

    def test_job_and_snapshot(self):
        job = SessionJob(
            job_id='job-1',
            session_id='session-1',
            job_type='AUTO_RUN',
            status='QUEUED',
        )
        snapshot = SessionSnapshot(
            snapshot_id='snap-1',
            session_id='session-1',
            iteration=4,
            global_status='CONVERGED',
            final_answer='done',
            created_at='2026-03-12T00:00:00Z',
        )
        assert job.status == 'QUEUED'
        assert snapshot.global_status == 'CONVERGED'
