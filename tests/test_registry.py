from __future__ import annotations

from pathlib import Path

from app.services.registry import DocRegistry


def test_registry_scans_manifest_tree(manifest_docs_root: Path) -> None:
    registry = DocRegistry([manifest_docs_root], ignored_paths=["__pycache__"])
    registry.scan()

    assert len(registry.all_modules) == 1
    assert registry.get_first_doc_id() == "core/intro"
    assert registry.resolve("core/arch") is not None
    assert registry.nav_tree[0].name == "Core"
    assert registry.nav_tree[0].children[0].name == "Systems"


def test_registry_auto_discovery_without_manifest(tmp_path: Path) -> None:
    docs_root = tmp_path / "AutoDocs"
    mod_dir = docs_root / "Gameplay"
    mod_dir.mkdir(parents=True)
    (mod_dir / "01_flow.md").write_text("# Flow", encoding="utf-8")
    (mod_dir / "02_rules.md").write_text("# Rules", encoding="utf-8")

    registry = DocRegistry([docs_root], ignored_paths=[])
    registry.scan()

    modules = registry.all_modules
    assert len(modules) == 1
    assert modules[0].title == "Gameplay"
    assert len(modules[0].chapters) == 2
