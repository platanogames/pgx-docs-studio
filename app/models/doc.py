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
class DocTree:
    """Full navigation tree: root → modules → chapters."""
    id: str
    title: str
    version: str
    modules: list[ModuleInfo] = field(default_factory=list)
