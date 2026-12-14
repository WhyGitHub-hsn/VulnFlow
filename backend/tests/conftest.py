"""契约测试基建（T012）。

- 测试库：vulnflow_test（会话开始时重建 + create_all；每用例后 TRUNCATE 清表）
- 客户端：httpx AsyncClient + ASGITransport（不跑 lifespan；管理员由工厂直接建）
- 注意：环境变量必须在导入 app 之前设置
"""

import os

TEST_DB_URL = "postgresql+psycopg://vulnflow:vulnflow@localhost:5433/vulnflow_test"

os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "test-admin-pw")
os.environ.setdefault("UPLOAD_DIR", "./data/test-uploads")

import httpx  # noqa: E402
import psycopg  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402

ADMIN_DB_URL = "postgresql://vulnflow:vulnflow@localhost:5433/postgres"


@pytest.fixture(scope="session")
def _test_database():
    """重建测试库并建表（用 metadata.create_all；Alembic 链路由 compose 启动验证）。"""
    with psycopg.connect(ADMIN_DB_URL, autocommit=True) as conn:
        conn.execute("DROP DATABASE IF EXISTS vulnflow_test WITH (FORCE)")
        conn.execute("CREATE DATABASE vulnflow_test")
    Base.metadata.create_all(engine)
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables(_test_database):
    yield
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f'TRUNCATE TABLE "{table.name}" CASCADE'))


@pytest.fixture
def db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
