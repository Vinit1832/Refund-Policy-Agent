"""Structured logging configuration for CORA

Provides JSON-formatted logging with request tracing for audit compliance
and enterprise-grade observability.

Features:
- JSON structured output for log aggregation (ELK, Datadog, etc.)
- Request ID correlation across tool calls
- Severity level tracking (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- Timestamp and source information for every log entry
"""
import json
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

# Global request context (thread-local in production)
_request_context: Dict[str, Any] = {}


def get_request_id() -> str:
    """Get or create a request ID for tracing across service calls"""
    if "request_id" not in _request_context:
        _request_context["request_id"] = str(uuid.uuid4())
    return _request_context["request_id"]


def set_request_id(request_id: str) -> None:
    """Set the request ID (typically done by middleware on each request)"""
    _request_context["request_id"] = request_id


def clear_request_context() -> None:
    """Clear request context (typically done at end of request)"""
    _request_context.clear()


class StructuredFormatter(logging.Formatter):
    """Custom formatter that outputs structured JSON logs
    
    Each log entry includes:
    - timestamp: ISO 8601 datetime
    - level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    - logger: Logger name (e.g., backend.app.agent)
    - message: Log message
    - request_id: Trace ID for request correlation
    - extra: Additional context fields
    """
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON"""
        log_entry: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": get_request_id(),
        }
        
        # Add extra fields if present
        if hasattr(record, "extra_data") and record.extra_data:
            log_entry["extra"] = record.extra_data
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": self.formatException(record.exc_info)
            }
        
        return json.dumps(log_entry, default=str)


class StructuredLogger(logging.Logger):
    """Extended logger with structured logging methods
    
    Usage:
        logger = StructuredLogger("myapp")
        logger.info_with_context("Processing refund", {
            "customer_id": "CUST-001",
            "order_id": "ORD-001",
            "amount": 99.99
        })
    """
    
    def _log_with_extra(self, level: int, msg: str, extra_data: Dict[str, Any], 
                        *args, **kwargs) -> None:
        """Internal method to log with extra context"""
        if self.isEnabledFor(level):
            record = self.makeRecord(
                self.name, level, "unknown", 0, msg, args, None, **kwargs
            )
            record.extra_data = extra_data
            self.handle(record)
    
    def debug_with_context(self, msg: str, context: Optional[Dict[str, Any]] = None) -> None:
        """Log debug message with context"""
        self._log_with_extra(logging.DEBUG, msg, context or {})
    
    def info_with_context(self, msg: str, context: Optional[Dict[str, Any]] = None) -> None:
        """Log info message with context"""
        self._log_with_extra(logging.INFO, msg, context or {})
    
    def warning_with_context(self, msg: str, context: Optional[Dict[str, Any]] = None) -> None:
        """Log warning message with context"""
        self._log_with_extra(logging.WARNING, msg, context or {})
    
    def error_with_context(self, msg: str, context: Optional[Dict[str, Any]] = None) -> None:
        """Log error message with context"""
        self._log_with_extra(logging.ERROR, msg, context or {})
    
    def critical_with_context(self, msg: str, context: Optional[Dict[str, Any]] = None) -> None:
        """Log critical message with context"""
        self._log_with_extra(logging.CRITICAL, msg, context or {})


def setup_structured_logging(
    name: str,
    level: int = logging.INFO,
    json_output: bool = True
) -> StructuredLogger:
    """Set up structured logging for a module
    
    Args:
        name: Logger name (typically __name__)
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        json_output: Whether to format as JSON (True) or plain text (False)
    
    Returns:
        Configured logger instance
    
    Example:
        logger = setup_structured_logging(__name__, level=logging.DEBUG)
        logger.info_with_context("Refund approved", {
            "customer_id": "CUST-001",
            "decision": "approved"
        })
    """
    logging.setLoggerClass(StructuredLogger)
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Remove existing handlers to avoid duplicates
    logger.handlers = []
    
    # Create console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    
    # Set formatter
    if json_output:
        formatter = StructuredFormatter()
    else:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - [%(request_id)s] - %(message)s'
        )
    
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    return logger


# Convenience function for FastAPI middleware integration
def create_request_logger(
    logger_name: str,
    level: int = logging.INFO
) -> StructuredLogger:
    """Create a logger configured for FastAPI request tracing
    
    Typically used in FastAPI middleware to set up request context:
    
    Example middleware:
        @app.middleware("http")
        async def logging_middleware(request: Request, call_next):
            set_request_id(str(uuid.uuid4()))
            response = await call_next(request)
            clear_request_context()
            return response
    """
    return setup_structured_logging(logger_name, level=level, json_output=True)
