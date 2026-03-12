import json
import os
from typing import Any

from dotenv import set_key
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.config import settings
from app.utils.llm import init_client

router = APIRouter(prefix='/api/config', tags=['config'])
SUBAGENT_FIELDS = ('api_key', 'base_url', 'model')


class ConfigUpdate(BaseModel):
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    default_model: str | None = None
    global_rpm_limit: int | None = Field(default=None, ge=1)
    subagent_configs: dict[str, dict[str, str | None]] | None = None


def mask_key(key: str) -> str:
    if not key:
        return ''
    if len(key) <= 8:
        return '***'
    return key[:8] + '***'


def normalize_subagent_config(config: dict[str, Any]) -> dict[str, str]:
    return {field: value for field, value in config.items() if field in SUBAGENT_FIELDS and isinstance(value, str) and value}


def mask_subagent_configs(configs: dict[str, Any]) -> dict[str, dict[str, str]]:
    masked_configs: dict[str, dict[str, str]] = {}
    for agent_id, config in configs.items():
        if not isinstance(config, dict):
            continue
        normalized = normalize_subagent_config(config)
        if not normalized:
            continue
        masked_configs[agent_id] = {
            **{field: value for field, value in normalized.items() if field != 'api_key'},
            **({'api_key': mask_key(normalized['api_key'])} if 'api_key' in normalized else {}),
        }
    return masked_configs


def apply_subagent_patch(existing: dict[str, Any], patch: dict[str, dict[str, str | None]]) -> dict[str, dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for agent_id, config in existing.items():
        if not isinstance(config, dict):
            continue
        normalized = normalize_subagent_config(config)
        if normalized:
            merged[agent_id] = normalized
    for agent_id, incoming in patch.items():
        current = dict(merged.get(agent_id, {}))
        for field in SUBAGENT_FIELDS:
            if field not in incoming:
                continue
            value = incoming[field]
            if isinstance(value, str) and value:
                current[field] = value
            else:
                current.pop(field, None)
        if current:
            merged[agent_id] = current
        else:
            merged.pop(agent_id, None)
    return merged


def env_file_path() -> str:
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), '.env')


@router.get('/')
async def get_config():
    return {
        'OPENAI_API_KEY': mask_key(settings.OPENAI_API_KEY),
        'OPENAI_BASE_URL': settings.OPENAI_BASE_URL,
        'DEFAULT_MODEL': settings.DEFAULT_MODEL,
        'GLOBAL_RPM_LIMIT': settings.GLOBAL_RPM_LIMIT,
        'SUBAGENT_CONFIGS': mask_subagent_configs(settings.SUBAGENT_CONFIGS),
    }


@router.post('/')
async def update_config(config: ConfigUpdate):
    env_file = env_file_path()
    if config.openai_api_key is not None:
        settings.OPENAI_API_KEY = config.openai_api_key
        set_key(env_file, 'OPENAI_API_KEY', config.openai_api_key)
    if config.openai_base_url is not None:
        settings.OPENAI_BASE_URL = config.openai_base_url
        set_key(env_file, 'OPENAI_BASE_URL', config.openai_base_url)
    if config.default_model is not None:
        settings.DEFAULT_MODEL = config.default_model
        set_key(env_file, 'DEFAULT_MODEL', config.default_model)
    if 'global_rpm_limit' in config.model_fields_set:
        settings.GLOBAL_RPM_LIMIT = config.global_rpm_limit
        serialized_limit = '' if config.global_rpm_limit is None else str(config.global_rpm_limit)
        set_key(env_file, 'GLOBAL_RPM_LIMIT', serialized_limit)
    if config.subagent_configs is not None:
        settings.SUBAGENT_CONFIGS = apply_subagent_patch(settings.SUBAGENT_CONFIGS, config.subagent_configs)
        set_key(env_file, 'SUBAGENT_CONFIGS', json.dumps(settings.SUBAGENT_CONFIGS))
    init_client()
    return {'status': 'success', 'message': 'Configuration updated successfully.'}
