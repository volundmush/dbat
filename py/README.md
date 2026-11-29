# dbat (Python)

The Python game server for Dragon Ball Advent Truth. How to run it and its tests is in the
[main README](../README.md); how the port was done, and what comes next, is in [PYTHON_PORT.md](../PYTHON_PORT.md).

```sh
uv sync                 # create .venv with Python 3.15 and the dev tools
uv run pytest           # the quick tests (-m slow for the big case drivers)
uv run ruff check       # lint
uv run ruff format      # format
uv run pyright          # types
```

`tests/reference/` holds the recorded output the tests compare with: re-record it with a driver's `--record` when a
change is meant to change the game's output. `tests/golden/` holds fixtures written by the C++ (`tools/golden.sh`
regenerates them, and `tools/golden.sh --check` confirms they're current). Don't edit either by hand.
