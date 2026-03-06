import os
from openai import AsyncOpenAI
from app.core.config import settings
from app.core.logging_config import get_logger
from jinja2 import Template

logger = get_logger("llm")

# Default client
base_client: AsyncOpenAI = None
# Cache for subagent-specific clients if they have overrides
subagent_clients: dict = {}

def init_client():
    global base_client, subagent_clients
    base_client = AsyncOpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL,
    )

    subagent_clients.clear()
    for agent_id, override_conf in settings.SUBAGENT_CONFIGS.items():
        if isinstance(override_conf, dict):
            ak = override_conf.get("api_key", settings.OPENAI_API_KEY)
            bu = override_conf.get("base_url", settings.OPENAI_BASE_URL)
            subagent_clients[agent_id] = AsyncOpenAI(api_key=ak, base_url=bu)

init_client()

async def call_llm(messages: list, response_format: dict = None, subagent_id: str = "default") -> str:
    """
    Wrapper for calling the OpenAI API, respects subagent-specific configs.
    """
    try:
        # Resolve which client and model to use
        current_client = base_client
        current_model = settings.DEFAULT_MODEL

        if subagent_id in settings.SUBAGENT_CONFIGS:
            override = settings.SUBAGENT_CONFIGS[subagent_id]
            current_model = override.get("model", current_model)
            if subagent_id in subagent_clients:
                current_client = subagent_clients[subagent_id]

        kwargs = {
            "model": current_model,
            "messages": messages,
            "temperature": 0.7,
        }
        if response_format:
            kwargs["response_format"] = response_format

        response = await current_client.chat.completions.create(**kwargs)
        return response.choices[0].message.content
    except Exception as e:
        logger.error("Error calling LLM for %s: %s", subagent_id, e)
        raise e

def load_prompt_template(prompt_name: str) -> Template:
    """
    Loads a markdown prompt template from the prompts directory.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    prompt_path = os.path.join(base_dir, "prompts", f"{prompt_name}.md")

    with open(prompt_path, "r", encoding="utf-8") as f:
        content = f.read()

    return Template(content)
