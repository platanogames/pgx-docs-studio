from __future__ import annotations

import json
from pathlib import Path

import pytest


@pytest.fixture
def manifest_docs_root(tmp_path: Path) -> Path:
    root = tmp_path / "DocsRoot"
    modules_dir = root / "Modules" / "Core"
    modules_dir.mkdir(parents=True)

    (root / "pgxdocs.manifest.json").write_text(
        json.dumps(
            {
                "id": "pgx",
                "title": "PGX",
                "version": "1.0",
                "modules_dir": "Modules",
                "modules": ["Core"],
            }
        ),
        encoding="utf-8",
    )

    (modules_dir / "module.manifest.json").write_text(
        json.dumps(
            {
                "id": "core",
                "title": "Core / Systems",
                "order": 1,
                "chapters": [
                    {"id": "intro", "title": "Intro", "file": "00_Intro.md"},
                    {"id": "arch", "title": "Architecture", "file": "01_Architecture.md"},
                ],
            }
        ),
        encoding="utf-8",
    )

    (modules_dir / "00_Intro.md").write_text("# Intro\n\nHello", encoding="utf-8")
    (modules_dir / "01_Architecture.md").write_text("# Architecture\n\nWorld", encoding="utf-8")
    return root
