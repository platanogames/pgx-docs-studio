"""Validator: detects broken links, missing assets, diagram errors, orphan docs."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from app.services.loader import DocLoader

log = logging.getLogger("pgxdocs.validator")

# Markdown image pattern: ![alt](path)
IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")

# Crossref pattern
CROSSREF_RE = re.compile(r"\[\[(Doc|Class|BP|Url):([^\]]+)\]\]")

# pgxgraph block
PGXGRAPH_OPEN_RE = re.compile(r"^```pgxgraph\s*$", re.MULTILINE)


@dataclass
class BrokenLink:
    doc_id: str
    link: str
    reason: str


@dataclass
class MissingAsset:
    doc_id: str
    asset: str


@dataclass
class DiagramError:
    doc_id: str
    block_index: int
    error: str


@dataclass
class ValidationReport:
    timestamp: str = ""
    duration_ms: float = 0
    docs_checked: int = 0
    broken_links: list[BrokenLink] = field(default_factory=list)
    missing_assets: list[MissingAsset] = field(default_factory=list)
    diagram_errors: list[DiagramError] = field(default_factory=list)
    orphan_docs: list[str] = field(default_factory=list)

    @property
    def total_issues(self) -> int:
        return (
            len(self.broken_links)
            + len(self.missing_assets)
            + len(self.diagram_errors)
            + len(self.orphan_docs)
        )

    @property
    def is_clean(self) -> bool:
        return self.total_issues == 0

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "duration_ms": round(self.duration_ms, 1),
            "docs_checked": self.docs_checked,
            "total_issues": self.total_issues,
            "broken_links": [
                {"doc_id": b.doc_id, "link": b.link, "reason": b.reason} for b in self.broken_links
            ],
            "missing_assets": [{"doc_id": m.doc_id, "asset": m.asset} for m in self.missing_assets],
            "diagram_errors": [
                {"doc_id": d.doc_id, "block_index": d.block_index, "error": d.error}
                for d in self.diagram_errors
            ],
            "orphan_docs": self.orphan_docs,
        }


class Validator:
    """Validates documentation integrity."""

    def __init__(self) -> None:
        self._loader = DocLoader()
        self._last_report: ValidationReport | None = None

    @property
    def last_report(self) -> ValidationReport | None:
        return self._last_report

    def validate(
        self,
        doc_map: dict[str, Path],
        doc_roots: list[Path],
    ) -> ValidationReport:
        """Run full validation across all registered documents."""
        start = time.time()

        report = ValidationReport(
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"),
        )

        # Known doc_ids for crossref validation
        known_doc_ids = set(doc_map.keys())

        # Build heading index for anchor validation
        heading_index: dict[str, set[str]] = {}  # doc_id → set of anchors

        # First pass: load all docs and build heading index
        doc_contents: dict[str, str] = {}
        for doc_id, abs_path in doc_map.items():
            if not abs_path.is_file():
                report.broken_links.append(
                    BrokenLink(
                        doc_id=doc_id,
                        link=str(abs_path),
                        reason="File not found on disk",
                    )
                )
                continue

            raw = self._loader.read_raw(abs_path)
            doc_contents[doc_id] = raw
            doc = self._loader.load(doc_id, abs_path)
            if doc:
                heading_index[doc_id] = {h.anchor for h in doc.headings}

        # Second pass: validate each document
        for doc_id, raw in doc_contents.items():
            abs_path = doc_map[doc_id]

            # Check crossrefs
            self._check_crossrefs(doc_id, raw, known_doc_ids, heading_index, report)

            # Check image references
            self._check_images(doc_id, raw, abs_path, doc_roots, report)

            # Check diagram blocks
            self._check_diagrams(doc_id, raw, report)

        report.docs_checked = len(doc_contents)

        # Check for orphan docs
        self._check_orphans(doc_map, doc_roots, report)

        report.duration_ms = (time.time() - start) * 1000
        self._last_report = report

        log.info(
            "Validation complete: %d docs, %d issues (%.0fms)",
            report.docs_checked,
            report.total_issues,
            report.duration_ms,
        )

        return report

    # ------------------------------------------------------------------
    # Check methods
    # ------------------------------------------------------------------

    def _check_crossrefs(
        self,
        doc_id: str,
        raw: str,
        known_ids: set[str],
        heading_index: dict[str, set[str]],
        report: ValidationReport,
    ) -> None:
        """Check all [[Doc:...]] and [[Doc:...#anchor]] crossrefs."""
        for match in CROSSREF_RE.finditer(raw):
            ref_type = match.group(1)
            target = match.group(2)

            if ref_type != "Doc":
                continue  # Class/BP/Url are not resolvable in 1.0

            anchor = None
            target_id = target
            if "#" in target:
                target_id, anchor = target.rsplit("#", 1)

            # Check if target doc exists
            if target_id not in known_ids:
                report.broken_links.append(
                    BrokenLink(
                        doc_id=doc_id,
                        link=match.group(0),
                        reason=f"Document '{target_id}' not found",
                    )
                )
                continue

            # Check anchor if present
            if anchor:
                headings = heading_index.get(target_id, set())
                if anchor not in headings:
                    report.broken_links.append(
                        BrokenLink(
                            doc_id=doc_id,
                            link=match.group(0),
                            reason=f"Anchor '#{anchor}' not found in '{target_id}'",
                        )
                    )

    def _check_images(
        self,
        doc_id: str,
        raw: str,
        doc_path: Path,
        doc_roots: list[Path],
        report: ValidationReport,
    ) -> None:
        """Check that referenced images exist on disk."""
        doc_dir = doc_path.parent

        for match in IMAGE_RE.finditer(raw):
            img_path_str = match.group(1).strip()

            # Skip URLs
            if img_path_str.startswith(("http://", "https://", "//")):
                continue

            # Resolve relative to document directory
            img_path = doc_dir / img_path_str

            if not img_path.is_file():
                # Also try relative to doc roots
                found = False
                for root in doc_roots:
                    candidate = root / img_path_str
                    if candidate.is_file():
                        found = True
                        break
                if not found:
                    report.missing_assets.append(
                        MissingAsset(
                            doc_id=doc_id,
                            asset=img_path_str,
                        )
                    )

    @staticmethod
    def _check_diagrams(
        doc_id: str,
        raw: str,
        report: ValidationReport,
    ) -> None:
        """Check pgxgraph blocks for syntax errors."""
        blocks = DocLoader.extract_pgxgraph_blocks(raw)

        edge_re = re.compile(
            r"^\s*[A-Za-z0-9_.\- ]+\s*->\s*[A-Za-z0-9_.\- ]+",
        )
        node_re = re.compile(
            r"^\s*[A-Za-z0-9_.\- ]+\s*\[",
        )

        for i, block in enumerate(blocks):
            lines = [
                raw_line.strip()
                for raw_line in block.splitlines()
                if raw_line.strip() and not raw_line.strip().startswith(("#", "//"))
            ]

            if not lines:
                report.diagram_errors.append(
                    DiagramError(
                        doc_id=doc_id,
                        block_index=i,
                        error="Empty diagram block",
                    )
                )
                continue

            for line in lines:
                if not edge_re.match(line) and not node_re.match(line):
                    report.diagram_errors.append(
                        DiagramError(
                            doc_id=doc_id,
                            block_index=i,
                            error=f"Invalid syntax: '{line}'",
                        )
                    )

    @staticmethod
    def _check_orphans(
        doc_map: dict[str, Path],
        doc_roots: list[Path],
        report: ValidationReport,
    ) -> None:
        """Find .md files on disk that are not in any manifest."""
        registered_paths = {p.resolve() for p in doc_map.values()}

        for root in doc_roots:
            if not root.is_dir():
                continue
            for md_file in root.rglob("*.md"):
                if md_file.resolve() not in registered_paths:
                    try:
                        rel = md_file.relative_to(root)
                    except ValueError:
                        rel = md_file
                    report.orphan_docs.append(str(rel))
