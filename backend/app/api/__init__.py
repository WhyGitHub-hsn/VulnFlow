"""API 路由聚合。"""

from fastapi import APIRouter

from app.api import admin, auth, health, tickets, uploads

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(tickets.router, tags=["tickets"])
api_router.include_router(uploads.router, tags=["uploads"])
