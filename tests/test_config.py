from src.core.config import Settings


def test_settings_has_defaults() -> None:
    settings = Settings()
    assert settings.environment in ["development", "staging", "production"]
    assert settings.log_level == "INFO"
