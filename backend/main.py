from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.config_routes import router as config_router
from app.api.prompt_routes import router as prompt_router
from app.api.session_routes import router as session_router
from app.core.config import settings
from app.core.logging_config import get_logger, setup_logging
from app.engine.session_manager import SessionManager
from app.persistence.session_repository import SessionRepository

setup_logging()
logger = get_logger('api')


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title='Lumen Backend API')
    cors_origins = settings.CORS_ORIGINS
    allow_origins = ['*'] if cors_origins == '*' else [origin.strip() for origin in cors_origins.split(',') if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )
    repository = SessionRepository(db_path or settings.SQLITE_DB_PATH)
    app.state.session_manager = SessionManager(repository)
    app.include_router(config_router)
    app.include_router(prompt_router)
    app.include_router(session_router)

    @app.get('/health')
    async def health_check():
        return {'status': 'ok'}

    return app


app = create_app()
