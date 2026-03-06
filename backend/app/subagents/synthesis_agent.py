import json
from typing import List
from app.utils.llm import call_llm, load_prompt_template
from app.models.schemas import TokenEmbedding, SynthesisOutput
from app.core.logging_config import get_logger

logger = get_logger("synthesis_agent")


async def synthesis_subagent(
    global_goal: str,
    all_tokens: List[TokenEmbedding]
) -> SynthesisOutput:
    """
    Synthesizes a comprehensive final answer from all completed tokens.
    Called by the engine when structural convergence is detected.
    """
    all_tokens_json = json.dumps([{
        "token_id": t.token_id,
        "status": t.status,
        "is_reference": t.is_reference,
        "core": t.core.model_dump(),
        "detail": {
            "full_task_description": t.detail.full_task_description,
            "current_result": t.detail.current_result,
        },
    } for t in all_tokens])

    template = load_prompt_template("synthesis_prompt")
    prompt_str = template.render(
        global_goal=global_goal,
        all_tokens_status=all_tokens_json
    )

    messages = [{"role": "system", "content": prompt_str}]

    result_str = await call_llm(messages, {"type": "json_object"}, subagent_id="synthesis")

    try:
        parsed_result = json.loads(result_str)
        return SynthesisOutput(
            reasoning=parsed_result.get("reasoning", ""),
            final_answer=parsed_result.get("final_answer", ""),
        )
    except Exception as e:
        logger.error("Error parsing Synthesis output: %s", e)
        # Fallback: concatenate token results so the user can still see them
        token_results = []
        for t in all_tokens:
            if not t.is_reference and t.detail.current_result:
                token_results.append(f"[{t.core.task_definition}]: {t.detail.current_result}")
        fallback_answer = "\n\n".join(token_results) if token_results else "Synthesis failed. Please review individual token results."
        return SynthesisOutput(
            reasoning=f"Synthesis parsing failed: {e}. Returning concatenated token results.",
            final_answer=fallback_answer,
        )
