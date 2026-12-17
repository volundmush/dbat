"""The Portal's settings (PORT_HISTORY.md §8.26): DBAT_PORTAL_* environment variables (DBAT_PORTAL_PORT...), then
portal.toml in the folder it starts in, or the file DBAT_PORTAL_SETTINGS names, then the defaults here. Paths are
relative to that folder."""

from __future__ import annotations

from typing import Annotated, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import SettingsConfigDict

from dbat.settings import FileSettings

__all__ = ["PortalSettings"]

type Port = Annotated[int, Field(ge=1, le=65535)]


class PortalSettings(FileSettings):
    model_config = SettingsConfigDict(env_prefix="DBAT_PORTAL_", extra="forbid")
    default_file = "portal.toml"
    file_variable = "DBAT_PORTAL_SETTINGS"

    port: Port = 1280  # telnet's
    bind_ip: str = ""  # the address both ports listen on (empty: every address)
    tls_port: Port | None = None  # telnet over TLS; none: no such port
    tls_cert: str | None = None  # its certificate and key, PEM files
    tls_key: str | None = None
    server_url: str = "http://127.0.0.1:4080"  # the game server's web port
    log_file: str | None = None  # none: stderr
    log_json: str | None = None  # a second log, one JSON object a line
    max_clients: Annotated[int, Field(ge=1)] = 300  # connected at once
    hold_time: Annotated[int, Field(ge=0)] = 600  # the seconds players are kept while the game server is away

    @field_validator("server_url")
    @classmethod
    def _is_a_site(cls, value: str) -> str:
        url = urlsplit(value)
        if url.scheme not in ("http", "https") or not url.hostname or url.path.strip("/") or url.query or url.fragment:
            raise ValueError("should be http://address:port, or https://")
        if url.port == 0:  # (a port that is no number is an error of urlsplit's own)
            raise ValueError("should have a port from 1 to 65535")
        return value.rstrip("/")

    @model_validator(mode="after")
    def _tls_whole(self) -> Self:
        if not bool(self.tls_port) == bool(self.tls_cert) == bool(self.tls_key):
            raise ValueError("tls_port, tls_cert and tls_key go together")
        if self.tls_port == self.port:
            raise ValueError("port and tls_port are the same")
        return self
