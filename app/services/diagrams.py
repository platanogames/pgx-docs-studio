"""DiagramRenderer: pgxgraph blocks → Graphviz DOT → SVG with caching."""

from __future__ import annotations

import hashlib
import logging
import os
import re
import subprocess
from pathlib import Path

log = logging.getLogger("pgxdocs.diagrams")

# Edge pattern:  A -> B              simple
#                A -> B : Label      with label
#                A -> B [style=x]    with attrs
EDGE_RE = re.compile(
    r"^\s*"
    r"(?P<src>[A-Za-z0-9_.\- ]+?)"
    r"\s*->\s*"
    r"(?P<dst>[A-Za-z0-9_.\- ]+?)"
    r"(?:\s*:\s*(?P<label>[^\[\]]+?))?"
    r"(?:\s*\[(?P<attrs>[^\]]*)\])?"
    r"\s*$"
)

# Node property: A [shape=box, color=red]
NODE_RE = re.compile(
    r"^\s*(?P<name>[A-Za-z0-9_.\- ]+?)\s*\[(?P<attrs>[^\]]+)\]\s*$"
)

# Graphviz binary path (Windows default install)
_GRAPHVIZ_PATHS = [
    r"C:\Program Files\Graphviz\bin",
    r"C:\Program Files (x86)\Graphviz\bin",
]


def _find_dot() -> str:
    """Find the Graphviz dot executable."""
    # Check PATH first
    for p in os.environ.get("PATH", "").split(os.pathsep):
        dot = Path(p) / "dot.exe"
        if dot.is_file():
            return str(dot)
        dot = Path(p) / "dot"
        if dot.is_file():
            return str(dot)
    # Check known Windows locations
    for base in _GRAPHVIZ_PATHS:
        dot = Path(base) / "dot.exe"
        if dot.is_file():
            return str(dot)
    return "dot"  # Fallback, hope it's on PATH


DOT_EXE = _find_dot()


class DiagramRenderer:
    """Renders pgxgraph blocks to SVG via Graphviz."""

    def __init__(self, cache_dir: Path) -> None:
        self._cache_dir = cache_dir / "diagrams"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._available = self._check_graphviz()
        if self._available:
            log.info("Graphviz available: %s", DOT_EXE)
        else:
            log.warning("Graphviz not found — diagrams will use fallback rendering")

    @property
    def available(self) -> bool:
        return self._available

    def render(self, block_content: str) -> str:
        """
        Render a pgxgraph block to inline SVG HTML.
        Returns the complete HTML to embed (wrapped SVG or fallback).
        """
        content_hash = hashlib.md5(block_content.encode()).hexdigest()[:12]
        cache_file = self._cache_dir / f"{content_hash}.svg"

        # Check cache
        if cache_file.is_file():
            svg = cache_file.read_text(encoding="utf-8")
            return self._wrap_svg(svg)

        # Parse and generate
        if not self._available:
            return self._fallback_render(block_content)

        dot_code = self._generate_dot(block_content)
        svg = self._render_dot(dot_code)

        if svg is None:
            return self._fallback_render(block_content)

        # Post-process SVG for theme compatibility
        svg = self._postprocess_svg(svg)

        # Cache
        cache_file.write_text(svg, encoding="utf-8")
        log.debug("Diagram cached: %s", cache_file.name)

        return self._wrap_svg(svg)

    # ------------------------------------------------------------------
    # DOT Generation
    # ------------------------------------------------------------------

    def _generate_dot(self, block: str) -> str:
        """Parse pgxgraph syntax and generate DOT code."""
        lines = []
        nodes: set[str] = set()
        edges: list[str] = []
        node_attrs: list[str] = []

        for raw_line in block.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or line.startswith("//"):
                continue

            # Try edge match
            m = EDGE_RE.match(line)
            if m:
                src = m.group("src").strip()
                dst = m.group("dst").strip()
                label = m.group("label")
                attrs = m.group("attrs")
                nodes.add(src)
                nodes.add(dst)

                edge_str = f'    "{src}" -> "{dst}"'
                edge_attrs = []
                if label:
                    edge_attrs.append(f'label="{label.strip()}"')
                if attrs:
                    edge_attrs.append(attrs.strip())
                if edge_attrs:
                    edge_str += f" [{', '.join(edge_attrs)}]"
                edges.append(edge_str)
                continue

            # Try node property match
            m = NODE_RE.match(line)
            if m:
                name = m.group("name").strip()
                attrs = m.group("attrs").strip()
                nodes.add(name)
                node_attrs.append(f'    "{name}" [{attrs}]')

        # Build DOT
        dot_lines = [
            "digraph pgxgraph {",
            '    bgcolor="transparent"',
            '    rankdir=TB',
            "    pad=0.3",
            "    nodesep=0.6",
            "    ranksep=0.5",
            "",
            "    node [",
            '        shape=box',
            '        style="rounded,filled"',
            '        fontname="Segoe UI, Inter, sans-serif"',
            '        fontsize=11',
            '        fontcolor="#c0caf5"',
            '        color="#3b4261"',
            '        fillcolor="#1a1b2e"',
            '        penwidth=1.5',
            '        margin="0.25,0.12"',
            "    ]",
            "",
            "    edge [",
            '        color="#565f89"',
            '        fontname="Segoe UI, Inter, sans-serif"',
            '        fontsize=9',
            '        fontcolor="#8b8fa8"',
            '        arrowsize=0.7',
            '        penwidth=1.2',
            "    ]",
            "",
        ]

        # Node declarations with custom attrs
        for na in node_attrs:
            dot_lines.append(na)

        if node_attrs:
            dot_lines.append("")

        # Edges
        for edge in edges:
            dot_lines.append(edge)

        dot_lines.append("}")
        return "\n".join(dot_lines)

    # ------------------------------------------------------------------
    # SVG Rendering
    # ------------------------------------------------------------------

    def _render_dot(self, dot_code: str) -> str | None:
        """Run Graphviz dot to produce SVG."""
        try:
            result = subprocess.run(
                [DOT_EXE, "-Tsvg"],
                input=dot_code,
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode != 0:
                log.error("Graphviz error: %s", result.stderr)
                return None
            return result.stdout
        except FileNotFoundError:
            log.error("Graphviz dot not found at: %s", DOT_EXE)
            return None
        except subprocess.TimeoutExpired:
            log.error("Graphviz timed out")
            return None

    def _postprocess_svg(self, svg: str) -> str:
        """Post-process SVG for better embedding and theme support."""
        # Remove XML declaration
        svg = re.sub(r"<\?xml[^?]*\?>", "", svg)
        # Remove DOCTYPE
        svg = re.sub(r"<!DOCTYPE[^>]*>", "", svg)
        # Remove comments
        svg = re.sub(r"<!--.*?-->", "", svg, flags=re.DOTALL)

        # Make responsive: replace fixed width/height with viewBox-only
        # Extract viewBox if present
        viewbox_match = re.search(r'viewBox="([^"]*)"', svg)
        if viewbox_match:
            # Remove fixed width and height, keep viewBox
            svg = re.sub(r'\s+width="[^"]*"', "", svg)
            svg = re.sub(r'\s+height="[^"]*"', "", svg)

        # Add CSS class to root SVG (handle multiline tag)
        svg = re.sub(r"<svg(\s)", r'<svg class="pgx-diagram-svg"\1', svg, count=1)

        return svg.strip()

    def _wrap_svg(self, svg: str) -> str:
        """Wrap SVG in a container div with header."""
        return (
            '<div class="diagram-block">'
            '<div class="diagram-header">Dependency Graph</div>'
            f'<div class="diagram-svg-container">{svg}</div>'
            '</div>'
        )

    def _fallback_render(self, block: str) -> str:
        """Render as styled text when Graphviz is unavailable."""
        lines = block.strip().splitlines()
        edges_html = "\n".join(
            f"  <div class='diagram-edge'>{line.strip()}</div>"
            for line in lines if line.strip()
        )
        return (
            '<div class="diagram-block">'
            '<div class="diagram-header">Dependency Graph (Graphviz not available)</div>'
            f'<div class="diagram-content">\n{edges_html}\n</div>'
            '</div>'
        )

    @staticmethod
    def _check_graphviz() -> bool:
        """Check if Graphviz is available."""
        try:
            result = subprocess.run(
                [DOT_EXE, "-V"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False
