"""Tests for subagent JSON parsing with mocked LLM responses."""
import json
from unittest.mock import AsyncMock, patch

import pytest

from app.models.schemas import AttentionOutput, Commit, CoreEmbedding, DetailEmbedding, TokenEmbedding


def make_token(token_id='test-uuid', task_def='test task', status='ACTIVE'):
    return TokenEmbedding(
        token_id=token_id,
        status=status,
        core=CoreEmbedding(task_definition=task_def, current_summary='summary'),
        detail=DetailEmbedding(
            full_task_description='details',
            commit_history=[Commit(author='test', action='INIT', summary='init', diff_details='d', result_snapshot='some result')],
            current_result='some result',
        ),
    )


class TestAttentionAgent:
    @pytest.mark.asyncio
    @patch('app.subagents.attention_agent.call_llm')
    async def test_sparse_filter_object_format(self, mock_llm: AsyncMock):
        from app.subagents.attention_agent import attention_subagent

        query = make_token(token_id='query')
        candidate = make_token(token_id='candidate-1', task_def='related task')
        mock_llm.side_effect = [
            json.dumps({'filtered_ids': ['candidate-1']}),
            json.dumps({'insights': [{'token_id': 'candidate-1', 'relevance_level': 'HIGH', 'reason': 'r', 'extracted_insight': 'i'}]}),
        ]

        result = await attention_subagent(query, [query, candidate], top_k=3)
        assert isinstance(result, AttentionOutput)
        assert result.query_token_id == 'query'
        assert len(result.top_k_related_tokens) == 1


class TestCLSInitAgent:
    @pytest.mark.asyncio
    @patch('app.subagents.cls_agent.call_llm')
    async def test_parses_subtasks(self, mock_llm: AsyncMock):
        from app.subagents.cls_agent import cls_init_subagent

        mock_llm.return_value = json.dumps(
            {
                'global_analysis': 'Broken down into 2 tasks',
                'subtasks': [
                    {'core_task_definition': 'Task A', 'detail_task_description': 'Do A'},
                    {'core_task_definition': 'Task B', 'detail_task_description': 'Do B'},
                ],
            }
        )
        tokens = await cls_init_subagent('build a website')
        assert len(tokens) == 2
        assert tokens[0].core.task_definition == 'Task A'


class TestFFNAgent:
    @pytest.mark.asyncio
    @patch('app.subagents.ffn_agent.call_llm')
    async def test_parses_structured_requests(self, mock_llm: AsyncMock):
        from app.subagents.ffn_agent import ffn_subagent

        token = make_token(token_id='t1')
        attention = AttentionOutput(query_token_id='t1', top_k_related_tokens=[])
        mock_llm.return_value = json.dumps(
            {
                'token_id': 't1',
                'reasoning_process': 'I thought about it',
                'new_result': 'The answer is 42',
                'is_completed': False,
                'control_requests': [
                    {
                        'type': 'SPLIT',
                        'target_token_id': 't1',
                        'reason': 'too broad',
                        'subtasks': [
                            {'core_task_definition': 'Part A', 'detail_task_description': 'Do part A'},
                            {'core_task_definition': 'Part B', 'detail_task_description': 'Do part B'},
                        ],
                    },
                    {
                        'type': 'CHERRY_PICK',
                        'source_token_id': 't2',
                        'source_commit_id': 'c2',
                        'target_token_id': 't1',
                        'reason': 'reuse source result',
                    },
                ],
            }
        )

        result = await ffn_subagent(token, attention)
        assert result.token_id == 't1'
        assert result.control_requests[0].type == 'SPLIT'
        assert result.control_requests[1].type == 'CHERRY_PICK'

    @pytest.mark.asyncio
    @patch('app.subagents.ffn_agent.call_llm')
    async def test_malformed_returns_fallback(self, mock_llm: AsyncMock):
        from app.subagents.ffn_agent import ffn_subagent

        token = make_token(token_id='t1')
        attention = AttentionOutput(query_token_id='t1', top_k_related_tokens=[])
        mock_llm.return_value = 'broken json'
        result = await ffn_subagent(token, attention)
        assert result.is_completed is False
        assert result.token_id == 't1'


class TestCLSReviewAgent:
    @pytest.mark.asyncio
    @patch('app.subagents.cls_review_agent.call_llm')
    async def test_parses_review_with_operations(self, mock_llm: AsyncMock):
        from app.subagents.cls_review_agent import cls_review_subagent

        mock_llm.return_value = json.dumps(
            {
                'global_reasoning': 'Everything looks good',
                'tokens_to_cache': ['t1'],
                'new_global_summary': 'Progress made',
                'operations_to_apply': [
                    {
                        'type': 'MERGE',
                        'source_token_ids': ['t1', 't2'],
                        'reason': 'duplicate work',
                        'merged_task': {
                            'core_task_definition': 'Merged task',
                            'detail_task_description': 'Combine outputs',
                        },
                    }
                ],
            }
        )
        result = await cls_review_subagent([], [], global_goal='test goal')
        assert result.tokens_to_cache == ['t1']
        assert result.operations_to_apply[0].type == 'MERGE'


class TestSynthesisAgent:
    @pytest.mark.asyncio
    @patch('app.subagents.synthesis_agent.call_llm')
    async def test_parses_synthesis(self, mock_llm: AsyncMock):
        from app.subagents.synthesis_agent import synthesis_subagent

        mock_llm.return_value = json.dumps({'reasoning': 'Combined results', 'final_answer': 'The comprehensive answer'})
        result = await synthesis_subagent('goal', [])
        assert result.final_answer == 'The comprehensive answer'


class TestTaskFormatAgent:
    @pytest.mark.asyncio
    @patch('app.subagents.task_format_agent.call_llm')
    async def test_parses_formatted_task(self, mock_llm: AsyncMock):
        from app.subagents.task_format_agent import task_format_subagent

        mock_llm.return_value = json.dumps({'core_task_definition': 'Formatted task', 'detail_task_description': 'Detailed description'})
        result = await task_format_subagent('rough input')
        assert result.core_task_definition == 'Formatted task'
