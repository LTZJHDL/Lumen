import sys
import os
import uuid
from pathlib import Path

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from main import create_app


@pytest_asyncio.fixture
async def client():
    tmp_dir = Path(__file__).resolve().parent / '.tmp'
    tmp_dir.mkdir(exist_ok=True)
    db_path = tmp_dir / f'{uuid.uuid4()}.sqlite3'
    app = create_app(str(db_path))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as ac:
        yield ac

