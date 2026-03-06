from fastapi import APIRouter
from pydantic import BaseModel
import os
from dotenv import set_key

from app.core.config import settings

router = APIRouter(prefix="/api/config", tags=["config"])

class ConfigUpdate(BaseModel):
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    default_model: str | None = None
    subagent_configs: dict | None = None

@router.get("/")
async def get_config():
    def mask_key(key: str) -> str:
        if not key or len(key) <= 8:
            return "***"
        return key[:8] + "***"

    masked_subagent_configs = {}
    for agent_id, conf in settings.SUBAGENT_CONFIGS.items():
        if isinstance(conf, dict):
            masked_conf = {**conf}
            if "api_key" in masked_conf and masked_conf["api_key"]:
                masked_conf["api_key"] = mask_key(masked_conf["api_key"])
            masked_subagent_configs[agent_id] = masked_conf
        else:
            masked_subagent_configs[agent_id] = conf

    return {
        "OPENAI_API_KEY": mask_key(settings.OPENAI_API_KEY),
        "OPENAI_BASE_URL": settings.OPENAI_BASE_URL,
        "DEFAULT_MODEL": settings.DEFAULT_MODEL,
        "SUBAGENT_CONFIGS": masked_subagent_configs
    }

@router.post("/")
async def update_config(config: ConfigUpdate):
    env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")
    
    if config.openai_api_key is not None:
        settings.OPENAI_API_KEY = config.openai_api_key
        set_key(env_file, "OPENAI_API_KEY", config.openai_api_key)
        
    if config.openai_base_url is not None:
        settings.OPENAI_BASE_URL = config.openai_base_url
        set_key(env_file, "OPENAI_BASE_URL", config.openai_base_url)
        
    if config.default_model is not None:
        settings.DEFAULT_MODEL = config.default_model
        set_key(env_file, "DEFAULT_MODEL", config.default_model)
        
    if config.subagent_configs is not None:
        settings.SUBAGENT_CONFIGS = config.subagent_configs
        import json
        set_key(env_file, "SUBAGENT_CONFIGS", json.dumps(config.subagent_configs))
        
    # Re-init the OpenAI client with new settings
    from app.utils.llm import init_client
    init_client()
    
    return {"status": "success", "message": "Configuration updated successfully."}
