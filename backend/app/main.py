"""应用入口（T005）：/api 路由 + SPA 静态托管 + 首个管理员初始化。

- schema 由 Alembic 管理（compose 启动命令先 alembic upgrade head）
- SPA：存在构建产物时同端口托管，history 路由 fallback 到 index.html
- 管理员：仅 admin_users 表为空时用环境配置初始化一次（FR-019）
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select

from app.api import api_router
from app.core.config import get_settings
from app.core.security import hash_password
from app.db import SessionLocal
from app.models import AdminUser


def _ensure_first_admin() -> None:
    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(AdminUser))
        if count == 0:
            settings = get_settings()
            db.add(
                AdminUser(
                    username=settings.admin_username,
                    password_hash=hash_password(settings.admin_password),
                )
            )
            db.commit()


def _cleanup_orphan_uploads() -> None:
    """T039：暂挂超过 24h 且未被任何工单引用的图片清理（data-model uploads 节）。"""
    from datetime import timedelta

    from sqlalchemy import delete, select

    from app.models import Upload, utcnow

    cutoff = utcnow() - timedelta(hours=24)
    with SessionLocal() as db:
        orphans = db.scalars(
            select(Upload).where(Upload.ticket_id.is_(None), Upload.created_at < cutoff)
        ).all()
        if not orphans:
            return
        upload_dir = Path(get_settings().upload_dir)
        for record in orphans:
            path = upload_dir / record.stored_name
            if path.is_file():
                path.unlink(missing_ok=True)
        db.execute(
            delete(Upload).where(
                Upload.id.in_([r.id for r in orphans])
            )
        )
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    _ensure_first_admin()
    _cleanup_orphan_uploads()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="VulnFlow 漏洞提单平台",
        lifespan=lifespan,
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
    )
    app.include_router(api_router, prefix="/api")

    static_dir = Path(settings.static_dir)
    if static_dir.is_dir():
        app.mount(
            "/assets",
            StaticFiles(directory=static_dir / "assets"),
            name="assets",
        )

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str) -> FileResponse:
            candidate = static_dir / full_path
            if full_path and not full_path.startswith("api") and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(static_dir / "index.html")

    return app


app = create_app()
