import json
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_SQLITE_DB_PATH = os.path.join(BASE_DIR, 'data', 'lumen.sqlite3')


class Settings:
    OPENAI_API_KEY: str = os.getenv('OPENAI_API_KEY', '')
    OPENAI_BASE_URL: str = os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
    DEFAULT_MODEL: str = os.getenv('DEFAULT_MODEL', 'gpt-4o')
    CORS_ORIGINS: str = os.getenv('CORS_ORIGINS', '*')
    SQLITE_DB_PATH: str = os.getenv('SQLITE_DB_PATH', DEFAULT_SQLITE_DB_PATH)

    try:
        SUBAGENT_CONFIGS: dict = json.loads(os.getenv('SUBAGENT_CONFIGS', '{}'))
    except Exception:
        SUBAGENT_CONFIGS: dict = {}


settings = Settings()
