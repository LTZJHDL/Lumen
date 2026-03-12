import json
import os

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_SQLITE_DB_PATH = os.path.join(BASE_DIR, 'data', 'lumen.sqlite3')


def load_optional_int(env_name: str) -> int | None:
    raw_value = os.getenv(env_name, '').strip()
    if not raw_value:
        return None
    try:
        return int(raw_value)
    except ValueError as exc:
        raise ValueError(f'{env_name} must be an integer.') from exc


class Settings:
    OPENAI_API_KEY: str = os.getenv('OPENAI_API_KEY', '')
    OPENAI_BASE_URL: str = os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
    DEFAULT_MODEL: str = os.getenv('DEFAULT_MODEL', 'gpt-4o')
    GLOBAL_RPM_LIMIT: int | None = load_optional_int('GLOBAL_RPM_LIMIT')
    CORS_ORIGINS: str = os.getenv('CORS_ORIGINS', '*')
    SQLITE_DB_PATH: str = os.getenv('SQLITE_DB_PATH', DEFAULT_SQLITE_DB_PATH)

    try:
        SUBAGENT_CONFIGS: dict = json.loads(os.getenv('SUBAGENT_CONFIGS', '{}'))
    except Exception:
        SUBAGENT_CONFIGS: dict = {}


settings = Settings()
