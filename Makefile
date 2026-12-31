.PHONY: check format

# Run everything CI runs.
check:
	uv run ruff format --check
	uv run ruff check
	uv run mypy
	uv run pytest -q

format:
	uv run ruff format
	uv run ruff check --fix
