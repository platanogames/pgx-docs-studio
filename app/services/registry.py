"""DocRegistry: scans manifests, builds the navigation tree, maps DocId → path."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.models.doc import ChapterInfo, DocTree, ModuleInfo, NavNode

log = logging.getLogger("pgxdocs.registry")

# Manifest filenames
ROOT_MANIFEST = "pgxdocs.manifest.json"
MODULE_MANIFEST = "module.manifest.json"


class DocRegistry:
    """Builds and holds the documentation tree from manifest files."""

    def __init__(self, doc_roots: list[Path], ignored_paths: list[str] | None = None) -> None:
        self._doc_roots = doc_roots
        # Split ignored entries: folder names vs absolute paths
        self._ignored_names: set[str] = set()
        self._ignored_abs: set[Path] = set()
        for entry in ignored_paths or []:
            p = Path(entry)
            if p.is_absolute():
                self._ignored_abs.add(p.resolve())
            else:
                # Simple folder name (e.g. "__pycache__")
                self._ignored_names.add(entry)
        self._trees: list[DocTree] = []
        # DocId → absolute file path
        self._doc_map: dict[str, Path] = {}
        # DocId → ChapterInfo
        self._chapter_map: dict[str, ChapterInfo] = {}
        # module_id → ModuleInfo
        self._module_map: dict[str, ModuleInfo] = {}
        # Hierarchical nav tree for sidebar
        self._nav_tree: list[NavNode] = []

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

        self._nav_tree = self._build_nav_tree()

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

    @property
    def nav_tree(self) -> list[NavNode]:
        """Hierarchical navigation tree for sidebar."""
        return self._nav_tree

    def get_first_doc_id(self) -> str | None:
        """Return the DocId of the first chapter in the first module."""
        modules = self.all_modules
        if modules and modules[0].chapters:
            return modules[0].chapters[0].doc_id
        return None

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _is_ignored(self, path: Path) -> bool:
        """Check if a directory should be ignored by name or absolute path."""
        if path.name in self._ignored_names or path.name.startswith("."):
            return True
        if self._ignored_abs:
            resolved = path.resolve()
            # Check if the path itself or any of its parents is ignored
            for ignored in self._ignored_abs:
                if resolved == ignored or ignored in resolved.parents:
                    return True
        return False

    def _build_nav_tree(self) -> list[NavNode]:
        """Build a hierarchical tree from module titles split by ' / '."""
        root_children: list[NavNode] = []

        for module in self.all_modules:
            parts = [p.strip() for p in module.title.split(" / ")]
            self._insert_into_tree(root_children, parts, module, 0)

        return root_children

    def _insert_into_tree(
        self,
        siblings: list[NavNode],
        parts: list[str],
        module: ModuleInfo,
        depth: int,
    ) -> None:
        """Recursively insert a module into the tree at the right depth."""
        if not parts:
            return

        name = parts[0]
        slug = "/".join(parts[: depth + 1]).lower().replace(" ", "_")

        # Find existing sibling with same name
        existing: NavNode | None = None
        for node in siblings:
            if node.name == name:
                existing = node
                break

        if len(parts) == 1:
            # Leaf node — assign module here
            if existing:
                existing.module = module
            else:
                siblings.append(NavNode(name=name, slug=slug, module=module))
        else:
            # Intermediate folder — descend
            if not existing:
                existing = NavNode(name=name, slug=slug)
                siblings.append(existing)
            self._insert_into_tree(existing.children, parts[1:], module, depth + 1)

    def _load_root(self, root: Path) -> DocTree | None:
        manifest_path = root / ROOT_MANIFEST
        if not manifest_path.is_file():
            # No manifest — try auto-discovery
            log.info("No manifest in %s — using auto-discovery", root)
            return self._auto_discover(root)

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
            if self._is_ignored(module_path):
                log.debug("Ignoring module dir: %s", module_path)
                continue
            module = self._load_module(module_path)
            if module:
                tree.modules.append(module)

        # Sort modules by order
        tree.modules.sort(key=lambda m: m.order)
        return tree

    def _auto_discover(self, root: Path) -> DocTree | None:
        """Discover .md files in a directory without manifests.

        Each directory that directly contains .md files becomes a module.
        If a subdirectory has its own ``pgxdocs.manifest.json`` it is
        loaded via the manifest path instead and its subtree is skipped.
        """
        tree = DocTree(
            id=_safe_id(root.name),
            title=root.name,
            version="auto",
        )

        order_counter = [0]
        self._walk_discover(root, root, tree, order_counter)

        if not tree.modules:
            log.warning("Auto-discovery found no .md files in %s", root)
            return None

        total_docs = sum(len(m.chapters) for m in tree.modules)
        log.info(
            "Auto-discovered %d module(s), %d doc(s) in %s",
            len(tree.modules),
            total_docs,
            root,
        )
        return tree

    def _walk_discover(
        self,
        directory: Path,
        root: Path,
        tree: DocTree,
        order_counter: list[int],
    ) -> None:
        """Recursively walk *directory*, creating a module per folder
        that directly contains ``.md`` files."""

        # Direct .md files in this directory
        md_files = sorted(directory.glob("*.md"))
        if md_files:
            # Build a unique module id from the relative path
            rel = directory.relative_to(root)
            if rel == Path("."):
                mod_id = _safe_id(root.name)
                mod_title = root.name
            else:
                mod_id = _safe_id("_".join(rel.parts))
                mod_title = " / ".join(rel.parts)

            module = self._make_auto_module(
                mod_id,
                mod_title,
                directory,
                md_files,
                order=order_counter[0],
            )
            tree.modules.append(module)
            order_counter[0] += 1

        # Recurse into subdirectories
        for sub in sorted(directory.iterdir()):
            if not sub.is_dir():
                continue
            if self._is_ignored(sub):
                continue
            # If the subdirectory has its own root manifest, load via manifests
            if (sub / ROOT_MANIFEST).is_file():
                manifest_tree = self._load_root(sub)
                if manifest_tree:
                    tree.modules.extend(manifest_tree.modules)
                continue
            self._walk_discover(sub, root, tree, order_counter)

    def _make_auto_module(
        self,
        module_id: str,
        title: str,
        base_path: Path,
        md_files: list[Path],
        order: int,
    ) -> ModuleInfo:
        """Create a ModuleInfo from a list of .md files."""
        module = ModuleInfo(id=module_id, title=title, path=base_path, order=order)

        for md_path in md_files:
            ch_id = _safe_id(md_path.stem)
            doc_id = f"{module_id}/{ch_id}"

            # Derive a readable title from the filename
            ch_title = md_path.stem.replace("-", " ").replace("_", " ").title()

            chapter = ChapterInfo(
                id=ch_id,
                title=ch_title,
                file=str(md_path.relative_to(base_path)),
                doc_id=doc_id,
            )
            module.chapters.append(chapter)

            self._doc_map[doc_id] = md_path.resolve()
            self._chapter_map[doc_id] = chapter

        self._module_map[module_id] = module
        return module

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


def _safe_id(name: str) -> str:
    """Convert a folder/file name to a safe DocId component."""
    clean = name.lower().replace(" ", "_").replace("-", "_")
    return clean if clean else "root"
