import json
from app.utils.llm import call_llm, load_prompt_template
from app.models.schemas import TokenEmbedding, AttentionOutput, FFNOutput, ControlRequest, Commit
from app.core.logging_config import get_logger

logger = get_logger("ffn_agent")

async def ffn_subagent(current_token: TokenEmbedding, attention_insights: AttentionOutput) -> FFNOutput:
    """
    Executes the Feed-Forward process for a single Query Token.
    Returns reasoning, updated result, and any control requests.
    """
    template = load_prompt_template("ffn_processing_prompt")
    prompt_str = template.render(
        current_token_embedding=current_token.model_dump_json(),
        attention_insights_json=attention_insights.model_dump_json() if attention_insights else "{}"
    )

    messages = [{"role": "system", "content": prompt_str}]

    # We ask the model to return a structured FFNOutput
    result_str = await call_llm(messages, {"type": "json_object"}, subagent_id="ffn")

    try:
        parsed_result = json.loads(result_str)

        # Parse control requests if any
        control_requests = []
        raw_cr = parsed_result.get("control_requests", [])
        for cr in raw_cr:
            control_requests.append(ControlRequest(**cr))

        ffn_out = FFNOutput(
            token_id=current_token.token_id,
            reasoning_process=parsed_result.get("reasoning_process", ""),
            new_result=parsed_result.get("new_result", ""),
            is_completed=parsed_result.get("is_completed", False),
            control_requests=control_requests
        )
        return ffn_out

    except Exception as e:
        logger.error("Error parsing FFN output for %s: %s", current_token.token_id, e)
        # Return a fallback FFNOutput representing failure
        return FFNOutput(
            token_id=current_token.token_id,
            reasoning_process="Failed to parse LLM response.",
            new_result=current_token.detail.current_result,
            is_completed=False,
            control_requests=[]
        )
