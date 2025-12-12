"""
Configuration for Dashboard Backend
===================================

Manages all configuration settings for the FastAPI backend including:
- Database settings
- Security settings
- API settings
- Logging settings
"""

import os
from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    # Environment
    ENVIRONMENT: str = Field(default="development", env="ENVIRONMENT")
    
    # API Settings
    API_HOST: str = Field(default="0.0.0.0", env="API_HOST")
    API_PORT: int = Field(default=8000, env="API_PORT")
    API_PREFIX: str = "/api/v1"
    
    # CORS Settings
    CORS_ORIGINS: List[str] = Field(
        default=[
            "http://localhost:3000",
            "http://localhost:8000",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:8000",
            "http://172.24.176.1:3000",
            "http://172.24.176.1:8000",
        ],
        env="CORS_ORIGINS"
    )
    
    # Database Settings
    DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///S:/ANAC/storage/database/dashboard.db",
        env="DATABASE_URL"
    )
    
    # Security Settings
    SECRET_KEY: str = Field(
        default="your-secret-key-change-in-production",
        env="SECRET_KEY"
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Logging Settings
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")
    LOG_FILE: str = Field(default="./logs/dashboard.log", env="LOG_FILE")
    
    # Storage Settings
    STORAGE_PATH: str = Field(default="./storage", env="STORAGE_PATH")
    RECORDINGS_PATH: str = Field(default="./storage/recordings", env="RECORDINGS_PATH")
    SNAPSHOTS_PATH: str = Field(default="./storage/snapshots", env="SNAPSHOTS_PATH")
    
    # AI Settings
    GEMINI_API_KEY: str = Field(default="", env="GEMINI_API_KEY")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        # Only allow the fields defined in this class
        extra = "ignore"

# Create settings instance
settings = Settings()