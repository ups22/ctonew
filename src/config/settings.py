from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, Union

from pydantic import (
    AnyUrl,
    BaseModel,
    BaseSettings,
    Field,
    PositiveFloat,
    PositiveInt,
    SecretStr,
    ValidationError,
    root_validator,
)


class SettingsError(RuntimeError):
    """Raised when configuration cannot be loaded."""


class ExchangeName(str):
    BYBIT = "bybit"
    OKX = "okx"
    GATE = "gate"

    _allowed = {BYBIT, OKX, GATE}

    def __new__(cls, value: Union[str, "ExchangeName"]):
        if isinstance(value, ExchangeName):
            value = value.value
        normalised = str(value).strip().lower()
        if normalised not in cls._allowed:
            raise ValueError(
                f"Unknown exchange '{value}'. Supported exchanges: {', '.join(sorted(cls._allowed))}."
            )
        instance = str.__new__(cls, normalised)
        instance.value = normalised
        return instance

    def __repr__(self) -> str:  # pragma: no cover - representational sugar
        return f"ExchangeName('{self.value}')"


class ExchangeCredentials(BaseModel):
    api_key: SecretStr = Field(..., min_length=1)
    api_secret: SecretStr = Field(..., min_length=1)
    passphrase: Optional[SecretStr] = Field(None, min_length=1)

    def signing_params(self) -> Dict[str, str]:
        params = {
            "api_key": self.api_key.get_secret_value(),
            "api_secret": self.api_secret.get_secret_value(),
        }
        if self.passphrase is not None:
            params["passphrase"] = self.passphrase.get_secret_value()
        return params


class ExchangeSettings(BaseModel):
    bybit: ExchangeCredentials
    okx: ExchangeCredentials
    gate: ExchangeCredentials

    @root_validator
    def _validate_okx_credentials(cls, values: Dict[str, ExchangeCredentials]) -> Dict[str, ExchangeCredentials]:
        okx_credentials = values.get("okx")
        if okx_credentials and okx_credentials.passphrase is None:
            raise ValueError("EXCHANGES__OKX__PASSPHRASE must be provided")
        return values


class DexSettings(BaseModel):
    rpc_url: AnyUrl
    chain_id: PositiveInt
    wallet_private_key: SecretStr = Field(..., min_length=32)


class StrategySettings(BaseModel):
    entry_threshold: PositiveFloat = Field(0.01, description="Entry threshold as a decimal fraction.")
    exit_threshold: PositiveFloat = Field(0.005, description="Exit threshold as a decimal fraction.")
    max_position_risk: PositiveFloat = Field(1000.0, description="Maximum notional exposure per position.")

    @root_validator
    def exit_not_greater_than_entry(cls, values: Dict[str, float]) -> Dict[str, float]:
        entry = values.get("entry_threshold")
        exit_threshold = values.get("exit_threshold")
        if entry is not None and exit_threshold is not None and exit_threshold > entry:
            raise ValueError("exit_threshold cannot exceed entry_threshold")
        return values


class Settings(BaseSettings):
    environment: str = Field("development", env="APP_ENV")
    exchanges: ExchangeSettings
    dex: DexSettings
    strategy: StrategySettings = Field(default_factory=StrategySettings)

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        env_nested_delimiter = "__"
        case_sensitive = False

    @classmethod
    def from_env_file(cls, env_file: Union[str, Path, None]) -> "Settings":
        kwargs = {}
        if env_file is not None:
            kwargs["_env_file"] = str(env_file)
        return cls(**kwargs)


def _format_config_message(exc: ValidationError) -> str:
    errors = exc.errors()
    missing = _extract_missing(errors)
    other_messages = _extract_other_errors(errors)

    parts: List[str] = []
    if missing:
        missing_vars = ", ".join(sorted(_loc_to_env_path(path) for path in missing))
        parts.append(f"Missing configuration values for: {missing_vars}")
    if other_messages:
        parts.extend(other_messages)
    return "; ".join(parts) or "Unable to load configuration"


def _extract_missing(errors: Sequence[Dict[str, Union[str, Sequence[Union[str, int]]]]]) -> List[Tuple[str, ...]]:
    missing_paths: List[Tuple[str, ...]] = []
    for error in errors:
        if error.get("type") == "value_error.missing":
            loc = tuple(str(segment) for segment in error.get("loc", ()))
            missing_paths.append(loc)
    return missing_paths


def _extract_other_errors(errors: Sequence[Dict[str, Union[str, Sequence[Union[str, int]]]]]) -> List[str]:
    messages: List[str] = []
    for error in errors:
        if error.get("type") != "value_error.missing":
            loc = ".".join(str(segment) for segment in error.get("loc", ()))
            msg = error.get("msg", "Invalid value")
            messages.append(f"{loc}: {msg}" if loc else msg)
    return messages


def _loc_to_env_path(path: Tuple[str, ...]) -> str:
    return "__".join(part.upper() for part in path)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        message = _format_config_message(exc)
        raise SettingsError(message) from exc


def get_exchange_credentials(exchange: Union[str, ExchangeName]) -> ExchangeCredentials:
    exchange_name = ExchangeName(exchange)
    settings = get_settings()
    return getattr(settings.exchanges, str(exchange_name))


def get_exchange_signing_params(exchange: Union[str, ExchangeName]) -> Dict[str, str]:
    credentials = get_exchange_credentials(exchange)
    return credentials.signing_params()
