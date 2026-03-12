import json

from app.core.logging_config import get_logger
from app.models.schemas import AttentionOutput, FFNOutput, TokenEmbedding, control_request_list_adapter
from app.utils.llm import call_llm, load_prompt_template

logger = get_logger('ffn_agent')


async def ffn_subagent(current_token: TokenEmbedding, attention_insights: AttentionOutput) -> FFNOutput:
    template = load_prompt_template('ffn_processing_prompt')
    prompt_str = template.render(
        current_token_embedding=current_token.model_dump_json(),
        attention_insights_json=attention_insights.model_dump_json() if attention_insights else '{}',
    )
    messages = [{'role': 'system', 'content': prompt_str}]
    result_str = await call_llm(messages, {'type': 'json_object'}, subagent_id='ffn')
    try:
        parsed_result = json.loads(result_str)
        control_requests = control_request_list_adapter.validate_python(parsed_result.get('control_requests', []))
        return FFNOutput(
            token_id=current_token.token_id,
            reasoning_process=parsed_result.get('reasoning_process', ''),
            new_result=parsed_result.get('new_result', ''),
            is_completed=parsed_result.get('is_completed', False),
            control_requests=control_requests,
        )
    except Exception as exc:
        logger.error('Error parsing FFN output for %s: %s', current_token.token_id, exc)
        return FFNOutput(
            token_id=current_token.token_id,
            reasoning_process='Failed to parse LLM response.',
            new_result=current_token.detail.current_result,
            is_completed=False,
            control_requests=[],
        )
