"""DocRegistry: scans manifests, builds the navigation tree, maps DocId → path."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.models.doc import ChapterInfo, DocTree, ModuleInfo

log = logging.getLogger("pgxdocs.registry")

# Manifest filenames
ROOT_MANIFEST = "pgxdocs.manifest.json"
MODULE_MANIFEST = "module.manifest.json"


class DocRegistry:
    """Builds and holds the documentation tree from manifest files."""

    def __init__(self, doc_roots: list[Path]) -> None:
        self._doc_roots = doc_roots
        self._trees: list[DocTree] = []
        # DocId → absolute file path
        self._doc_map: dict[str, Path] = {}
        # DocId → ChapterInfo
        self._chapter_map: dict[str, ChapterInfo] = {}
        # module_id → ModuleInfo
        self._module_map: dict[str, ModuleInfo] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def scan(self) -> None:
        """Scan all doc roots and rebuild the tree."""
        self._trees.clear()
        self._doc_map.clear()
        self._chapter_map.clear()
        self._module_map.clear()

        for root in self._doc_roots:
            if not root.is_dir():
                log.warning("Doc root not found: %s", root)
                continue
            tree = self._load_root(root)
            if tree:
                self._trees.append(tree)

        log.info(
            "Registry: %d tree(s), %d module(s), %d doc(s)",
            len(self._trees),
            len(self._module_map),
            len(self._doc_map),
        )

    @property
    def trees(self) -> list[DocTree]:
        return self._trees

    @property
    def all_modules(self) -> list[ModuleInfo]:
        """All modules sorted by order."""
        return sorted(self._module_map.values(), key=lambda m: m.order)

    def resolve(self, doc_id: str) -> Path | None:
        """Resolve a DocId to its absolute file path."""
        return self._doc_map.get(doc_id)

    def get_chapter(self, doc_id: str) -> ChapterInfo | None:
        return self._chapter_map.get(doc_id)

    def get_module(self, module_id: str) -> ModuleInfo | None:
        return self._module_map.get(module_id)

    def get_first_doc_id(self) -> str | None:
        """Return the DocId of the first chapter in the first module."""
        modules = self.all_modules
        if modules and modules[0].chapters:
            return modules[0].chapters[0].doc_id
        return None

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _load_root(self, root: Path) -> DocTree | None:
        manifest_path = root / ROOT_MANIFEST
        if not manifest_path.is_file():
            log.warning("Root manifest not found: %s", manifest_path)
            return None

        data = _read_json(manifest_path)
        if not data:
            return None

        tree = DocTree(
            id=data.get("id", root.name),
            title=data.get("title", root.name),
            version=data.get("version", "1.0"),
        )

        modules_dir_name = data.get("modules_dir", "Modules")
        modules_dir = root / modules_dir_name

        for module_name in data.get("modules", []):
            module_path = modules_dir / module_name
            module = self._load_module(module_path)
            if module:
                tree.modules.append(module)

        # Sort modules by order
        tree.modules.sort(key=lambda m: m.order)
        return tree

    def _load_module(self, module_path: Path) -> ModuleInfo | None:
        manifest_path = module_path / MODULE_MANIFEST
        if not manifest_path.is_file():
            log.warning("Module manifest not found: %s", manifest_path)
            return None

        data = _read_json(manifest_path)
        if not data:
            return None

        module = ModuleInfo(
            id=data.get("id", module_path.name.lower()),
            title=data.get("title", module_path.name),
            path=module_path,
            order=data.get("order", 0),
        )

        for ch_data in data.get("chapters", []):
            ch_id = ch_data.get("id", "")
            doc_id = f"{module.id}/{ch_id}"
            abs_path = module_path / ch_data.get("file", "")

            chapter = ChapterInfo(
                id=ch_id,
                title=ch_data.get("title", ch_id),
                file=ch_data.get("file", ""),
                doc_id=doc_id,
            )
            module.chapters.append(chapter)

            # Register in maps
            self._doc_map[doc_id] = abs_path
            self._chapter_map[doc_id] = chapter

        self._module_map[module.id] = module
        return module


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        log.error("Failed to read %s: %s", path, exc)
        return None
