import pytest

from lambda_auth.settings import Settings


def test_settings_default_to_warning_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LOG_LEVEL", raising=False)

    settings = Settings.from_environment()

    assert settings.log_level == "WARNING"
    assert settings.jwt_ttl_seconds == 900
    assert not settings.auth_configured


def test_settings_normalize_allowed_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "info")

    assert Settings.from_environment().log_level == "INFO"


def test_settings_reject_invalid_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "TRACE")

    with pytest.raises(ValueError, match="LOG_LEVEL"):
        Settings.from_environment()


def test_settings_load_auth_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OS_SERVICE_URL", "http://os.test/hml/os-service")
    monkeypatch.setenv("OS_INTERNAL_TOKEN_PARAMETER", "/app/token")
    monkeypatch.setenv("PATH_PREFIX", "/hml")
    monkeypatch.setenv("JWT_ISSUER", "https://auth.example.invalid")
    monkeypatch.setenv("JWT_AUDIENCE", "auto-shop-api")
    monkeypatch.setenv("JWT_TTL_SECONDS", "600")
    monkeypatch.setenv("JWT_KID", "test-key")
    monkeypatch.setenv("JWT_KMS_KEY_ID", "test-kms-key")
    monkeypatch.setenv("AWS_REGION", "us-east-1")

    settings = Settings.from_environment()

    assert settings.jwt_ttl_seconds == 600
    assert settings.auth_configured
    assert settings.os_service_url == "http://os.test/hml/os-service"
    assert settings.internal_token_parameter == "/app/token"
    assert settings.path_prefix == "/hml"


@pytest.mark.parametrize("value", ["zero", "0", "901"])
def test_settings_reject_invalid_or_overlong_ttl(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    monkeypatch.setenv("JWT_TTL_SECONDS", value)

    with pytest.raises(ValueError, match="JWT_TTL_SECONDS"):
        Settings.from_environment()
