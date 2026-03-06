import json
from typing import List
from app.utils.llm import call_llm, load_prompt_template
from app.models.schemas import TokenEmbedding, ClsReviewOutput, ControlRequest
from app.core.logging_config import get_logger

logger = get_logger("cls_review_agent")

async def cls_review_subagent(
    all_tokens: List[TokenEmbedding],
    control_requests: List[ControlRequest],
    global_goal: str = ""
) -> ClsReviewOutput:
    """
    Executes the global CLS Orchestrator review at the end of an iteration.
    """
    all_tokens_json = json.dumps([t.model_dump() for t in all_tokens])
    control_reqs_json = json.dumps([c.model_dump() for c in control_requests])

    template = load_prompt_template("cls_review_prompt")
    prompt_str = template.render(
        all_tokens_status=all_tokens_json,
        control_requests_list=control_reqs_json,
        global_goal=global_goal
    )

    messages = [{"role": "system", "content": prompt_str}]

    result_str = await call_llm(messages, {"type": "json_object"}, subagent_id="cls_review")

    try:
        parsed_result = json.loads(result_str)
        return ClsReviewOutput(
            global_reasoning=parsed_result.get("global_reasoning", ""),
            tokens_to_cache=parsed_result.get("tokens_to_cache", []),
            new_global_summary=parsed_result.get("new_global_summary", "Review completed"),
        )
    except Exception as e:
        logger.error("Error parsing CLS Review output: %s", e)
        return ClsReviewOutput(
            global_reasoning="Failed to parse LLM review output.",
            tokens_to_cache=[],
            new_global_summary="Error in review phase"
        )
