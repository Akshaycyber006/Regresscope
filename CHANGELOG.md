# Changelog

All notable changes to this project are documented here.

## [0.1.0] - 2026-12-01

### Fixed
- **Upgrade was silently reverted:** `pytest` was installed after the candidate
  upgrade and could pull the upgraded package back to a newer version, so the
  "candidate" environment was not the candidate. The upgrade is now installed
  last and its installed version is verified.
- **Import failures hidden:** a test module that stops importing no longer
  shows up as "removed tests". Its tests are reported as regressions, and
  `--continue-on-collection-errors` keeps the rest of the suite running.
- **Skipped tests ignored:** tests that go from passed to skipped are now
  reported (`newly_skipped`).
- **Empty error messages:** pytest writes diagnostics to stdout; failures now
  include stdout and stderr.
- `regresscope compare` now returns meaningful exit codes (0, 1, 2) and writes
  errors to stderr.
- Leftover environments from an interrupted run no longer block future runs.
- `--package` and `--version` are validated before anything reaches pip.
- Timeouts during install or test runs raise clear errors; `TestRunner` always
  returns text output on timeout.
- Malformed JUnit XML raises a clear error.
- `tests/teststest_environment.py` renamed so pytest collects it.

### Added
- Package snapshots and verified upgrade record in `comparison.json`.
- `newly_skipped` and `collection_errors` in comparison results and HTML report.
- Tests for the CLI, pipeline, runner and every bug above (coverage 71% to 89%).
- GitHub Actions CI (Linux and Windows, Python 3.11 to 3.13), `.gitattributes`,
  `py.typed`, stricter ruff rules, coverage configuration.

### Changed
- `pyproject.toml`: SPDX `license = "MIT"` and `license-files`, replacing the deprecated
  table form that setuptools stops supporting after 2027-02-18; build requires
  `setuptools>=77`.
- `regresscope init` creates the `.regresscope` workspace directory.
- `regresscope graph` help text states that it inspects Regresscope's own environment.

### Removed
- Committed `.release-test/` virtualenv and scratch scripts in the repo root.
