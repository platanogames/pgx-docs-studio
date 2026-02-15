from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Heading:
    level: int
    text: str
    anchor: str


@dataclass
class ChapterInfo:
    id: str
    title: str
    file: str
    doc_id: str  # module_id/chapter_id


@dataclass
class ModuleInfo:
    id: str
    title: str
    path: Path
    order: int = 0
    chapters: list[ChapterInfo] = field(default_factory=list)


@dataclass
class DocRecord:
    doc_id: str
    module_id: str
    chapter_id: str
    abs_path: Path
    title: str
    headings: list[Heading] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    modified_time: float = 0.0
    content_hash: str = ""


@dataclass
class NavNode:
    """Hierarchical navigation node for the sidebar tree."""
    name: str                           # Display name, e.g. "Brain"
    slug: str                           # Unique path, e.g. "pgx_core/brain"
    children: list[NavNode] = field(default_factory=list)
    module: ModuleInfo | None = None    # Set if this folder has direct .md chapters

    @property
    def chapter_count(self) -> int:
        """Total chapters in this node and all descendants."""
        count = len(self.module.chapters) if self.module else 0
        for child in self.children:
            count += child.chapter_count
        return count


@dataclass
class DocTree:
    """Full navigation tree: root → modules → chapters."""
    id: str
    title: str
    version: str
    modules: list[ModuleInfo] = field(default_factory=list)
