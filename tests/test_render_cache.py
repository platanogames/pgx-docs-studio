from __future__ import annotations

from app.services.render_cache import RenderCache


def test_render_cache_hit_and_miss(tmp_path) -> None:
    cache = RenderCache(tmp_path)
    cache.set("core/intro", "abc123", "<p>Hello</p>", "<nav>TOC</nav>")

    hit = cache.get("core/intro", "abc123")
    miss = cache.get("core/intro", "different")

    assert hit == ("<p>Hello</p>", "<nav>TOC</nav>")
    assert miss is None


def test_render_cache_invalidate(tmp_path) -> None:
    cache = RenderCache(tmp_path)
    cache.set("core/intro", "abc123", "<p>Hello</p>", "")

    assert cache.get("core/intro", "abc123") is not None
    cache.invalidate("core/intro")
    assert cache.get("core/intro", "abc123") is None
