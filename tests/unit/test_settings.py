import pytest

from miva_common.settings import DEV_SECRET, Settings, SettingsError


def test_defaults_are_safe_for_development() -> None:
    s = Settings.from_env({})
    assert s.env == "development"
    assert s.data_region == "in"
    assert s.recordings_enabled is False
    assert s.is_production is False


def test_reads_and_normalises_env_values() -> None:
    s = Settings.from_env(
        {
            "MIVA_ENV": " Test ",
            "MIVA_LOG_LEVEL": "debug",
            "MIVA_DATA_REGION": "GLOBAL",
            "MIVA_RECORDINGS_ENABLED": "yes",
        }
    )
    assert (s.env, s.log_level, s.data_region, s.recordings_enabled) == (
        "test",
        "DEBUG",
        "global",
        True,
    )


@pytest.mark.parametrize(
    "environ",
    [
        {"MIVA_ENV": "staging"},
        {"MIVA_LOG_LEVEL": "TRACE"},
        {"MIVA_DATA_REGION": "us"},
        {"MIVA_RECORDINGS_ENABLED": "maybe"},
    ],
)
def test_rejects_invalid_values(environ: dict[str, str]) -> None:
    with pytest.raises(SettingsError):
        Settings.from_env(environ)


def test_production_rejects_dev_secret() -> None:
    with pytest.raises(SettingsError, match="MIVA_SECRET_KEY"):
        Settings.from_env({"MIVA_ENV": "production", "MIVA_SECRET_KEY": DEV_SECRET})


def test_production_rejects_short_secret() -> None:
    with pytest.raises(SettingsError, match="MIVA_SECRET_KEY"):
        Settings.from_env({"MIVA_ENV": "production", "MIVA_SECRET_KEY": "short"})


def test_production_rejects_debug_logging() -> None:
    with pytest.raises(SettingsError, match="DEBUG"):
        Settings.from_env(
            {"MIVA_ENV": "production", "MIVA_SECRET_KEY": "x" * 40, "MIVA_LOG_LEVEL": "DEBUG"}
        )


def test_production_accepts_strong_config() -> None:
    s = Settings.from_env({"MIVA_ENV": "production", "MIVA_SECRET_KEY": "x" * 40})
    assert s.is_production
