test: test-app test-remote test-extensions

test-app:
	cd app && uv run pytest

test-remote:
	cd remote && pnpm test

# test-extensions:

# 	cd extensions/sdk &&

.PHONY: test test-app test-remote test-extensions
