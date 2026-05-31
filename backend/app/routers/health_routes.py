"""Health check and system status routes"""
import logging
from fastapi import APIRouter, Depends, status

from ..database import get_db
from ..schemas import HealthResponse
from ..config import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])

# Try to import llm_client for health check
try:
    from ..llm_client import llm_client
except ImportError:
    llm_client = None


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def health_check(db = Depends(get_db)):
    """Health check endpoint - verifies system components"""
    
    try:
        # Check database
        db.get_customers()
        db_status = "ok"
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")
        db_status = "error"
    
    # Check LLM
    llm_status = "ok"
    if llm_client:
        if not llm_client.is_available():
            llm_status = "degraded"  # Available but not initialized
    else:
        llm_status = "unavailable"
    
    return HealthResponse(
        status="ok" if db_status == "ok" and llm_status == "ok" else "degraded",
        database=db_status,
        llm=llm_status
    )
