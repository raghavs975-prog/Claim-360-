"""
Configuration settings for the FastAPI healthcare application
"""
import os
from typing import Optional
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """Application configuration settings"""
    
    # Application settings
    app_name: str = "V-SME AI Healthcare Backend"
    app_version: str = "1.0.0"
    debug: bool = True
    
    # Database settings (for future PostgreSQL migration)
    database_url: Optional[str] = os.getenv("DATABASE_URL")
    pg_host: Optional[str] = os.getenv("PGHOST")
    pg_port: Optional[str] = os.getenv("PGPORT", "5432")
    pg_database: Optional[str] = os.getenv("PGDATABASE")
    pg_user: Optional[str] = os.getenv("PGUSER")
    pg_password: Optional[str] = os.getenv("PGPASSWORD")
    
    # External API settings
    ama_api_key: str = os.getenv("AMA_API_KEY", "your_ama_api_key")
    
    # Security settings
    secret_key: str = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    
    # CORS settings
    allowed_origins: list = ["*"]  # Configure for production
    
    # Logging settings
    log_level: str = "INFO"
    
    # File upload limits
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    allowed_file_types: list = [".csv", ".txt", ".pdf"]
    
    # Rate limiting (for production)
    rate_limit_enabled: bool = False
    requests_per_minute: int = 60
    
    # Cache settings (for production)
    redis_url: Optional[str] = os.getenv("REDIS_URL")
    cache_ttl: int = 300  # 5 minutes
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

# Global settings instance
_settings: Optional[Settings] = None

def get_settings() -> Settings:
    """
    Get application settings (singleton pattern)
    
    Returns:
        Application settings instance
    """
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings

def get_database_url() -> Optional[str]:
    """
    Get database URL for PostgreSQL connection
    
    Returns:
        Database connection URL or None if not configured
    """
    settings = get_settings()
    
    # Use DATABASE_URL if provided directly
    if settings.database_url:
        return settings.database_url
    
    # Construct from individual components
    if all([settings.pg_host, settings.pg_database, settings.pg_user, settings.pg_password]):
        return f"postgresql://{settings.pg_user}:{settings.pg_password}@{settings.pg_host}:{settings.pg_port}/{settings.pg_database}"
    
    return None

def is_production() -> bool:
    """
    Check if running in production environment
    
    Returns:
        True if production environment
    """
    return os.getenv("ENVIRONMENT", "development").lower() == "production"

def get_cors_origins() -> list:
    """
    Get allowed CORS origins based on environment
    
    Returns:
        List of allowed origins
    """
    if is_production():
        # In production, use specific origins
        origins_env = os.getenv("ALLOWED_ORIGINS", "")
        if origins_env:
            return [origin.strip() for origin in origins_env.split(",")]
        return []
    else:
        # In development, allow all origins
        return ["*"]
