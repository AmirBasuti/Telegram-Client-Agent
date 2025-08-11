"""
Project Sentinel Configuration Settings
تنظیمات پروژه سنتینل
"""

from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field
import os
from pathlib import Path


class Settings(BaseSettings):
    """Application settings with Persian language support"""
    
    # Environment
    environment: str = Field(default="development")
    
    # Telegram Configuration
    telegram_api_id: str = Field(default="your_api_id_here")
    telegram_api_hash: str = Field(default="your_api_hash_here")
    telegram_phone: str = Field(default="your_phone_number_here")
    telegram_session_name: str = Field(default="sentinel_session")
    admin_channel_id: int = Field(default="your_admin_channel_or_user_id")
    
    # Google Gemini Configuration
    google_api_key: str = Field(default="your_google_api_key_here")
    gemini_model: str = Field(default="gemini-2.5-flash")
    
    # Database Configuration
    database_url: str = Field(default="postgresql://postgres:password@localhost:5432/sentinel")
    
    # Application Configuration
    host: str = Field(default="localhost")
    port: int = Field(default=8000)
    debug: bool = Field(default=True)
    
    # Logging Configuration
    log_level: str = Field(default="INFO")
    log_file: str = Field(default="logs/sentinel.log")
    
    # VPN Server Configuration
    server_check_timeout: int = Field(default=5)
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"  # Ignore extra fields from .env


# Initialize settings
settings = Settings()


# Server Configuration
class ServerConfig:
    """VPN server monitoring configuration"""
    
    SERVERS = {
        "germany": {
            "name": "آلمان",
            "host": "de.yourserver.com",
            "port": 443,
            "location": "Frankfurt",
            "recommended_for": ["streaming", "gaming", "general"]
        },
        "netherlands": {
            "name": "هلند", 
            "host": "nl.yourserver.com",
            "port": 443,
            "location": "Amsterdam",
            "recommended_for": ["privacy", "torrenting", "general"]
        },
        "turkey": {
            "name": "ترکیه",
            "host": "tr.yourserver.com", 
            "port": 443,
            "location": "Istanbul",
            "recommended_for": ["regional", "fast_connection"]
        },
        "singapore": {
            "name": "سنگاپور",
            "host": "sg.yourserver.com",
            "port": 443, 
            "location": "Singapore",
            "recommended_for": ["asian_content", "gaming"]
        }
    }


# Initialize configurations
server_config = ServerConfig()
