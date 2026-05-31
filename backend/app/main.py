"""FastAPI main application - ARIA Automated Refund Intelligence Agent

This is the entry point for the FastAPI application. It sets up middleware,
initializes the database, and includes all API routers.

Routers are organized by domain:
- refund_routes.py: Customer refund request endpoints
- admin_routes.py: Admin decision management endpoints
- health_routes.py: System health check endpoints
"""
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db
from .config import settings
from .routers import refund_router, admin_router, health_router, auth_router

# Setup logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="ARIA - Automated Refund Intelligence Agent",
    description="AI-powered refund decision system with policy enforcement and full decision tracing",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    try:
        init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization failed: {str(e)}")
        raise

# Include routers
app.include_router(refund_router)
app.include_router(admin_router)
app.include_router(health_router)
app.include_router(auth_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
