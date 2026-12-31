.PHONY: check style types tests format

# Run everything CI runs. `make -j3 check` runs the three parts at the same time.
check: style types tests

style:
	uv run ruff format --check
	uv run ruff check

types:
	uv run mypy

tests:
	uv run pytest -q -n 4

format:
	uv run ruff format
	uv run ruff check --fix
