"""Renderer: Markdown → HTML with crossref resolution, heading anchors, sanitization."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import bleach
from markdown_it import MarkdownIt

from app.models.doc import Heading
from app.services.diagrams import DiagramRenderer
from app.services.loader import DocLoader

if TYPE_CHECKING:
    from app.services.registry import DocRegistry

# Bleach configuration
ALLOWED_TAGS = [
    "h1", "h2", "h3", "h4", "h5", "h6",
    "p", "a", "ul", "ol", "li",
    "code", "pre", "blockquote",
    "em", "strong", "del", "s",
    "img", "figure", "figcaption",
    "table", "thead", "tbody", "tfoot", "tr", "th", "td",
    "hr", "br", "div", "span",
    "sup", "sub", "abbr",
    "details", "summary",
    "dl", "dt", "dd",
]

ALLOWED_ATTRS = {
    "a": ["href", "title", "class", "id"],
    "img": ["src", "alt", "title", "class", "loading"],
    "code": ["class"],
    "pre": ["class"],
    "div": ["class", "id"],
    "span": ["class"],
    "th": ["align", "colspan", "rowspan"],
    "td": ["align", "colspan", "rowspan"],
    "h1": ["id"], "h2": ["id"], "h3": ["id"],
    "h4": ["id"], "h5": ["id"], "h6": ["id"],
    "details": ["open"],
    "abbr": ["title"],
}

# Crossref pattern
CROSSREF_RE = re.compile(r"\[\[(Doc|Class|BP|Url):([^\]]+)\]\]")

# pgxgraph block pattern
PGXGRAPH_BLOCK_RE = re.compile(
    r"```pgxgraph\s*\n(.*?)```",
    re.DOTALL,
)


class Renderer:
    """Converts Markdown to sanitized HTML with PGX extensions."""

    def __init__(
        self,
        registry: DocRegistry | None = None,
        diagram_renderer: DiagramRenderer | None = None,
    ) -> None:
        self._registry = registry
        self._diagrams = diagram_renderer
        self._md = MarkdownIt("commonmark", {"typographer": True})
        self._md.enable("table")

    def render(self, markdown_text: str, current_doc_id: str = "") -> str:
        """Full render pipeline: diagrams → crossrefs → markdown → heading IDs → sanitize → reinsert diagrams."""
        text = markdown_text

        # 1. Extract pgxgraph blocks and replace with placeholders
        #    (rendered SVGs are reinserted after sanitization to avoid bleach stripping them)
        diagram_map: dict[str, str] = {}
        text = self._extract_and_render_diagrams(text, diagram_map)

        # 2. Resolve crossrefs to HTML links
        text = self._resolve_crossrefs(text, current_doc_id)

        # 3. Render Markdown → HTML
        html = self._md.render(text)

        # 4. Inject heading IDs for anchor navigation
        html = self._inject_heading_ids(html)

        # 5. Sanitize (diagram placeholders are safe div+data-diagram-id)
        html = bleach.clean(
            html,
            tags=ALLOWED_TAGS,
            attributes=ALLOWED_ATTRS,
            strip=True,
        )

        # 6. Reinsert rendered diagrams (SVGs) after sanitization
        for placeholder_id, diagram_html in diagram_map.items():
            html = html.replace(
                f'<div class="diagram-placeholder" id="{placeholder_id}"></div>',
                diagram_html,
            )

        return html

    def render_toc(self, headings: list[Heading]) -> str:
        """Render a table of contents from heading list."""
        if not headings:
            return ""

        lines = ['<nav class="toc"><h4>Contents</h4><ul>']
        for h in headings:
            if h.level > 3:
                continue
            indent = "  " * (h.level - 1)
            lines.append(
                f'{indent}<li class="toc-h{h.level}">'
                f'<a href="#{h.anchor}">{h.text}</a></li>'
            )
        lines.append("</ul></nav>")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _resolve_crossrefs(self, text: str, current_doc_id: str) -> str:
        """Replace [[Type:target]] with HTML links."""

        def _replace(match: re.Match) -> str:
            ref_type = match.group(1)
            target = match.group(2)
            anchor_part = ""

            if "#" in target:
                target_base, anchor_frag = target.rsplit("#", 1)
                anchor_part = f"#{anchor_frag}"
            else:
                target_base = target

            if ref_type == "Doc":
                href = f"/docs/{target_base}{anchor_part}"
                label = target_base.split("/")[-1] if "/" in target_base else target_base
                css = "crossref crossref-doc"
                return f'<a href="{href}" class="{css}" title="{target}">{label}</a>'

            elif ref_type == "Class":
                css = "crossref crossref-class"
                return f'<span class="{css}" title="C++ Class">{target_base}</span>'

            elif ref_type == "BP":
                css = "crossref crossref-bp"
                return f'<span class="{css}" title="Blueprint">{target_base.split("/")[-1]}</span>'

            elif ref_type == "Url":
                css = "crossref crossref-url"
                return f'<a href="{target_base}" class="{css}" rel="noopener noreferrer" target="_blank">{target_base}</a>'

            return match.group(0)

        return CROSSREF_RE.sub(_replace, text)

    def _extract_and_render_diagrams(
        self, text: str, diagram_map: dict[str, str]
    ) -> str:
        """Extract pgxgraph blocks, render them, store in map, replace with safe placeholders."""
        counter = 0

        def _replace(match: re.Match) -> str:
            nonlocal counter
            block_content = match.group(1).strip()
            placeholder_id = f"pgx-diagram-{counter}"
            counter += 1

            if self._diagrams:
                diagram_html = self._diagrams.render(block_content)
            else:
                # Fallback: render as styled text
                lines = block_content.splitlines()
                edges_html = "\n".join(
                    f"<div class='diagram-edge'>{line.strip()}</div>"
                    for line in lines if line.strip()
                )
                diagram_html = (
                    '<div class="diagram-block">'
                    '<div class="diagram-header">Dependency Graph</div>'
                    f'<div class="diagram-content">\n{edges_html}\n</div>'
                    '</div>'
                )

            diagram_map[placeholder_id] = diagram_html
            return f'<div class="diagram-placeholder" id="{placeholder_id}"></div>'

        return PGXGRAPH_BLOCK_RE.sub(_replace, text)

    @staticmethod
    def _inject_heading_ids(html: str) -> str:
        """Add id attributes to heading tags for anchor navigation."""

        def _add_id(match: re.Match) -> str:
            tag = match.group(1)
            content = match.group(2)
            # Strip any HTML tags for the slug
            plain = re.sub(r"<[^>]+>", "", content)
            slug = _slugify(plain)
            return f"<{tag} id=\"{slug}\">{content}</{tag}>"

        return re.sub(
            r"<(h[1-6])>(.*?)</\1>",
            _add_id,
            html,
        )


def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text)
    return text.strip("-")
