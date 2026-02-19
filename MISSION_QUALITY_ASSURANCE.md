# Mission Report: Quality Assurance & Tooling
**Auditor:** Gemini CLI
**Target:** PGX Docs Studio
**Priority:** Medium-High

## 1. Objective
Establish a robust testing and linting environment to ensure code quality and prevent regressions during future development.

## 2. Current State
- No automated tests (`tests/` directory is missing).
- No linting or formatting configuration.
- `.gitignore` is present but needs review for cache/temp files.

## 3. Requirements for the Execution Agent

### 3.1 Testing Suite (Pytest)
- Create a `tests/` directory.
- Implement unit tests for core services:
  - `DocRegistry`: Test manifest scanning and tree building.
  - `DocLoader`: Test markdown reading and metadata extraction.
  - `Renderer`: Test HTML conversion and diagram block parsing.
- Use `pytest-asyncio` for testing FastAPI endpoints.

### 3.2 Linting & Formatting (Ruff)
- Integrate `ruff` as the primary linter and formatter.
- Configure `ruff` in `pyproject.toml`:
  - Target version: `py311`.
  - Enable rules: `E` (Error), `F` (Pyflakes), `I` (Isort), `UP` (Pyupgrade), `N` (Naming).

### 3.3 GitHub Actions (CI)
- Create `.github/workflows/ci.yml`.
- Define a job that:
  - Runs on `ubuntu-latest`.
  - Installs dependencies.
  - Runs `ruff check .`.
  - Runs `pytest`.

### 3.4 `.gitignore` Update
- Ensure the following are ignored:
  - `.pgxdocs/cache/` (Generated assets)
  - `*.db` (SQLite search index)
  - `.env` (Local secrets)
  - `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`

## 4. Implementation Steps
1. Configure `ruff` in `pyproject.toml`.
2. Run `ruff format .` and `ruff check --fix .` on the entire codebase.
3. Scaffold the `tests/` directory with an initial `conftest.py`.
4. Create the CI workflow file.

---
**Verification:** Running `pytest` should pass with at least 5 core unit tests. CI should trigger on push.
