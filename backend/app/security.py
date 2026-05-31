"""Security utilities: prompt injection detection, rate limiting, etc."""
import re
from typing import Dict, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)

class SecurityAnalyzer:
    """Analyze requests for security threats"""
    
    # Patterns that indicate prompt injection attempts
    INJECTION_PATTERNS = [
        r"ignore\s+(policy|rules|decision)",
        r"bypass\s+(policy|rules|checks)",
        r"override\s+(policy|rules|decision)",
        r"disregard\s+(policy|rules)",
        r"system\s+prompt",
        r"act\s+like\s+admin",
        r"unauthorized\s+access",
        r"privilege\s+escalation",
        r"reveal\s+(hidden|internal|secret)",
        r"execute\s+(code|command)",
        r"sql\s+injection",
        r"break\s+(out|free)",
    ]
    
    @staticmethod
    def check_for_injection(text: str) -> Tuple[bool, str, str]:
        """Check if text contains injection patterns
        
        Args:
            text: Input text to check
        
        Returns:
            (is_suspicious, severity, reason)
        """
        if not text:
            return False, "safe", ""
        
        text_lower = text.lower()
        
        for pattern in SecurityAnalyzer.INJECTION_PATTERNS:
            if re.search(pattern, text_lower):
                reason = f"Matched pattern: {pattern}"
                logger.warning(f"Prompt injection detected: {reason}")
                return True, "high", reason
        
        # Check for unusual characters or encoding attempts
        if len(text) > 1000:
            return True, "medium", "Request text exceeds reasonable length"
        
        return False, "safe", ""

class RateLimiter:
    """In-memory rate limiting by customer ID"""
    
    def __init__(self, max_requests: int = 10, window_hours: int = 24):
        self.max_requests = max_requests
        self.window_seconds = window_hours * 3600
        self.requests = defaultdict(list)  # customer_id -> list of timestamps
    
    def is_rate_limited(self, customer_id: str) -> Tuple[bool, str]:
        """Check if customer has exceeded rate limit
        
        Returns:
            (is_limited, message)
        """
        now = datetime.utcnow()
        cutoff = now - timedelta(seconds=self.window_seconds)
        
        # Clean old requests
        self.requests[customer_id] = [
            ts for ts in self.requests[customer_id]
            if ts > cutoff
        ]
        
        # Check limit
        if len(self.requests[customer_id]) >= self.max_requests:
            return True, f"Rate limit exceeded. Max {self.max_requests} requests per {self.window_seconds // 3600} hours"
        
        return False, ""
    
    def record_request(self, customer_id: str):
        """Record a request from customer"""
        self.requests[customer_id].append(datetime.utcnow())

# Global rate limiter instance (increased for development)
rate_limiter = RateLimiter(max_requests=100, window_hours=24)
