"""API routers module"""
from .refund_routes import router as refund_router
from .admin_routes import router as admin_router
from .health_routes import router as health_router
from .auth_routes import router as auth_router

__all__ = ["refund_router", "admin_router", "health_router", "auth_router"]
