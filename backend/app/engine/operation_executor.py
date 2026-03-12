from typing import Dict, Iterable, Optional

from app.models.control_requests import CherryPickRequest, MergeRequest, RevertRequest, SplitRequest
from app.models.engine_types import Commit, CoreEmbedding, DetailEmbedding, TokenEmbedding

RESULT_SUMMARY_LIMIT = 100
RECENT_SUMMARY_LIMIT = 5
PENDING_RESULT = 'Pending execution'


def summarize_result(result: str) -> str:
    if len(result) <= RESULT_SUMMARY_LIMIT:
        return result
    return f"{result[:RESULT_SUMMARY_LIMIT]}..."


def make_commit(
    *,
    author: str,
    action: str,
    summary: str,
    diff_details: str,
    result_snapshot: str,
    source_token_id: Optional[str] = None,
    source_commit_id: Optional[str] = None,
) -> Commit:
    return Commit(
        author=author,
        action=action,
        summary=summary,
        diff_details=diff_details,
        result_snapshot=result_snapshot,
        source_token_id=source_token_id,
        source_commit_id=source_commit_id,
    )


def update_token_result(token: TokenEmbedding, result: str) -> None:
    token.detail.current_result = result
    token.core.current_summary = summarize_result(result)


def append_commit(token: TokenEmbedding, commit: Commit) -> None:
    token.detail.commit_history.append(commit)
    token.core.recent_commits_summary.append(commit.summary)
    if len(token.core.recent_commits_summary) > RECENT_SUMMARY_LIMIT:
        token.core.recent_commits_summary.pop(0)


def create_work_token(
    *,
    task_definition: str,
    detail_description: str,
    parent_id: Optional[str],
    author: str,
    summary: str,
    diff_details: str,
    action: str = 'INIT',
    current_result: str = PENDING_RESULT,
) -> TokenEmbedding:
    init_commit = make_commit(
        author=author,
        action=action,
        summary=summary,
        diff_details=diff_details,
        result_snapshot=current_result,
    )
    return TokenEmbedding(
        parent_id=parent_id,
        status='ACTIVE',
        is_reference=False,
        core=CoreEmbedding(
            task_definition=task_definition,
            current_summary=summarize_result(current_result),
            recent_commits_summary=[init_commit.summary],
        ),
        detail=DetailEmbedding(
            full_task_description=detail_description,
            commit_history=[init_commit],
            current_result=current_result,
        ),
    )


def create_reference_token(*, title: str, content: str) -> TokenEmbedding:
    init_commit = make_commit(
        author='user',
        action='INIT',
        summary=f'Reference: {title}',
        diff_details='Reference document added. Full content available in current_result.',
        result_snapshot=content,
    )
    return TokenEmbedding(
        status='CACHED',
        is_reference=True,
        core=CoreEmbedding(
            task_definition=title,
            current_summary=summarize_result(content),
            recent_commits_summary=[init_commit.summary],
        ),
        detail=DetailEmbedding(
            full_task_description=title,
            commit_history=[init_commit],
            current_result=content,
        ),
    )


def apply_split(tokens: Dict[str, TokenEmbedding], request: SplitRequest) -> None:
    target = _require_token(tokens, request.target_token_id)
    archive_commit = make_commit(
        author='cls_review_agent',
        action='SPLIT',
        summary=f'Split approved for {target.core.task_definition}',
        diff_details=request.reason,
        result_snapshot=target.detail.current_result,
    )
    append_commit(target, archive_commit)
    target.status = 'ARCHIVED'
    for subtask in request.subtasks:
        child = create_work_token(
            task_definition=subtask.core_task_definition,
            detail_description=subtask.detail_task_description,
            parent_id=target.token_id,
            author='cls_review_agent',
            summary=f'Spawned from split of {target.core.task_definition}',
            diff_details=request.reason,
        )
        tokens[child.token_id] = child


def apply_merge(tokens: Dict[str, TokenEmbedding], request: MergeRequest) -> None:
    source_tokens = [_require_token(tokens, token_id) for token_id in request.source_token_ids]
    for token in source_tokens:
        archive_commit = make_commit(
            author='cls_review_agent',
            action='ARCHIVE',
            summary=f'Merged into {request.merged_task.core_task_definition}',
            diff_details=request.reason,
            result_snapshot=token.detail.current_result,
        )
        append_commit(token, archive_commit)
        token.status = 'ARCHIVED'
    merged = create_work_token(
        task_definition=request.merged_task.core_task_definition,
        detail_description=request.merged_task.detail_task_description,
        parent_id=None,
        author='cls_review_agent',
        summary=f'Merged from {len(source_tokens)} tokens',
        diff_details=request.reason,
        action='MERGE',
    )
    tokens[merged.token_id] = merged


def apply_revert(tokens: Dict[str, TokenEmbedding], request: RevertRequest) -> None:
    target = _require_token(tokens, request.target_token_id)
    source_commit = _require_commit(target, request.target_commit_id)
    update_token_result(target, source_commit.result_snapshot)
    revert_commit = make_commit(
        author='cls_review_agent',
        action='REVERT',
        summary=f'Reverted to commit {request.target_commit_id}',
        diff_details=request.reason,
        result_snapshot=source_commit.result_snapshot,
        source_token_id=target.token_id,
        source_commit_id=request.target_commit_id,
    )
    append_commit(target, revert_commit)
    if target.status == 'CACHED':
        target.status = 'ACTIVE'


def apply_cherry_pick(tokens: Dict[str, TokenEmbedding], request: CherryPickRequest) -> None:
    source_token = _require_token(tokens, request.source_token_id)
    source_commit = _require_commit(source_token, request.source_commit_id)
    target = _require_token(tokens, request.target_token_id)
    update_token_result(target, source_commit.result_snapshot)
    cherry_pick_commit = make_commit(
        author='cls_review_agent',
        action='CHERRY_PICK',
        summary=f'Cherry-picked commit {request.source_commit_id}',
        diff_details=request.reason,
        result_snapshot=source_commit.result_snapshot,
        source_token_id=source_token.token_id,
        source_commit_id=source_commit.commit_id,
    )
    append_commit(target, cherry_pick_commit)
    if target.status == 'CACHED':
        target.status = 'ACTIVE'


def _require_token(tokens: Dict[str, TokenEmbedding], token_id: str) -> TokenEmbedding:
    token = tokens.get(token_id)
    if token is None:
        raise ValueError(f'Token not found: {token_id}')
    return token


def _require_commit(token: TokenEmbedding, commit_id: str) -> Commit:
    for commit in token.detail.commit_history:
        if commit.commit_id == commit_id:
            return commit
    raise ValueError(f'Commit {commit_id} not found for token {token.token_id}')


def active_work_tokens(tokens: Iterable[TokenEmbedding]) -> list[TokenEmbedding]:
    return [token for token in tokens if not token.is_reference and token.status != 'ARCHIVED']
