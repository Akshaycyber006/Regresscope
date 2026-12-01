# Regresscope

**Dependency Upgrade Impact Analysis for Python Projects**

Regresscope is an open-source Python tool designed to help developers understand dependency relationships and investigate potential regressions caused by dependency upgrades.

Instead of treating an upgrade as a simple version change, Regresscope aims to connect dependency changes with test outcomes and supporting evidence.

## Features

Available from the command line today:

- **Project scanning** (`regresscope analyze`): detect dependencies from `pyproject.toml` and `requirements.txt`.
- **Dependency graph** (`regresscope graph`): explore the packages installed in the environment Regresscope runs in.
- **Upgrade impact comparison** (`regresscope compare`): build isolated baseline and candidate environments, install the upgrade last and verify the installed version, run your pytest suite in both, and report:
  - regressions (passed before, failed or errored now),
  - test modules that stop importing (reported as regressions of every test they contained),
  - tests that passed before but are now skipped,
  - recovered tests, plus full per-environment package snapshots in `comparison.json`.

Available as importable library modules, not yet wired into the CLI:

- `regresscope.attribution`: associate regressions with dependency changes (never claims causation).
- `regresscope.ledger`: evidence ledger with schema validation and atomic saves.
- `regresscope.reporter`: JSON and HTML report generation.
- `regresscope.upgrade`: exact-version installs with verification and snapshots.

## Installation

```bash
git clone https://github.com/Akshaycyber006/Regresscope.git
cd Regresscope

python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
```

Install:

```bash
python -m pip install -e ".[dev]"
```

## Usage

### 1. Initialize Regresscope

```bash
regresscope init
```

### 2. Analyze project dependencies

```bash
regresscope analyze
```

### 3. Generate dependency graph

```bash
regresscope graph
```

### 4. Compare dependency upgrade impact

```bash
regresscope compare --package requests --version 2.32.0
```

The comparison command should be used only after verifying the relevant project and environment configuration.

Installing your project and running its tests executes your project's code. Virtual environments are not security sandboxes.

**Exit codes for `regresscope compare`:**

| Code | Meaning |
|------|---------|
| 0 | Analysis completed, no regressions |
| 1 | Analysis completed, regressions or import failures found |
| 2 | Analysis could not be completed (see the message on stderr) |

This makes it usable in CI: a non-zero exit fails the build.

## Technology Stack

- Python 3.11+
- Packaging
- Rich
- pytest
- setuptools

## Development

Run tests:

```bash
pytest -v
```

Run lint checks:

```bash
ruff check src tests
```

## Project Structure

```text
Regresscope/
├── src/
│   └── regresscope/
│       ├── scanner.py
│       ├── graph.py
│       ├── environment.py
│       ├── runner.py
│       ├── comparator.py
│       ├── evidence.py
│       ├── pipeline.py
│       ├── upgrade.py
│       ├── attribution.py
│       ├── ledger.py
│       ├── reporter.py
│       ├── cli.py
│       └── py.typed
├── tests/
├── .github/workflows/ci.yml
├── pyproject.toml
├── README.md
└── LICENSE
```

## Limitations

- `compare` runs the suite once per environment, so a flaky test can look like a regression.
- Both environments install the project without its optional extras; suites that need extra test plugins must declare them as project dependencies.

- Dependency changes associated with a regression are not automatically proof of causation.
- Reproducibility depends on controlled dependency resolution and environment snapshots.
- Virtual environments are not security sandboxes.
- The project is currently in alpha development.

## Roadmap

- Reproducible dependency snapshots.
- Stronger direct and transitive dependency impact analysis.
- Controlled upgrade and rollback experiments.
- Repeated test execution for flaky-test detection.
- Improved regression localization.
- More detailed evidence-backed reports.

## License

Released under the MIT License.

## Contributing

Issues, bug reports and contributions are welcome.

**Repository:** https://github.com/Akshaycyber006/Regresscope
