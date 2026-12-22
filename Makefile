.PHONY: check full site

PYTHON ?= python

# Fast checks: lint, format, types, tests and the forge pins (exact commits with a tag comment;
# the tests check pyproject.toml, whose quoted pin coreforge 0.7.0's check-pins misreads).
check:
	$(PYTHON) -m ruff check src tests
	$(PYTHON) -m ruff format --check src tests
	$(PYTHON) -m mypy
	$(PYTHON) -m pytest -q
	$(PYTHON) -m coreforge check-pins requirements-site.txt .github/workflows/*.yml

# The installed package answers: version and an offline status of this repository.
full: check
	$(PYTHON) -m mediaforge --version
	$(PYTHON) -m mediaforge status --offline

# The documentation site, as the pages workflow builds it (needs requirements-site.txt installed
# and Quarto on the PATH); the site is written to _docsite/_site.
site:
	$(PYTHON) -m docsite fetch-project
	$(PYTHON) -m docsite build
	$(PYTHON) -m docsite check
	quarto render _docsite
