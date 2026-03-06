import json
from typing import List, Dict, Any
from app.utils.llm import call_llm, load_prompt_template
from app.models.schemas import TokenEmbedding, CoreEmbedding, DetailEmbedding, Commit
from app.core.logging_config import get_logger

logger = get_logger("cls_agent")

async def cls_init_subagent(user_goal: str, existing_tokens: List[TokenEmbedding] = None) -> List[TokenEmbedding]:
    """
    Step 1: CLS Agent breaks down the user request into initial Tokens.
    If existing_tokens is provided, it acts as a dynamic re-initialization (delta tasks).
    """
    existing_summary = ""
    if existing_tokens:
        existing_summary = json.dumps([{"id": t.token_id, "core": t.core.model_dump()} for t in existing_tokens])

    template = load_prompt_template("cls_init_prompt")
    prompt_str = template.render(
        user_request_goal=user_goal,
        existing_tokens_summary=existing_summary
    )

    messages = [
        {"role": "system", "content": prompt_str}
    ]

    # Force JSON output if supported by model, otherwise rely on prompt instructions
    result_str = await call_llm(messages, response_format={"type": "json_object"}, subagent_id="cls_init")

    try:
        parsed_result = json.loads(result_str)
        subtasks = parsed_result.get("subtasks", [])
    except Exception as e:
        logger.error("Failed to parse JSON from CLS Init: %s", e)
        subtasks = []

    # Embody subtasks into TokenEmbeddings
    tokens = []
    for st in subtasks:
        core_def = st.get("core_task_definition", "")
        detail_def = st.get("detail_task_description", "")

        # Initial Commit
        init_commit = Commit(
            author="cls_agent",
            action="INIT",
            summary="Task initialized by Orchestrator",
            diff_details=f"Spawned from global objective."
        )

        token = TokenEmbedding(
            core=CoreEmbedding(
                task_definition=core_def,
                current_summary="Just Created",
                recent_commits_summary=[init_commit.summary]
            ),
            detail=DetailEmbedding(
                full_task_description=detail_def,
                commit_history=[init_commit],
                current_result="Pending execution"
            )
        )
        tokens.append(token)

    return tokens
