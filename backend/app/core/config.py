import os
import json
from dotenv import load_dotenv

load_dotenv()

class Settings:
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    DEFAULT_MODEL: str = os.getenv("DEFAULT_MODEL", "gpt-4o")
    CORS_ORIGINS: str = os.getenv("CORS_ORIGINS", "*")

    # A dict to store overrides for specific agents. E.g. {"cls": {"api_key": "...", "base_url": "...", "model": "..."}}
    # Loaded from an environment variable as a JSON string, or defaulting to empty
    try:
        SUBAGENT_CONFIGS: dict = json.loads(os.getenv("SUBAGENT_CONFIGS", "{}"))
    except:
        SUBAGENT_CONFIGS: dict = {}

settings = Settings()
