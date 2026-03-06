import json
from typing import List, Dict
from app.utils.llm import call_llm, load_prompt_template
from app.models.schemas import TokenEmbedding, AttentionOutput, AttentionInsight
from app.core.logging_config import get_logger

logger = get_logger("attention_agent")

async def attention_subagent(
    current_token: TokenEmbedding,
    all_active_tokens: List[TokenEmbedding],
    top_k: int = 3
) -> AttentionOutput:
    """
    Executes Sparse Attention followed by Detail Attention for a single Query Token.
    """
    # 1. Sparse Attention Filter
    candidates = [t for t in all_active_tokens if t.token_id != current_token.token_id]
    if not candidates:
        return AttentionOutput(query_token_id=current_token.token_id, top_k_related_tokens=[])

    candidates_core_json = json.dumps([{"id": t.token_id, "core": t.core.model_dump()} for t in candidates])

    sparse_template = load_prompt_template("attention_sparse_filter_prompt")
    sparse_prompt = sparse_template.render(
        current_token_core=current_token.core.model_dump_json(),
        candidates_core_list=candidates_core_json
    )

    sparse_result_str = await call_llm([{"role": "system", "content": sparse_prompt}], {"type": "json_object"}, subagent_id="attention_sparse")
    try:
        # Expecting something like {"filtered_ids": ["uuid-1", "uuid-2"]} or just an array list
        parsed_sparse = json.loads(sparse_result_str)
        if isinstance(parsed_sparse, list):
            filtered_ids = parsed_sparse
        else:
            filtered_ids = parsed_sparse.get("filtered_ids", [])
    except Exception:
        logger.warning("Failed to parse sparse attention output, keeping all candidates")
        filtered_ids = [t.token_id for t in candidates] # Fallback: keep all

    filtered_candidates = [t for t in candidates if t.token_id in filtered_ids]
    if not filtered_candidates:
         return AttentionOutput(query_token_id=current_token.token_id, top_k_related_tokens=[])

    # 2. Detail Rank Attention
    detail_candidates_json = json.dumps([{"id": t.token_id, "detail": t.detail.model_dump(), "core": t.core.model_dump()} for t in filtered_candidates])

    detail_template = load_prompt_template("attention_detail_rank_prompt")
    detail_prompt = detail_template.render(
        current_token_full=current_token.model_dump_json(),
        filtered_candidates_full_list=detail_candidates_json
    )

    detail_result_str = await call_llm([{"role": "system", "content": detail_prompt}], {"type": "json_object"}, subagent_id="attention_detail")

    insights = []
    try:
        parsed_detail = json.loads(detail_result_str)
        rankings = parsed_detail.get("insights", []) if isinstance(parsed_detail, dict) else parsed_detail

        for r in rankings[:top_k]:
            insights.append(AttentionInsight(**r))
    except Exception as e:
        logger.error("Error parsing detail attention: %s", e)

    return AttentionOutput(
        query_token_id=current_token.token_id,
        top_k_related_tokens=insights
    )
