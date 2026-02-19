"""DocLoader: reads .md files, extracts headings, crossrefs, diagram blocks."""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path

import yaml

from app.models.doc import DocRecord, Heading

log = logging.getLogger("pgxdocs.loader")

# Regex for crossrefs: [[Type:target]] or [[Type:target#anchor]]
CROSSREF_RE = re.compile(r"\[\[(Doc|Class|BP|Url):([^\]]+)\]\]")

# Regex for pgxgraph fenced blocks
PGXGRAPH_OPEN_RE = re.compile(r"^```pgxgraph\s*$", re.MULTILINE)
PGXGRAPH_CLOSE_RE = re.compile(r"^```\s*$", re.MULTILINE)

# YAML frontmatter block: ---\n...\n---
FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


class DocLoader:
    """Loads and parses markdown documents."""

    def load(self, doc_id: str, abs_path: Path) -> DocRecord | None:
        """Load a single document, extract metadata."""
        if not abs_path.is_file():
            log.warning("File not found: %s", abs_path)
            return None

        try:
            raw = abs_path.read_text(encoding="utf-8")
        except OSError as exc:
            log.error("Cannot read %s: %s", abs_path, exc)
            return None

        frontmatter, body = self._parse_frontmatter(raw)

        parts = doc_id.split("/", 1)
        module_id = parts[0] if len(parts) > 1 else ""
        chapter_id = parts[1] if len(parts) > 1 else parts[0]

        stat = abs_path.stat()

        return DocRecord(
            doc_id=doc_id,
            module_id=module_id,
            chapter_id=chapter_id,
            abs_path=abs_path,
            title=str(frontmatter.get("title") or "") or self._extract_title(body),
            headings=self._extract_headings(body),
            tags=[str(t) for t in frontmatter.get("tags", [])],
            status=str(frontmatter.get("status", "")),
            modified_time=stat.st_mtime,
            content_hash=hashlib.md5(raw.encode()).hexdigest(),
        )

    def read_raw(self, abs_path: Path) -> str:
        """Read raw markdown content."""
        try:
            return abs_path.read_text(encoding="utf-8")
        except OSError:
            return ""

    @staticmethod
    def extract_crossrefs(text: str) -> list[dict]:
        """Extract all crossrefs from markdown text."""
        results = []
        for match in CROSSREF_RE.finditer(text):
            ref_type = match.group(1)
            target = match.group(2)
            anchor = None
            if "#" in target:
                target, anchor = target.rsplit("#", 1)
            results.append(
                {
                    "type": ref_type,
                    "target": target,
                    "anchor": anchor,
                    "raw": match.group(0),
                }
            )
        return results

    @staticmethod
    def extract_pgxgraph_blocks(text: str) -> list[str]:
        """Extract pgxgraph diagram block contents."""
        blocks = []
        in_block = False
        current: list[str] = []

        for line in text.splitlines():
            if not in_block and PGXGRAPH_OPEN_RE.match(line):
                in_block = True
                current = []
            elif in_block and PGXGRAPH_CLOSE_RE.match(line):
                in_block = False
                blocks.append("\n".join(current))
            elif in_block:
                current.append(line)

        return blocks

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_frontmatter(text: str) -> tuple[dict, str]:
        """Parse optional YAML frontmatter; return (data_dict, remaining_text)."""
        match = FRONTMATTER_RE.match(text)
        if not match:
            return {}, text
        try:
            data = yaml.safe_load(match.group(1)) or {}
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
        return data, text[match.end():]

    @staticmethod
    def _extract_title(text: str) -> str:
        """Extract the first H1 heading as the document title."""
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("# ") and not stripped.startswith("##"):
                return stripped[2:].strip()
        return "Untitled"

    @staticmethod
    def _extract_headings(text: str) -> list[Heading]:
        """Extract all headings with their levels and anchors."""
        headings = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                level = 0
                for ch in stripped:
                    if ch == "#":
                        level += 1
                    else:
                        break
                if level > 6:
                    continue
                title = stripped[level:].strip()
                if title:
                    headings.append(
                        Heading(
                            level=level,
                            text=title,
                            anchor=_slugify(title),
                        )
                    )
        return headings


def _slugify(text: str) -> str:
    """Convert heading text to a URL-safe anchor."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text)
    return text.strip("-")
