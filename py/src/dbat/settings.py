"""The server process's own settings (PYTHON_PORT.md §8.22), apart from the game's configuration that cedit edits
(etc/config): where it listens, its data folder, its log, its loop driver; later TLS, the web port and the database.

Each comes from, strongest first: the command line (net/server.py's read_options), a DBAT_* environment variable
(DBAT_PORT, DBAT_DATA_DIR...), then dbat.toml in the folder the server starts in (or the file DBAT_SETTINGS names).
One none of them sets is None, and the server falls back to etc/config's value (the port, the bind IP, the data folder
and the log file), then to the built-in default. Paths are relative to the folder the server starts in. A copyover
starts the new process in that folder with the same environment, so it reads the same settings."""

from __future__ import annotations

import os
import tomllib
from typing import Annotated, Literal

from pydantic import Field, ValidationError
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

__all__ = ["SETTINGS_FILE", "ServerSettings", "SettingsError", "load_settings"]

SETTINGS_FILE = "dbat.toml"


class SettingsError(Exception):
    """Settings the server can't start with: what's wrong, to be told before it boots."""


def _settings_file() -> str:
    return os.environ.get("DBAT_SETTINGS") or SETTINGS_FILE


class ServerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DBAT_", extra="forbid")

    port: Annotated[int, Field(ge=1025, le=65535)] | None = None  # etc/config's DFLT_PORT
    bind_ip: str | None = None  # the address to listen on; etc/config's DFLT_IP (empty: every address)
    data_dir: str | None = None  # etc/config's DFLT_DIR
    log_file: str | None = None  # etc/config's LOGNAME (empty: stderr)
    driver: Literal["async", "poll"] | None = None  # the loop's driver; asyncio's by default
    log_json: str | None = None  # a second log, one JSON object a line, for log tools; none by default

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """The environment over the settings file; no .env file, no secrets directory."""
        return init_settings, env_settings, TomlConfigSettingsSource(settings_cls, toml_file=_settings_file())


def load_settings() -> ServerSettings:
    """The settings, from the environment and the settings file; SettingsError if they can't be used."""
    named = os.environ.get("DBAT_SETTINGS")
    if named and not os.path.isfile(named):
        raise SettingsError(f"DBAT_SETTINGS names {named}, which isn't a file")
    try:
        return ServerSettings()
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in e.errors())
        raise SettingsError(f"{_settings_file()} or DBAT_*: {problems}") from e
    except tomllib.TOMLDecodeError as e:
        raise SettingsError(f"{_settings_file()}: {e}") from e
