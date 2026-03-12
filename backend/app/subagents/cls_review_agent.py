import json
from typing import List

from app.core.logging_config import get_logger
from app.models.schemas import ClsReviewOutput, TokenEmbedding, ControlRequest, control_request_list_adapter
from app.utils.llm import call_llm, load_prompt_template

logger = get_logger('cls_review_agent')


async def cls_review_subagent(
    all_tokens: List[TokenEmbedding],
    control_requests: List[ControlRequest],
    global_goal: str = '',
) -> ClsReviewOutput:
    all_tokens_json = json.dumps([token.model_dump() for token in all_tokens])
    control_reqs_json = json.dumps(control_requests, default=lambda value: value.model_dump())
    template = load_prompt_template('cls_review_prompt')
    prompt_str = template.render(
        all_tokens_status=all_tokens_json,
        control_requests_list=control_reqs_json,
        global_goal=global_goal,
    )
    messages = [{'role': 'system', 'content': prompt_str}]
    result_str = await call_llm(messages, {'type': 'json_object'}, subagent_id='cls_review')
    try:
        parsed_result = json.loads(result_str)
        operations = control_request_list_adapter.validate_python(parsed_result.get('operations_to_apply', []))
        return ClsReviewOutput(
            global_reasoning=parsed_result.get('global_reasoning', ''),
            tokens_to_cache=parsed_result.get('tokens_to_cache', []),
            new_global_summary=parsed_result.get('new_global_summary', 'Review completed'),
            operations_to_apply=operations,
        )
    except Exception as exc:
        logger.error('Error parsing CLS Review output: %s', exc)
        return ClsReviewOutput(
            global_reasoning='Failed to parse LLM review output.',
            tokens_to_cache=[],
            new_global_summary='Error in review phase',
            operations_to_apply=[],
        )
