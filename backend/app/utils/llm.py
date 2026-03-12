import os
from typing import Optional

from jinja2 import Template
from openai import AsyncOpenAI

from app.core.config import settings
from app.core.logging_config import get_logger
from app.utils.rate_limit import GlobalRateLimiter

logger = get_logger('llm')

base_client: AsyncOpenAI | None = None
subagent_clients: dict[str, AsyncOpenAI] = {}
global_rate_limiter = GlobalRateLimiter(settings.GLOBAL_RPM_LIMIT)


def init_client() -> None:
    global base_client, subagent_clients, global_rate_limiter
    base_client = AsyncOpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL,
    )
    subagent_clients.clear()
    for agent_id, override_conf in settings.SUBAGENT_CONFIGS.items():
        if isinstance(override_conf, dict):
            api_key = override_conf.get('api_key', settings.OPENAI_API_KEY)
            base_url = override_conf.get('base_url', settings.OPENAI_BASE_URL)
            subagent_clients[agent_id] = AsyncOpenAI(api_key=api_key, base_url=base_url)
    global_rate_limiter = GlobalRateLimiter(settings.GLOBAL_RPM_LIMIT)


init_client()


def resolve_client_and_model(subagent_id: str) -> tuple[AsyncOpenAI, str]:
    current_client = base_client
    current_model = settings.DEFAULT_MODEL
    override = settings.SUBAGENT_CONFIGS.get(subagent_id)
    if isinstance(override, dict):
        current_model = override.get('model', current_model)
        current_client = subagent_clients.get(subagent_id, current_client)
    if current_client is None:
        raise RuntimeError('LLM client has not been initialized.')
    return current_client, current_model


async def call_llm(messages: list, response_format: Optional[dict] = None, subagent_id: str = 'default') -> str:
    try:
        current_client, current_model = resolve_client_and_model(subagent_id)
        await global_rate_limiter.acquire()
        kwargs = {
            'model': current_model,
            'messages': messages,
            'temperature': 0.7,
        }
        if response_format:
            kwargs['response_format'] = response_format
        response = await current_client.chat.completions.create(**kwargs)
        return response.choices[0].message.content
    except Exception as exc:
        logger.error('Error calling LLM for %s: %s', subagent_id, exc)
        raise


def load_prompt_template(prompt_name: str) -> Template:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    prompt_path = os.path.join(base_dir, 'prompts', f'{prompt_name}.md')
    with open(prompt_path, 'r', encoding='utf-8') as file:
        content = file.read()
    return Template(content)
