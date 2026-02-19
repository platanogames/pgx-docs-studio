"""Persistent cache for rendered document HTML."""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

log = logging.getLogger("pgxdocs.render_cache")

CACHE_FORMAT_VERSION = 1


class RenderCache:
    """Stores rendered HTML by doc_id and content hash."""

    def __init__(self, cache_dir: Path) -> None:
        self._cache_dir = cache_dir / "rendered"
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    def get(self, doc_id: str, content_hash: str) -> tuple[str, str] | None:
        """Return ``(content_html, toc_html)`` if cache entry is valid."""
        cache_path = self._entry_path(doc_id)
        if not cache_path.is_file():
            return None

        try:
            data = json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

        if data.get("version") != CACHE_FORMAT_VERSION:
            return None
        if data.get("content_hash") != content_hash:
            return None

        content_html = data.get("content_html")
        toc_html = data.get("toc_html")
        if not isinstance(content_html, str) or not isinstance(toc_html, str):
            return None
        return content_html, toc_html

    def set(self, doc_id: str, content_hash: str, content_html: str, toc_html: str) -> None:
        """Store rendered HTML and TOC for a document."""
        payload = {
            "version": CACHE_FORMAT_VERSION,
            "doc_id": doc_id,
            "content_hash": content_hash,
            "content_html": content_html,
            "toc_html": toc_html,
        }
        cache_path = self._entry_path(doc_id)
        try:
            cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except OSError:
            log.exception("Failed to write render cache for %s", doc_id)

    def invalidate(self, doc_id: str) -> None:
        """Remove one cache entry."""
        cache_path = self._entry_path(doc_id)
        try:
            if cache_path.is_file():
                cache_path.unlink()
        except OSError:
            log.exception("Failed to invalidate cache for %s", doc_id)

    def clear(self) -> None:
        """Clear all cached rendered documents."""
        for cache_file in self._cache_dir.glob("*.json"):
            try:
                cache_file.unlink()
            except OSError:
                log.exception("Failed deleting cache file %s", cache_file)

    def _entry_path(self, doc_id: str) -> Path:
        safe = doc_id.replace("/", "__").replace("\\", "__")
        suffix = hashlib.sha1(doc_id.encode("utf-8")).hexdigest()[:8]
        return self._cache_dir / f"{safe}__{suffix}.json"
