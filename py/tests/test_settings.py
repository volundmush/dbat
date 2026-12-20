"""The server's own settings (dbat/settings.py, PORT_HISTORY.md §8.22): the order they're taken in (the command line,
then DBAT_*, then dbat.toml, then etc/config, then the default), DBAT_SETTINGS, the errors that stop the server before
it boots, and that none of them reaches etc/config through a cedit save. Python's own checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from dbat.database.engine import DATABASE_FILE, open_database
from dbat.database.world import SqlWorld
from dbat.entities.game_world import game_world_create
from dbat.net import server
from dbat.net.web_port import WebOptions
from dbat.olc.cedit import save_config
from dbat.settings import ServerSettings, SettingsError, load_settings
from dbat.storage.world_files import write_game_files

_KEYS = ("PORT", "BIND_IP", "DATA_DIR", "LOG_FILE", "LOG_JSON", "SETTINGS", "WEB_PORT", "WEB_IP", "DATABASE",
         "TLS_CERT", "TLS_KEY", "TRUSTED_PROXIES")  # fmt: skip


@pytest.fixture(autouse=True)
def _clean(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """No DBAT_* from the shell, and a folder with no dbat.toml"""
    for key in _KEYS:
        monkeypatch.delenv(f"DBAT_{key}", raising=False)
    monkeypatch.chdir(tmp_path)


def _toml(tmp_path: Path, text: str, monkeypatch: pytest.MonkeyPatch | None = None) -> Path:
    """A settings file: dbat.toml in the folder, or (given monkeypatch) another file DBAT_SETTINGS names"""
    path = tmp_path / ("dbat.toml" if monkeypatch is None else "elsewhere.toml")
    path.write_text(text)
    if monkeypatch is not None:
        monkeypatch.setenv("DBAT_SETTINGS", str(path))
    return path


def _launch(args: list[str] | None = None):
    """main()'s order: etc/config (here, the defaults, with a port and folder of its own), the settings, the line"""
    g = game_world_create()
    g.config_info.operation.DFLT_PORT = 1280
    g.config_info.operation.DFLT_DIR = "config-dir"
    g.config_info.operation.LOGNAME = "config.log"
    launch = server.launch_options(g, "dbat", load_settings())
    server.read_options(["dbat", *(args or [])], launch)
    return g, launch


def test_etc_config_with_nothing_set() -> None:
    _, launch = _launch()
    assert (launch.dir, launch.log_file) == ("config-dir", "config.log")


def test_the_toml_over_etc_config(tmp_path: Path) -> None:
    _toml(tmp_path, 'data_dir = "toml-dir"\nlog_file = "toml.log"\n')
    _, launch = _launch()
    assert (launch.dir, launch.log_file) == ("toml-dir", "toml.log")


def test_the_environment_over_the_toml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _toml(tmp_path, 'data_dir = "toml-dir"\nlog_file = "toml.log"\n')
    monkeypatch.setenv("DBAT_DATA_DIR", "env-dir")
    monkeypatch.setenv("DBAT_LOG_FILE", "env.log")
    _, launch = _launch()
    assert (launch.dir, launch.log_file) == ("env-dir", "env.log")


def test_the_command_line_over_everything(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _toml(tmp_path, 'data_dir = "toml-dir"\nlog_file = "toml.log"\n')
    _, launch = _launch(["-d", "line-dir", "-o", "line.log", "4300"])
    assert (launch.dir, launch.log_file) == ("line-dir", "line.log")


def test_an_empty_log_file_is_stderr(tmp_path: Path) -> None:
    _toml(tmp_path, 'log_file = ""\n')  # set, so etc/config's isn't used
    _, launch = _launch()
    assert launch.log_file == ""


def test_dbat_settings_names_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _toml(tmp_path, "web_port = 4100\n")  # passed over: DBAT_SETTINGS names another
    _toml(tmp_path, 'web_port = 4500\nweb_ip = "127.0.0.2"\nlog_json = "log/game.jsonl"\n', monkeypatch)
    settings = load_settings()
    assert (settings.web_port, settings.web_ip, settings.log_json) == (4500, "127.0.0.2", "log/game.jsonl")


def test_dbat_settings_missing_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DBAT_SETTINGS", str(tmp_path / "nowhere.toml"))
    with pytest.raises(SettingsError, match="isn't a file"):
        load_settings()


def test_the_web_port_with_nothing_set() -> None:
    """Good for a Portal on this machine"""
    assert load_settings().web() == WebOptions(4080, "127.0.0.1", None, None, "127.0.0.1")


def test_no_proxy_trusted(tmp_path: Path) -> None:
    _toml(tmp_path, 'trusted_proxies = ""\n')
    assert load_settings().web().trusted_proxies is None


def test_the_web_port(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _toml(tmp_path, "web_port = 4081\n")
    assert load_settings().web() == WebOptions(4081)
    _toml(tmp_path, 'web_port = 4080\nweb_ip = ""\ntls_cert = "c.pem"\ntls_key = "/k.pem"\n')
    monkeypatch.setenv("DBAT_TRUSTED_PROXIES", "10.0.0.0/8, ::1")
    expected = WebOptions(4080, "", str(tmp_path / "c.pem"), "/k.pem", "10.0.0.0/8,::1")
    assert load_settings().web() == expected


def test_no_file_is_fine() -> None:
    assert load_settings() == ServerSettings()


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("prot = 4000\n", "prot: Extra inputs are not permitted"),
        ("web_port = 70000\n", "web_port: Input should be less than or equal to 65535"),
        ("port = 1280\n", "port can go: telnet is the Portal's now"),
        ('port = 1280\nbind_ip = ""\n', "port and bind_ip can go"),
        ('driver = "poll"\n', "driver: Extra inputs are not permitted"),  # (gone since S4)
        ("web_port = 0\n", "web_port: Input should be greater than or equal to 1"),
        ('web_port = 4080\ntls_cert = "c.pem"\n', "tls_cert and tls_key go together"),
        ('tls_key = "k.pem"\n', "tls_cert and tls_key go together"),
        ('trusted_proxies = "10.0.0.1, *"\n', "trusted_proxies: Value error"),
        ("web_port = \n", "dbat.toml: "),  # not TOML
    ],
)
def test_bad_settings_stop_the_server(tmp_path: Path, text: str, said: str) -> None:
    _toml(tmp_path, text)
    with pytest.raises(SettingsError, match=said):
        load_settings()


def test_a_bad_environment_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DBAT_WEB_PORT", "lots")
    with pytest.raises(SettingsError, match="web_port: Input should be a valid integer"):
        load_settings()


def test_main_says_so_and_exits(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _toml(tmp_path, "web_port = 0\n")
    with pytest.raises(SystemExit) as stopped:
        server.main(["dbat"])
    assert stopped.value.code == 1
    assert capsys.readouterr().err.startswith("SYSERR: dbat.toml or DBAT_*: web_port: ")


def test_never_into_etc_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A cedit save writes the configuration as it is: what came from the settings or the line isn't in it"""
    _toml(tmp_path, 'data_dir = "toml-dir"\nlog_file = "toml.log"\n')
    g, launch = _launch(["-o", "line.log", "4300"])
    assert launch.log_file == "line.log"
    g.world_store = SqlWorld(open_database(str(tmp_path / DATABASE_FILE)))
    try:
        assert save_config(g)
        write_game_files(g.world_store, tmp_path)  # (as dbat.export writes it)
    finally:
        g.world_store.close()
    saved = (tmp_path / "etc/config").read_text()
    assert "DFLT_PORT = 1280\n" in saved and "DFLT_DIR = config-dir\n" in saved and "LOGNAME = config.log\n" in saved
    for set_here in ("4100", "4300", "toml-dir", "toml.log", "line.log", "127.0.0.1"):
        assert set_here not in saved
