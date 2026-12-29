.PHONY: ci
ci:
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest
	tmp=$$(mktemp -d) && trap 'rm -rf "$$tmp"' EXIT && \
	git clone -q --depth 1 https://github.com/mpdata-dev/ozon-parser "$$tmp" && \
	uv run python scripts/sync_core.py --check "$$tmp"
