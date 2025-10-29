"""Configuration management using Pydantic settings."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application Settings
    log_level: str = "INFO"
    environment: Literal["development", "staging", "production"] = "development"

    # Bybit Exchange API Keys
    bybit_api_key: str = ""
    bybit_api_secret: str = ""

    # OKX Exchange API Keys
    okx_api_key: str = ""
    okx_api_secret: str = ""
    okx_passphrase: str = ""

    # Gate.io Exchange API Keys
    gate_api_key: str = ""
    gate_api_secret: str = ""

    # Web3 Configuration
    web3_rpc_url: str = ""
    wallet_private_key: str = ""


@lru_cache
def get_settings() -> Settings:
    """Get application settings singleton."""
    return Settings()


settings = get_settings()
