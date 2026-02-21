"""API routes module."""

from app.routes.auth import router as auth_router
from app.routes.chats import router as chats_router
from app.routes.files import router as files_router
from app.routes.settings import router as settings_router
from app.routes.emails import router as emails_router

__all__ = ["auth_router", "chats_router", "files_router", "settings_router", "emails_router"]
