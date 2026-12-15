"""The server's own settings (dbat/settings.py, PYTHON_PORT.md §8.22): the order they're taken in (the command line,
then DBAT_*, then dbat.toml, then etc/config, then the default), DBAT_SETTINGS, the errors that stop the server before
it boots, and that none of them reaches etc/config through a cedit save. Python's own checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from dbat.entities.game_world import game_world_create
from dbat.net import server
from dbat.net.web_port import WebOptions
from dbat.olc.cedit import save_config
from dbat.settings import ServerSettings, SettingsError, load_settings

_KEYS = ("PORT", "BIND_IP", "DATA_DIR", "LOG_FILE", "DRIVER", "LOG_JSON", "SETTINGS", "WEB_PORT", "WEB_IP",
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
    g, launch = _launch()
    assert (g.port, launch.dir, launch.log_file, launch.driver) == (1280, "config-dir", "config.log", "async")


def test_the_toml_over_etc_config(tmp_path: Path) -> None:
    _toml(tmp_path, 'port = 4100\ndata_dir = "toml-dir"\nlog_file = "toml.log"\ndriver = "poll"\n')
    g, launch = _launch()
    assert (g.port, launch.dir, launch.log_file, launch.driver) == (4100, "toml-dir", "toml.log", "poll")


def test_the_environment_over_the_toml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _toml(tmp_path, 'port = 4100\ndata_dir = "toml-dir"\nlog_file = "toml.log"\ndriver = "poll"\n')
    monkeypatch.setenv("DBAT_PORT", "4200")
    monkeypatch.setenv("DBAT_DATA_DIR", "env-dir")
    monkeypatch.setenv("DBAT_LOG_FILE", "env.log")
    monkeypatch.setenv("DBAT_DRIVER", "async")
    g, launch = _launch()
    assert (g.port, launch.dir, launch.log_file, launch.driver) == (4200, "env-dir", "env.log", "async")


def test_the_command_line_over_everything(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _toml(tmp_path, 'port = 4100\ndata_dir = "toml-dir"\nlog_file = "toml.log"\n')
    monkeypatch.setenv("DBAT_PORT", "4200")
    monkeypatch.setenv("DBAT_DRIVER", "async")
    g, launch = _launch(["-d", "line-dir", "-o", "line.log", "-P", "4300"])
    assert (g.port, launch.dir, launch.log_file, launch.driver) == (4300, "line-dir", "line.log", "poll")


def test_an_empty_log_file_is_stderr(tmp_path: Path) -> None:
    _toml(tmp_path, 'log_file = ""\n')  # set, so etc/config's isn't used
    _, launch = _launch()
    assert launch.log_file == ""


def test_dbat_settings_names_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _toml(tmp_path, "port = 4100\n")  # passed over: DBAT_SETTINGS names another
    _toml(tmp_path, 'port = 4500\nbind_ip = "127.0.0.1"\nlog_json = "log/game.jsonl"\n', monkeypatch)
    settings = load_settings()
    assert (settings.port, settings.bind_ip, settings.log_json) == (4500, "127.0.0.1", "log/game.jsonl")


def test_dbat_settings_missing_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DBAT_SETTINGS", str(tmp_path / "nowhere.toml"))
    with pytest.raises(SettingsError, match="isn't a file"):
        load_settings()


def test_no_web_port_unless_one_is_set(tmp_path: Path) -> None:
    _toml(tmp_path, 'web_ip = "0.0.0.0"\n')
    assert load_settings().web() is None


def test_the_web_port(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _toml(tmp_path, "web_port = 4080\n")
    assert load_settings().web() == WebOptions(4080, "127.0.0.1", None, None, None)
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
        ("port = 80\n", "port: Input should be greater than or equal to 1025"),
        ("port = 70000\n", "port: Input should be less than or equal to 65535"),
        ('driver = "uvloop"\n', "driver: Input should be 'async' or 'poll'"),
        ("web_port = 0\n", "web_port: Input should be greater than or equal to 1"),
        ('web_port = 4080\ntls_cert = "c.pem"\n', "tls_cert and tls_key go together"),
        ('tls_key = "k.pem"\n', "tls_cert and tls_key go together"),
        ('trusted_proxies = "10.0.0.1, *"\n', "trusted_proxies: Value error"),
        ("port = \n", "dbat.toml: "),  # not TOML
    ],
)
def test_bad_settings_stop_the_server(tmp_path: Path, text: str, said: str) -> None:
    _toml(tmp_path, text)
    with pytest.raises(SettingsError, match=said):
        load_settings()


def test_a_bad_environment_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DBAT_PORT", "lots")
    with pytest.raises(SettingsError, match="port: Input should be a valid integer"):
        load_settings()


def test_main_says_so_and_exits(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _toml(tmp_path, "port = 80\n")
    with pytest.raises(SystemExit) as stopped:
        server.main(["dbat"])
    assert stopped.value.code == 1
    assert capsys.readouterr().err.startswith("SYSERR: dbat.toml or DBAT_*: port: ")


def test_never_into_etc_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A cedit save writes the configuration as it is: what came from the settings or the line isn't in it"""
    _toml(tmp_path, 'port = 4100\ndata_dir = "toml-dir"\nlog_file = "toml.log"\n')
    monkeypatch.setenv("DBAT_BIND_IP", "127.0.0.1")
    g, launch = _launch(["-o", "line.log", "4300"])
    assert (g.port, launch.log_file) == (4300, "line.log")
    g.config_info.CONFFILE = str(tmp_path / "config")
    assert save_config(g)
    saved = (tmp_path / "config").read_text()
    assert "DFLT_PORT = 1280\n" in saved and "DFLT_DIR = config-dir\n" in saved and "LOGNAME = config.log\n" in saved
    for set_here in ("4100", "4300", "toml-dir", "toml.log", "line.log", "127.0.0.1"):
        assert set_here not in saved
