.PHONY: check fix test build

check:
	uv run --locked ruff check .
	uv run --locked ruff format --check .
	uv run --locked ty check

fix:
	uv run --locked ruff check --fix .
	uv run --locked ruff format .
	$(MAKE) check

test: check
	PYTHONTZPATH="" uv run --locked pytest -q

build: test
	uv build --no-build-logs
