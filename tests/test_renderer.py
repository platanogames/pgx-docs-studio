from __future__ import annotations

from app.services.renderer import Renderer


def test_renderer_converts_crossrefs_and_injects_heading_ids() -> None:
    renderer = Renderer()
    html = renderer.render("# Title\n\nSee [[Doc:core/intro]].")

    assert '<h1 id="title">Title</h1>' in html
    assert 'href="/docs/core/intro"' in html
    assert 'class="crossref crossref-doc"' in html


def test_renderer_renders_pgxgraph_fallback_block() -> None:
    renderer = Renderer()
    html = renderer.render("```pgxgraph\nA --> B\n```")

    assert "diagram-block" in html
    assert "A --> B" in html
