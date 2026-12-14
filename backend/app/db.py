"""数据库基建（T006）：engine + 会话工厂 + FastAPI 依赖。

同步 SQLAlchemy + 线程池执行（FastAPI def 端点），50 并发规模下足够且心智负担最低。
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
