import pytest

from config.settings import (
    Settings,
    SettingsError,
    get_exchange_signing_params,
    get_settings,
)


REQUIRED_ENV = {
    "EXCHANGES__BYBIT__API_KEY": "bybit-key",
    "EXCHANGES__BYBIT__API_SECRET": "bybit-secret",
    "EXCHANGES__OKX__API_KEY": "okx-key",
    "EXCHANGES__OKX__API_SECRET": "okx-secret",
    "EXCHANGES__OKX__PASSPHRASE": "okx-passphrase",
    "EXCHANGES__GATE__API_KEY": "gate-key",
    "EXCHANGES__GATE__API_SECRET": "gate-secret",
    "DEX__RPC_URL": "https://rpc.example.com",
    "DEX__CHAIN_ID": "1",
    "DEX__WALLET_PRIVATE_KEY": "f" * 64,
}


def apply_env(monkeypatch, env_map):
    for key in set(REQUIRED_ENV) | set(env_map):
        monkeypatch.delenv(key, raising=False)
    for key, value in env_map.items():
        monkeypatch.setenv(key, value)


@pytest.fixture(autouse=True)
def clear_settings_cache():
    from config import settings as settings_module

    settings_module.get_settings.cache_clear()
    yield
    settings_module.get_settings.cache_clear()


def test_settings_load_from_environment(monkeypatch):
    apply_env(monkeypatch, REQUIRED_ENV)

    settings = get_settings()

    assert settings.exchanges.bybit.api_key.get_secret_value() == "bybit-key"
    assert settings.exchanges.okx.passphrase.get_secret_value() == "okx-passphrase"
    assert settings.dex.chain_id == 1
    assert settings.strategy.entry_threshold == pytest.approx(0.01)
    assert settings.strategy.max_position_risk == pytest.approx(1000.0)


def test_strategy_params_are_overridable_via_env(monkeypatch):
    env_map = {
        **REQUIRED_ENV,
        "STRATEGY__ENTRY_THRESHOLD": "0.25",
        "STRATEGY__EXIT_THRESHOLD": "0.1",
        "STRATEGY__MAX_POSITION_RISK": "2500",
    }
    apply_env(monkeypatch, env_map)

    settings = get_settings()

    assert settings.strategy.entry_threshold == pytest.approx(0.25)
    assert settings.strategy.exit_threshold == pytest.approx(0.1)
    assert settings.strategy.max_position_risk == pytest.approx(2500.0)


def test_missing_secret_causes_boot_failure(monkeypatch):
    env_map = {key: value for key, value in REQUIRED_ENV.items() if key != "EXCHANGES__BYBIT__API_SECRET"}
    apply_env(monkeypatch, env_map)

    with pytest.raises(SettingsError) as excinfo:
        get_settings()

    assert "EXCHANGES__BYBIT__API_SECRET" in str(excinfo.value)


def test_exchange_signing_params_helper_returns_plain_values(monkeypatch):
    env_map = {
        **REQUIRED_ENV,
        "EXCHANGES__GATE__PASSPHRASE": "optional-passphrase",
    }
    apply_env(monkeypatch, env_map)

    params = get_exchange_signing_params("okx")

    assert params["api_key"] == "okx-key"
    assert params["api_secret"] == "okx-secret"
    assert params["passphrase"] == "okx-passphrase"
    assert all(not key.startswith("_") for key in params)


def test_settings_can_be_loaded_from_env_file(tmp_path, monkeypatch):
    for key in REQUIRED_ENV:
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / ".env"
    text = "\n".join(f"{key}={value}" for key, value in REQUIRED_ENV.items())
    env_file.write_text(text)

    settings = Settings.from_env_file(env_file)

    assert settings.exchanges.bybit.api_key.get_secret_value() == "bybit-key"
    assert settings.dex.rpc_url == "https://rpc.example.com"
