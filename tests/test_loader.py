from __future__ import annotations

from pathlib import Path

from app.services.loader import DocLoader


def test_loader_reads_title_and_headings(tmp_path: Path) -> None:
    md = tmp_path / "doc.md"
    md.write_text("# Main Title\n\n## Sub Title\n\nText", encoding="utf-8")

    loader = DocLoader()
    doc = loader.load("core/intro", md)

    assert doc is not None
    assert doc.title == "Main Title"
    assert [h.anchor for h in doc.headings] == ["main-title", "sub-title"]


def test_loader_extracts_crossrefs_and_diagrams() -> None:
    text = """
See [[Doc:core/intro#section]] and [[Url:https://example.com]].

```pgxgraph
A --> B
```
"""
    refs = DocLoader.extract_crossrefs(text)
    blocks = DocLoader.extract_pgxgraph_blocks(text)

    assert len(refs) == 2
    assert refs[0]["type"] == "Doc"
    assert refs[0]["target"] == "core/intro"
    assert refs[0]["anchor"] == "section"
    assert blocks == ["A --> B"]
