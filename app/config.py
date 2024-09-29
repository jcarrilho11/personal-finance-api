from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    database_url: str = "sqlite:///./finance.db"
    secret_key: str = "change-this-in-production"
    frontend_origin: str = "http://localhost:3000"
    environment: str = "development"
    
    # Configures environment loading using Pydantic v2 style
    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
