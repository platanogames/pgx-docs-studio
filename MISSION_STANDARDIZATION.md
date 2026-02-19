# Mission Report: Project Standardization & Metadata
**Auditor:** Gemini CLI
**Target:** PGX Docs Studio
**Priority:** High

## 1. Objective
Modernize the project structure by migrating to standard Python packaging tools and adding essential open-source metadata for a professional GitHub launch.

## 2. Current State
- Dependencies managed via `requirements.txt`.
- No standard project metadata (`pyproject.toml` is missing).
- No LICENSE file.
- Project name and versioning are only defined in `app/config.py`.

## 3. Requirements for the Execution Agent

### 3.1 Create `pyproject.toml`
Migrate from `requirements.txt` to a PEP 621 compliant `pyproject.toml`.
- **Build System:** Use `setuptools` or `hatchling`.
- **Metadata:**
  - Name: `pgx-docs-studio`
  - Version: `0.1.0`
  - Description: "A professional local documentation viewer with diagram support and full-text search."
  - Authors: (To be filled by user or placeholder)
  - Dependencies: Copy from current `requirements.txt`.
- **Tools Configuration:** Include sections for `ruff` and `pytest`.

### 3.2 Licensing
- Add an **MIT License** (standard choice for this type of tool).
- Ensure the header of the LICENSE file is correctly formatted.

### 3.3 Dependency Cleanup
- Consolidate dependencies.
- Separate `dependencies` from `optional-dependencies` (e.g., development tools like `pytest`, `ruff`).

## 4. Implementation Steps
1. Parse `requirements.txt`.
2. Generate `pyproject.toml` in the project root.
3. Remove `requirements.txt` once validated.
4. Create `LICENSE` file.
5. Update `app/config.py` to optionally read version from package metadata (optional but recommended).

---
**Verification:** Run `pip install -e .` and verify that the package is correctly installed in the venv.
