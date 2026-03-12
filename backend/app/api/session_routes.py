from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.engine.session_manager import SessionBusyError, SessionManager
from app.subagents.task_format_agent import task_format_subagent

router = APIRouter(prefix='/api/sessions', tags=['sessions'])


class SessionCreateRequest(BaseModel):
    title: str | None = None


class TaskRequest(BaseModel):
    user_goal: str | None = None
    preserve_final_answer: bool = True


class AutoRunRequest(BaseModel):
    max_steps: int = 5


class ManualTaskRequest(BaseModel):
    raw_input: str


class ReferenceTokenRequest(BaseModel):
    title: str
    content: str


class EngineConfigRequest(BaseModel):
    top_k: int


@router.get('')
async def list_sessions(request: Request):
    manager = _get_manager(request)
    return {'sessions': [session.model_dump() for session in manager.list_sessions()]}


@router.post('')
async def create_session(request: Request, body: SessionCreateRequest):
    manager = _get_manager(request)
    return manager.create_session(body.title).model_dump()


@router.get('/{session_id}')
async def get_session(request: Request, session_id: str):
    manager = _get_manager(request)
    return _get_state_or_404(manager, session_id).model_dump()


@router.delete('/{session_id}')
async def delete_session(request: Request, session_id: str):
    manager = _get_manager(request)
    try:
        await manager.delete_session(session_id)
    except KeyError:
        raise HTTPException(status_code=404, detail='Session not found.')
    except SessionBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {'status': 'success'}


@router.post('/{session_id}/start')
async def start_session(request: Request, session_id: str, body: TaskRequest):
    manager = _get_manager(request)
    try:
        state = manager.get_session_state(session_id)
    except KeyError:
        raise HTTPException(status_code=404, detail='Session not found.')
    goal = body.user_goal or state.global_goal
    if not goal:
        raise HTTPException(status_code=400, detail='Global objective is empty.')
    return await _enqueue_job(lambda: manager.enqueue_start(session_id, goal, body.preserve_final_answer))


@router.post('/{session_id}/iterate')
async def iterate_session(request: Request, session_id: str):
    manager = _get_manager(request)
    _get_state_or_404(manager, session_id)
    return await _enqueue_job(lambda: manager.enqueue_iteration(session_id))


@router.post('/{session_id}/auto_run')
async def auto_run_session(request: Request, session_id: str, body: AutoRunRequest):
    manager = _get_manager(request)
    _get_state_or_404(manager, session_id)
    return await _enqueue_job(lambda: manager.enqueue_auto_run(session_id, body.max_steps))


@router.post('/{session_id}/stop')
async def stop_session(request: Request, session_id: str):
    manager = _get_manager(request)
    try:
        return {'job': manager.stop_active_job(session_id).model_dump()}
    except KeyError as exc:
        message = 'Session not found.' if str(exc) == session_id else 'No active job.'
        raise HTTPException(status_code=404, detail=message)


@router.post('/{session_id}/reset')
async def reset_session(request: Request, session_id: str):
    manager = _get_manager(request)
    try:
        return (await manager.reset_session(session_id)).model_dump()
    except KeyError:
        raise HTTPException(status_code=404, detail='Session not found.')
    except SessionBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.get('/{session_id}/history')
async def get_history(request: Request, session_id: str):
    manager = _get_manager(request)
    try:
        snapshots = manager.list_snapshots(session_id)
    except KeyError:
        raise HTTPException(status_code=404, detail='Session not found.')
    return {'snapshots': [snapshot.model_dump() for snapshot in snapshots]}


@router.post('/{session_id}/history/{snapshot_id}/restore')
async def restore_snapshot(request: Request, session_id: str, snapshot_id: str):
    manager = _get_manager(request)
    try:
        return (await manager.restore_snapshot(session_id, snapshot_id)).model_dump()
    except KeyError:
        raise HTTPException(status_code=404, detail='Snapshot or session not found.')
    except SessionBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post('/{session_id}/manual_task')
async def create_manual_task(request: Request, session_id: str, body: ManualTaskRequest):
    manager = _get_manager(request)
    try:
        state = manager.get_session_state(session_id)
    except KeyError:
        raise HTTPException(status_code=404, detail='Session not found.')
    existing_tokens = list(state.tokens.values()) if state.tokens else None
    formatted = await task_format_subagent(body.raw_input, existing_tokens)
    try:
        updated_state, token_id = await manager.add_manual_task(session_id, formatted)
    except SessionBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {
        'session': updated_state.model_dump(),
        'token_id': token_id,
        'core_task_definition': formatted.core_task_definition,
        'detail_task_description': formatted.detail_task_description,
    }


@router.post('/{session_id}/reference_token')
async def add_reference_token(request: Request, session_id: str, body: ReferenceTokenRequest):
    manager = _get_manager(request)
    try:
        updated_state = await manager.add_reference_token(session_id, body.title, body.content)
    except KeyError:
        raise HTTPException(status_code=404, detail='Session not found.')
    except SessionBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {'status': 'success', 'session': updated_state.model_dump()}


@router.delete('/{session_id}/reference_token/{token_id}')
async def delete_reference_token(request: Request, session_id: str, token_id: str):
    manager = _get_manager(request)
    try:
        updated_state = await manager.delete_reference_token(session_id, token_id)
    except KeyError:
        raise HTTPException(status_code=404, detail='Session or token not found.')
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except SessionBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {'status': 'success', 'session': updated_state.model_dump()}


@router.post('/{session_id}/engine_config')
async def update_engine_config(request: Request, session_id: str, body: EngineConfigRequest):
    manager = _get_manager(request)
    try:
        updated_state = await manager.update_engine_config(session_id, body.top_k)
    except KeyError:
        raise HTTPException(status_code=404, detail='Session not found.')
    except SessionBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return updated_state.model_dump()


def _get_manager(request: Request) -> SessionManager:
    return request.app.state.session_manager


def _get_state_or_404(manager: SessionManager, session_id: str):
    try:
        return manager.get_session_state(session_id)
    except KeyError:
        raise HTTPException(status_code=404, detail='Session not found.')


async def _enqueue_job(factory):
    try:
        job = await factory()
        return {'job': job.model_dump()}
    except SessionBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


