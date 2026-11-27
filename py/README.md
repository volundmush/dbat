# dbat (Python)

The Python port of DBAT. The design, the decisions and the plan are in [../PYTHON_PORT.md](../PYTHON_PORT.md).

```sh
uv sync                 # create .venv with Python 3.15 and the dev tools
uv run pytest           # tests, including the golden fixtures
uv run ruff check       # lint
uv run ruff format      # format
uv run pyright          # types
```

`tests/golden/` holds fixtures written by the C++ (`tools/golden.sh` regenerates them, and `tools/golden.sh --check`
confirms they're current). Don't edit them by hand.
