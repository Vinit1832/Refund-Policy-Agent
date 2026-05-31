"""Configuration and environment variables"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Settings:
    """Application settings from environment variables"""

    BASE_DIR = Path(__file__).resolve().parents[1]

    # Database file for JSON storage
    DATABASE_FILE: str = os.getenv("DATABASE_FILE", str(BASE_DIR / "data" / "database.json"))
    
    # Policy file for refund rules
    POLICY_FILE: str = os.getenv("POLICY_FILE", str(BASE_DIR.parent / "policy" / "refund_policy.json"))
    
    # LLM Provider - supports groq, openai, anthropic
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq")
    
    # API Keys
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    
    # Admin
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "admin123")
    
    # Debug
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    
    # Rate limiting
    RATE_LIMIT_REQUESTS: int = 10
    RATE_LIMIT_WINDOW_HOURS: int = 24

settings = Settings()
