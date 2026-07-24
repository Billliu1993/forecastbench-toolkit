.PHONY: check fix test build release-check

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

release-check:
	@if [ -z "$(RELEASE_VERSION)" ]; then \
		echo "ERROR: RELEASE_VERSION is required (example: make release-check RELEASE_VERSION=0.1.0)." >&2; \
		exit 1; \
	fi
	@package_version="$$(uv run --locked python -c 'from pathlib import Path; import tomllib; print(tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]["version"])')"; \
	version_status=$$?; \
	if [ "$$version_status" -ne 0 ]; then \
		exit "$$version_status"; \
	fi; \
	if [ "$(RELEASE_VERSION)" != "$$package_version" ]; then \
		echo "ERROR: RELEASE_VERSION $(RELEASE_VERSION) does not match package version $$package_version; run 'uv version $(RELEASE_VERSION)' or pass the matching version." >&2; \
		exit 1; \
	fi
	$(MAKE) build
