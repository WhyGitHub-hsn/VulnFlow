"""上传路由（T029 / research D-08）：魔数校验、卷存储、鉴权读取。"""

import hashlib
import uuid as uuid_mod

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from app.core.config import get_settings
from app.core.security import Principal, get_current_principal, key_can_access_project
from app.db import get_db
from app.models import PROJECT_ACTIVE, Project, Ticket, Upload
from sqlalchemy import or_

router = APIRouter()

# 魔数 → (mime, 扩展名)：只信内容不信扩展名（FR-023）
MAGIC = {
    b"\x89PNG\r\n\x1a\n": ("image/png", ".png"),
    b"\xff\xd8\xff": ("image/jpeg", ".jpg"),
    b"GIF87a": ("image/gif", ".gif"),
    b"GIF89a": ("image/gif", ".gif"),
}


def _detect(content: bytes) -> tuple[str, str] | None:
    for magic, mime_ext in MAGIC.items():
        if content.startswith(magic):
            return mime_ext
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ("image/webp", ".webp")
    return None


@router.post("/projects/{project_id}/uploads", status_code=201)
async def upload_image(
    project_id: uuid_mod.UUID,
    file: UploadFile,
    principal: Principal = Depends(get_current_principal),
    db: DBSession = Depends(get_db),
) -> dict:
    # 仅测试人员可上传（管理员无提单场景）；项目须 active 且已授权
    if principal.principal_type != "key":
        raise HTTPException(status_code=403, detail="仅测试人员可上传图片")
    if not key_can_access_project(db, principal.key_id, project_id):
        raise HTTPException(status_code=403, detail="无权访问该项目或项目已归档")
    project = db.get(Project, project_id)
    if project is None or project.status != PROJECT_ACTIVE:
        raise HTTPException(status_code=403, detail="无权访问该项目或项目已归档")

    settings = get_settings()
    content = await file.read()
    if len(content) > settings.upload_max_bytes:
        raise HTTPException(status_code=400, detail="图片不能超过 5MB")
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")

    detected = _detect(content)
    if detected is None:
        raise HTTPException(status_code=400, detail="仅支持 png/jpg/webp/gif 图片")
    mime, ext = detected

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = uuid_mod.uuid4().hex + ext
    (upload_dir / stored_name).write_bytes(content)

    record = Upload(
        stored_name=stored_name,
        original_name=(file.filename or "image")[:255],
        mime=mime,
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        uploaded_by_key_id=principal.key_id,
    )
    db.add(record)
    db.commit()

    return {
        "upload_id": str(record.id),
        "original_name": record.original_name,
        "size_bytes": record.size_bytes,
    }


@router.get("/uploads/{upload_id}")
def get_upload(
    upload_id: uuid_mod.UUID,
    principal: Principal = Depends(get_current_principal),
    db: DBSession = Depends(get_db),
) -> FileResponse:
    """鉴权读取（data-model 授权规则）：管理员全量；测试人员仅本人上传或本人工单内嵌。"""
    record = db.get(Upload, upload_id)
    if record is None:
        raise HTTPException(status_code=404, detail="文件不存在")

    if principal.principal_type != "admin":
        own_ticket_ids = (
            select(Ticket.id).where(Ticket.created_by_key_id == principal.key_id)
        )
        allowed = db.scalar(
            select(Upload.id).where(
                Upload.id == upload_id,
                or_(
                    Upload.uploaded_by_key_id == principal.key_id,
                    Upload.ticket_id.in_(own_ticket_ids),
                ),
            )
        )
        if allowed is None:
            raise HTTPException(status_code=404, detail="文件不存在")

    path = Path(get_settings().upload_dir) / record.stored_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(path, media_type=record.mime)
