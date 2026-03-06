import json
from typing import List, Optional
from app.utils.llm import call_llm, load_prompt_template
from app.models.schemas import TokenEmbedding, TaskFormatOutput
from app.core.logging_config import get_logger

logger = get_logger("task_format_agent")


async def task_format_subagent(
    raw_task_input: str,
    existing_tokens: Optional[List[TokenEmbedding]] = None
) -> TaskFormatOutput:
    """
    Formats a user's rough task input into a standardized token format.
    Called when a user manually adds a task via the UI.
    """
    if existing_tokens:
        summary = json.dumps([
            {"token_id": t.token_id, "task": t.core.task_definition, "status": t.status}
            for t in existing_tokens
        ])
    else:
        summary = "[]"

    template = load_prompt_template("task_format_prompt")
    prompt_str = template.render(
        raw_task_input=raw_task_input,
        existing_tokens_summary=summary
    )

    messages = [{"role": "system", "content": prompt_str}]

    result_str = await call_llm(messages, {"type": "json_object"}, subagent_id="task_format")

    try:
        parsed_result = json.loads(result_str)
        return TaskFormatOutput(
            core_task_definition=parsed_result.get("core_task_definition", raw_task_input),
            detail_task_description=parsed_result.get("detail_task_description", raw_task_input),
        )
    except Exception as e:
        logger.error("Error parsing Task Format output: %s", e)
        # Fallback: use raw input directly
        return TaskFormatOutput(
            core_task_definition=raw_task_input,
            detail_task_description=raw_task_input,
        )
