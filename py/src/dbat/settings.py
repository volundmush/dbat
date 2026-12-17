"""The server process's own settings (PORT_HISTORY.md §8.22), apart from the game's configuration that cedit edits
(etc/config): where it listens, its data folder, its log, its database, its web port.

Each comes from, strongest first: the command line (net/server.py's read_options), a DBAT_* environment variable
(DBAT_WEB_PORT, DBAT_DATA_DIR...), then dbat.toml in the folder the server starts in (or the file DBAT_SETTINGS names).
One none of them sets is None, and the server falls back to etc/config's value (the data folder and the log file), then
to the built-in default. Paths are relative to the folder the server starts in. A copyover starts the new process in
that folder with the same environment, so it reads the same settings."""

from __future__ import annotations

import ipaddress
import os
import tomllib
from typing import Annotated, ClassVar, Self

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

from dbat.net.web_port import WebOptions

__all__ = ["SETTINGS_FILE", "FileSettings", "ServerSettings", "SettingsError", "load_settings"]

SETTINGS_FILE = "dbat.toml"


class SettingsError(Exception):
    """Settings the server can't start with: what's wrong, to be told before it boots."""


class FileSettings(BaseSettings):
    """A process's settings: the environment's, over a TOML file's."""

    default_file: ClassVar[str]  # in the folder the process starts in
    file_variable: ClassVar[str]  # the environment variable that names another

    @classmethod
    def file(cls) -> str:
        return os.environ.get(cls.file_variable) or cls.default_file

    @classmethod
    def load(cls) -> Self:
        """The settings; SettingsError if they can't be used."""
        named = os.environ.get(cls.file_variable)
        if named and not os.path.isfile(named):
            raise SettingsError(f"{cls.file_variable} names {named}, which isn't a file")
        try:
            return cls()
        except ValidationError as e:
            problems = "; ".join(": ".join((*(str(p) for p in err["loc"]), err["msg"])) for err in e.errors())
            raise SettingsError(f"{cls.file()} or {cls.model_config.get('env_prefix')}*: {problems}") from e
        except tomllib.TOMLDecodeError as e:
            raise SettingsError(f"{cls.file()}: {e}") from e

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
        return init_settings, env_settings, TomlConfigSettingsSource(settings_cls, toml_file=cls.file())


class ServerSettings(FileSettings):
    model_config = SettingsConfigDict(env_prefix="DBAT_", extra="forbid")
    default_file = SETTINGS_FILE
    file_variable = "DBAT_SETTINGS"

    data_dir: str | None = None  # etc/config's DFLT_DIR
    log_file: str | None = None  # etc/config's LOGNAME (empty: stderr)
    log_json: str | None = None  # a second log, one JSON object a line, for log tools; none by default
    database: str | None = None  # the accounts' SQLite file; dbat.sqlite3 in the data folder by default
    web_port: Annotated[int, Field(ge=1, le=65535)] | None = None  # 4080 by default
    web_ip: str | None = None  # the address the web port listens on; this machine only by default
    tls_cert: str | None = None  # a certificate and its key (PEM files) make the web port wss://
    tls_key: str | None = None
    trusted_proxies: str | None = None  # the proxies whose word is taken for where a client is; this machine
    # by default, for the Portal (empty: none)

    @model_validator(mode="before")
    @classmethod
    def _telnet_is_the_portals(cls, values: dict[str, object]) -> dict[str, object]:
        gone = [key for key in ("port", "bind_ip") if key in values]
        if gone:
            raise ValueError(f"{' and '.join(gone)} can go: telnet is the Portal's now, with settings in portal.toml")
        return values

    @field_validator("trusted_proxies")
    @classmethod
    def _are_networks(cls, value: str | None) -> str | None:
        for one in (value or "").split(","):
            if one.strip():
                ipaddress.ip_network(one.strip())
        return value

    @model_validator(mode="after")
    def _cert_with_key(self) -> Self:
        if bool(self.tls_cert) != bool(self.tls_key):
            raise ValueError("tls_cert and tls_key go together")
        return self

    def web(self) -> WebOptions:
        """The web port's options: the files' paths in full, as the server changes folder."""
        trusted = self.trusted_proxies if self.trusted_proxies is not None else WebOptions.trusted_proxies
        return WebOptions(
            self.web_port if self.web_port is not None else WebOptions.port,
            self.web_ip if self.web_ip is not None else WebOptions.ip,
            os.path.abspath(self.tls_cert) if self.tls_cert else None,
            os.path.abspath(self.tls_key) if self.tls_key else None,
            ",".join(one.strip() for one in (trusted or "").split(",") if one.strip()) or None,
        )


def load_settings() -> ServerSettings:
    """The server's settings, from the environment and the settings file; SettingsError if they can't be used."""
    return ServerSettings.load()
