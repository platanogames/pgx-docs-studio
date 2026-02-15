"""Watcher: detects file changes with debounce, triggers partial reindex."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Callable

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

log = logging.getLogger("pgxdocs.watcher")

# Files that trigger a full registry rescan
MANIFEST_NAMES = {"pgxdocs.manifest.json", "module.manifest.json"}

DEBOUNCE_SECONDS = 0.5


class _ChangeCollector(FileSystemEventHandler):
    """Collects file change events and debounces them."""

    def __init__(
        self,
        on_changes: Callable[[set[Path], bool], None],
        ignored_paths: set[str] | None = None,
    ) -> None:
        super().__init__()
        self._on_changes = on_changes
        # Split into folder names vs absolute paths
        self._ignored_names: set[str] = set()
        self._ignored_abs: set[Path] = set()
        for entry in (ignored_paths or set()):
            p = Path(entry)
            if p.is_absolute():
                self._ignored_abs.add(p.resolve())
            else:
                self._ignored_names.add(entry)
        self._pending: set[Path] = set()
        self._manifest_changed = False
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return

        src = Path(event.src_path)

        # Skip events from ignored paths (by folder name or absolute path)
        if self._ignored_names:
            if set(src.parts) & self._ignored_names:
                return
        if self._ignored_abs:
            resolved = src.resolve()
            for ignored in self._ignored_abs:
                if resolved == ignored or ignored in resolved.parents:
                    return

        # Only watch .md and .json manifest files
        if src.suffix not in (".md", ".json"):
            return

        with self._lock:
            if src.name in MANIFEST_NAMES:
                self._manifest_changed = True
            elif src.suffix == ".md":
                self._pending.add(src)

            # Reset debounce timer
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(DEBOUNCE_SECONDS, self._flush)
            self._timer.daemon = True
            self._timer.start()

    def _flush(self) -> None:
        with self._lock:
            changed = self._pending.copy()
            manifest = self._manifest_changed
            self._pending.clear()
            self._manifest_changed = False
            self._timer = None

        if changed or manifest:
            try:
                self._on_changes(changed, manifest)
            except Exception:
                log.exception("Error processing file changes")


class DocWatcher:
    """Watches documentation roots for changes and triggers reloads."""

    def __init__(
        self, doc_roots: list[Path], ignored_paths: list[str] | None = None
    ) -> None:
        self._doc_roots = doc_roots
        self._ignored_paths: set[str] = set(ignored_paths or [])
        self._observer: Observer | None = None
        self._on_change_callback: Callable[[set[Path], bool], None] | None = None
        self._running = False
        self._change_count = 0
        self._last_change_time: float = 0

    @property
    def running(self) -> bool:
        return self._running

    @property
    def change_count(self) -> int:
        return self._change_count

    @property
    def last_change_time(self) -> float:
        return self._last_change_time

    def start(self, on_changes: Callable[[set[Path], bool], None]) -> None:
        """Start watching all doc roots."""
        if self._running:
            return

        self._on_change_callback = on_changes
        handler = _ChangeCollector(self._handle_changes, self._ignored_paths)

        self._observer = Observer()
        for root in self._doc_roots:
            if root.is_dir():
                self._observer.schedule(handler, str(root), recursive=True)
                log.info("Watching: %s", root)

        self._observer.daemon = True
        self._observer.start()
        self._running = True
        log.info("File watcher started")

    def stop(self) -> None:
        """Stop the watcher."""
        if self._observer and self._running:
            self._observer.stop()
            self._observer.join(timeout=3)
            self._running = False
            log.info("File watcher stopped")

    def _handle_changes(self, changed_files: set[Path], manifest_changed: bool) -> None:
        """Internal handler that tracks stats and forwards to callback."""
        self._change_count += 1
        self._last_change_time = time.time()

        count = len(changed_files)
        if manifest_changed:
            log.info("Manifest changed — full rescan + %d file(s) updated", count)
        else:
            log.info("%d file(s) changed", count)

        if self._on_change_callback:
            self._on_change_callback(changed_files, manifest_changed)
