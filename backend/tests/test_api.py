"""Tests for session-scoped API endpoints."""
import asyncio

import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch

from app.engine.session_manager import SessionManager
from app.models.engine_types import CoreEmbedding, DetailEmbedding, SessionState, TokenEmbedding


class FakeEngine:
    def __init__(self, state: SessionState):
        self.session_id = state.session_id
        self.title = state.title
        self.iteration = state.iteration
        self.global_status = state.global_status
        self.global_goal = state.global_goal
        self.final_answer = state.final_answer
        self.top_k = state.top_k
        self.tokens = state.tokens
        self.created_at = state.created_at
        self.updated_at = state.updated_at

    async def initialize_task(self, user_goal: str, preserve_final_answer: bool = True):
        await asyncio.sleep(0.05)
        self.global_goal = user_goal
        self.global_status = 'RUNNING'

    async def run_one_iteration(self):
        await asyncio.sleep(0.05)
        self.iteration += 1
        self.global_status = 'CONVERGED' if self.iteration >= 2 else 'RUNNING'
        if self.global_status == 'CONVERGED':
            self.final_answer = 'done'
        return self.global_status == 'CONVERGED'

    def add_reference_token(self, title: str, content: str):
        token = TokenEmbedding(
            status='CACHED',
            is_reference=True,
            core=CoreEmbedding(task_definition=title, current_summary=content),
            detail=DetailEmbedding(full_task_description=title, current_result=content),
        )
        self.tokens[token.token_id] = token
        return token

    def delete_reference_token(self, token_id: str):
        del self.tokens[token_id]

    def add_manual_task(self, formatted_task):
        token = TokenEmbedding(
            core=CoreEmbedding(task_definition=formatted_task.core_task_definition, current_summary='manual'),
            detail=DetailEmbedding(full_task_description=formatted_task.detail_task_description, current_result=''),
        )
        self.tokens[token.token_id] = token
        return token

    def reset(self):
        self.tokens = {}
        self.iteration = 0
        self.global_status = 'IDLE'
        self.global_goal = ''
        self.final_answer = None

    def to_session_state(self, *, current_job=None):
        return SessionState(
            session_id=self.session_id,
            title=self.title,
            iteration=self.iteration,
            global_status=self.global_status,
            global_goal=self.global_goal,
            final_answer=self.final_answer,
            top_k=self.top_k,
            tokens=self.tokens,
            current_job=current_job,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )


def install_fake_manager(client: AsyncClient) -> SessionManager:
    repo = client._transport.app.state.session_manager.repository
    manager = SessionManager(repo, engine_factory=FakeEngine)
    client._transport.app.state.session_manager = manager
    return manager


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    res = await client.get('/health')
    assert res.status_code == 200
    assert res.json()['status'] == 'ok'


@pytest.mark.asyncio
async def test_session_crud(client: AsyncClient):
    install_fake_manager(client)
    create = await client.post('/api/sessions', json={'title': 'Demo'})
    assert create.status_code == 200
    session_id = create.json()['session_id']

    listing = await client.get('/api/sessions')
    assert listing.status_code == 200
    assert listing.json()['sessions'][0]['session_id'] == session_id

    state = await client.get(f'/api/sessions/{session_id}')
    assert state.status_code == 200
    assert state.json()['title'] == 'Demo'

    delete = await client.delete(f'/api/sessions/{session_id}')
    assert delete.status_code == 200
    missing = await client.get(f'/api/sessions/{session_id}')
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_reference_token_and_engine_config(client: AsyncClient):
    install_fake_manager(client)
    session = (await client.post('/api/sessions', json={'title': 'Config'})).json()
    session_id = session['session_id']

    config = await client.post(f'/api/sessions/{session_id}/engine_config', json={'top_k': 5})
    assert config.status_code == 200
    assert config.json()['top_k'] == 5

    add_ref = await client.post(
        f'/api/sessions/{session_id}/reference_token',
        json={'title': 'Ref', 'content': 'Some content'},
    )
    assert add_ref.status_code == 200
    state = await client.get(f'/api/sessions/{session_id}')
    tokens = state.json()['tokens']
    token_id = next(iter(tokens.keys()))
    assert tokens[token_id]['is_reference'] is True

    delete_ref = await client.delete(f'/api/sessions/{session_id}/reference_token/{token_id}')
    assert delete_ref.status_code == 200
    assert (await client.get(f'/api/sessions/{session_id}')).json()['tokens'] == {}


@pytest.mark.asyncio
async def test_start_and_busy_conflict(client: AsyncClient):
    manager = install_fake_manager(client)
    session = (await client.post('/api/sessions', json={'title': 'Busy'})).json()
    session_id = session['session_id']

    start = await client.post(f'/api/sessions/{session_id}/start', json={'user_goal': 'goal'})
    assert start.status_code == 200
    iterate = await client.post(f'/api/sessions/{session_id}/iterate')
    assert iterate.status_code == 409

    await manager._get_runtime(session_id).task
    state = await client.get(f'/api/sessions/{session_id}')
    assert state.json()['global_goal'] == 'goal'


@pytest.mark.asyncio
async def test_auto_run_stop_and_history_restore(client: AsyncClient):
    manager = install_fake_manager(client)
    session = (await client.post('/api/sessions', json={'title': 'History'})).json()
    session_id = session['session_id']

    start = await client.post(f'/api/sessions/{session_id}/start', json={'user_goal': 'goal'})
    await manager._get_runtime(session_id).task
    job = (await client.post(f'/api/sessions/{session_id}/auto_run', json={'max_steps': 5})).json()['job']
    stop = await client.post(f'/api/sessions/{session_id}/stop')
    assert stop.status_code == 200
    await manager._get_runtime(session_id).task

    job_state = manager.repository.get_job(session_id, job['job_id'])
    assert job_state.status == 'STOPPED'

    history = await client.get(f'/api/sessions/{session_id}/history')
    assert history.status_code == 200
    snapshots = history.json()['snapshots']
    assert len(snapshots) >= 2

    restore = await client.post(f"/api/sessions/{session_id}/history/{snapshots[-1]['snapshot_id']}/restore")
    assert restore.status_code == 200
    refreshed_history = await client.get(f'/api/sessions/{session_id}/history')
    assert len(refreshed_history.json()['snapshots']) == len(snapshots) + 1


@pytest.mark.asyncio
async def test_manual_task_route(client: AsyncClient):
    install_fake_manager(client)
    session = (await client.post('/api/sessions', json={'title': 'Manual'})).json()
    session_id = session['session_id']

    with patch('app.api.session_routes.task_format_subagent', new=AsyncMock(return_value=type('Task', (), {
        'core_task_definition': 'Formatted task',
        'detail_task_description': 'Detailed description',
    })())):
        result = await client.post(f'/api/sessions/{session_id}/manual_task', json={'raw_input': 'rough'})

    assert result.status_code == 200
    body = result.json()
    assert body['core_task_definition'] == 'Formatted task'
    assert body['token_id']


@pytest.mark.asyncio
async def test_config_update_preserves_existing_keys_when_omitted(client: AsyncClient):
    from app.core.config import settings

    original_api_key = settings.OPENAI_API_KEY
    original_base_url = settings.OPENAI_BASE_URL
    original_model = settings.DEFAULT_MODEL
    original_global_rpm_limit = settings.GLOBAL_RPM_LIMIT
    original_subagent_configs = dict(settings.SUBAGENT_CONFIGS)

    settings.OPENAI_API_KEY = 'global-secret-123456789'
    settings.OPENAI_BASE_URL = 'https://api.example.com/v1'
    settings.DEFAULT_MODEL = 'gpt-4o'
    settings.GLOBAL_RPM_LIMIT = 120
    settings.SUBAGENT_CONFIGS = {
        'cls_init': {
            'api_key': 'subagent-secret-123456789',
            'base_url': 'https://api.example.com/v1',
            'model': 'old-model',
        }
    }

    try:
        with patch('app.api.config_routes.set_key'), patch('app.api.config_routes.init_client'):
            response = await client.post(
                '/api/config/',
                json={'default_model': 'gpt-5-mini', 'subagent_configs': {'cls_init': {'model': 'new-model'}}},
            )
            assert response.status_code == 200
            assert settings.OPENAI_API_KEY == 'global-secret-123456789'
            assert settings.DEFAULT_MODEL == 'gpt-5-mini'
            assert settings.GLOBAL_RPM_LIMIT == 120
            assert settings.SUBAGENT_CONFIGS['cls_init']['api_key'] == 'subagent-secret-123456789'
            assert settings.SUBAGENT_CONFIGS['cls_init']['model'] == 'new-model'

            config = await client.get('/api/config/')
            assert config.status_code == 200
            body = config.json()
            assert body['OPENAI_API_KEY'].endswith('***')
            assert body['OPENAI_API_KEY'] != settings.OPENAI_API_KEY
            assert body['GLOBAL_RPM_LIMIT'] == 120
            assert body['SUBAGENT_CONFIGS']['cls_init']['api_key'].endswith('***')
    finally:
        settings.OPENAI_API_KEY = original_api_key
        settings.OPENAI_BASE_URL = original_base_url
        settings.DEFAULT_MODEL = original_model
        settings.GLOBAL_RPM_LIMIT = original_global_rpm_limit
        settings.SUBAGENT_CONFIGS = original_subagent_configs


@pytest.mark.asyncio
async def test_config_update_roundtrip_global_rpm_limit(client: AsyncClient):
    from app.core.config import settings

    original_global_rpm_limit = settings.GLOBAL_RPM_LIMIT
    try:
        settings.GLOBAL_RPM_LIMIT = None
        with patch('app.api.config_routes.set_key'), patch('app.api.config_routes.init_client'):
            update = await client.post('/api/config/', json={'global_rpm_limit': 60})
            assert update.status_code == 200
            assert settings.GLOBAL_RPM_LIMIT == 60

            config = await client.get('/api/config/')
            assert config.status_code == 200
            assert config.json()['GLOBAL_RPM_LIMIT'] == 60

            clear = await client.post('/api/config/', json={'global_rpm_limit': None})
            assert clear.status_code == 200
            assert settings.GLOBAL_RPM_LIMIT is None
    finally:
        settings.GLOBAL_RPM_LIMIT = original_global_rpm_limit
