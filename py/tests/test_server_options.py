"""The server's command line (net/server.py, as apps/server/src/main.cpp reads it): each option's effect and what it
prints, the -f pass read before the configuration (and its quirk), and the port. Python's own checks, for the main
loop rewrite (PYTHON_PORT.md §8.18)."""

from __future__ import annotations

import pytest

from dbat.entities.game_world import game_world_create
from dbat.net import server


def _read(args: list[str]):
    g = game_world_create()
    launch = server.LaunchOptions(g, args[0], "lib")
    server.read_options(args, launch)
    return g, launch


def test_each_flag(capsys: pytest.CaptureFixture[str]) -> None:
    g, launch = _read(["dbat", "-m", "-c", "-q", "-r", "-s", "-dmylib", "-o", "my.log", "-C7", "4000"])
    assert (g.mini_mud, g.no_rent_check, g.scheck, g.circle_restrict, g.no_specials) == (1, 1, 1, 1, 1)
    assert g.fCopyOver and g.listener == 7
    assert launch.dir == "mylib"
    assert launch.log_file == "my.log" and not g.config_info.operation.LOGNAME  # never into etc/config
    assert g.port == 4000
    assert capsys.readouterr().out == (
        "Running in minimized mode & with no rent check.\n"
        "Syntax check mode enabled.\n"
        "Quick boot mode -- rent check supressed.\n"
        "Restricting game -- no new players allowed.\n"
        "Suppressing assignment of special routines.\n"
    )


def test_a_and_p_are_still_taken(capsys: pytest.CaptureFixture[str]) -> None:
    """They chose the loop's driver; a server started with one is started again with it by a copyover"""
    for args, asked in (([], False), (["-A"], False), (["-P"], True)):
        g, launch = _read(["dbat", *args, "4000"])
        assert (g.port, launch.poll_asked) == (4000, asked)
    assert capsys.readouterr().out == ""


def test_x_is_gone(capsys: pytest.CaptureFixture[str]) -> None:
    _read(["dbat", "-x"])  # it did nothing (L2, L8): now it's an unknown option, passed over
    assert capsys.readouterr().out == "SYSERR: Unknown option -x in argument string.\n"


def test_a_value_after_its_option() -> None:
    _, launch = _read(["dbat", "-d", "other"])
    assert launch.dir == "other"


def test_unknown_option_passed_over(capsys: pytest.CaptureFixture[str]) -> None:
    g, _ = _read(["dbat", "-z", "-", "-q"])
    assert g.no_rent_check == 1
    assert capsys.readouterr().out.startswith(
        "SYSERR: Unknown option -z in argument string.\nSYSERR: Unknown option -\0 in argument string.\n"
    )


@pytest.mark.parametrize(
    ("args", "said", "code"),
    [
        (["dbat", "-d"], "SYSERR: Directory arg expected after option -d.\n", 1),
        (["dbat", "-o"], "SYSERR: File name to log to expected after option -o.\n", 1),
        (["dbat", "lib"], "Usage: dbat [-c] [-m] [-q] [-r] [-s] [-d pathname] [port #]\n", 1),
        (["dbat", "80"], "SYSERR: Illegal port number 80.\n", 1),
    ],
)
def test_refused(capsys: pytest.CaptureFixture[str], args: list[str], said: str, code: int) -> None:
    with pytest.raises(SystemExit) as e:
        _read(args)
    assert e.value.code == code
    assert capsys.readouterr().out == said


def test_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        _read(["dbat", "-h"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("Usage: dbat [-c] [-m] [-q] [-r] [-s] [-d pathname] [port #]\n")
    assert out.endswith(" Note:         These arguments are 'CaSe SeNsItIvE!!!'\n")


@pytest.mark.parametrize(
    ("args", "conffile"),
    [
        (["dbat", "-fmy.cfg"], "my.cfg"),
        (["dbat", "-q", "-f", "my.cfg", "4000"], "my.cfg"),
        (["dbat", "-d", "lib", "-f", "my.cfg"], "my.cfg"),  # -d's value passed over (L1)
        (["dbat", "-dlib", "-o", "my.log", "-Cx", "-f", "my.cfg"], "my.cfg"),
        (["dbat", "-d", "lib", "4000", "-f", "my.cfg"], ""),  # after the port: not an option
    ],
)
def test_config_pass(args: list[str], conffile: str) -> None:
    g = game_world_create()
    server.read_config_option(g, args)
    assert conffile == g.config_info.CONFFILE


def test_config_pass_missing(capsys: pytest.CaptureFixture[str]) -> None:
    g = game_world_create()
    with pytest.raises(SystemExit):
        server.read_config_option(g, ["dbat", "-f"])
    assert capsys.readouterr().out == "SYSERR: File name to read from expected after option -f.\n"
