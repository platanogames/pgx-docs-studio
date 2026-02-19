"""PGX Docs Studio — FastAPI application."""

from __future__ import annotations

import asyncio
import logging
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.services.diagrams import DiagramRenderer
from app.services.loader import DocLoader
from app.services.registry import DocRegistry
from app.services.render_cache import RenderCache
from app.services.renderer import Renderer
from app.services.search import SearchIndex
from app.services.validator import Validator
from app.services.watcher import DocWatcher

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
log = logging.getLogger("pgxdocs")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    log.info("PGX Docs Studio v%s starting...", settings.app_version)
    log.info("Doc roots: %s", settings.resolved_doc_roots)
    registry.scan()

    search_index.open()
    _build_search_index()
    watcher.start(_on_file_changes)

    try:
        yield
    finally:
        watcher.stop()
        search_index.close()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title=settings.app_title, version=settings.app_version, lifespan=lifespan)

# Static files
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Templates
TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# ---------------------------------------------------------------------------
# Services
# ---------------------------------------------------------------------------
registry = DocRegistry(settings.resolved_doc_roots, settings.ignored_paths)
loader = DocLoader()
diagram_renderer = DiagramRenderer(settings.resolved_cache_dir)
renderer = Renderer(registry, diagram_renderer=diagram_renderer)
search_index = SearchIndex(settings.resolved_cache_dir / "search.db")
render_cache = RenderCache(settings.resolved_cache_dir)
validator = Validator()
watcher = DocWatcher(settings.resolved_doc_roots, settings.ignored_paths)
_prepare_jobs: dict[str, dict[str, Any]] = {}
_prepare_jobs_lock = threading.Lock()
_PREPARE_JOB_TTL_SECONDS = 600


def _build_search_index() -> None:
    """Index all registered documents."""
    docs_to_index = []
    for module in registry.all_modules:
        for chapter in module.chapters:
            abs_path = registry.resolve(chapter.doc_id)
            if abs_path and abs_path.is_file():
                doc = loader.load(chapter.doc_id, abs_path)
                raw_md = loader.read_raw(abs_path)
                if doc:
                    docs_to_index.append((doc, raw_md))
    search_index.reindex_all(docs_to_index)


def _on_file_changes(changed_files: set[Path], manifest_changed: bool) -> None:
    """Handle file changes detected by the watcher."""
    if manifest_changed:
        # Full rescan when manifests change
        registry.scan()
        render_cache.clear()
        _build_search_index()
        log.info("Full rescan complete")
    else:
        # Partial reindex for changed .md files
        for file_path in changed_files:
            # Find the doc_id for this file path
            for module in registry.all_modules:
                for chapter in module.chapters:
                    abs_path = registry.resolve(chapter.doc_id)
                    if abs_path and abs_path.resolve() == file_path.resolve():
                        doc = loader.load(chapter.doc_id, abs_path)
                        raw_md = loader.read_raw(abs_path)
                        if doc:
                            search_index.index_doc(doc, raw_md)
                            render_cache.invalidate(chapter.doc_id)
                            log.info("Reindexed: %s", chapter.doc_id)
                        break


def _render_doc_content(
    doc_id: str,
    abs_path: Path,
    progress_cb: Callable[[int, str], None] | None = None,
):
    """Load and render one document, using persistent cache when possible."""
    if progress_cb:
        progress_cb(20, "Leyendo metadatos del documento")
    doc = loader.load(doc_id, abs_path)
    if doc:
        if progress_cb:
            progress_cb(35, "Verificando cache renderizada")
        cached = render_cache.get(doc_id, doc.content_hash)
        if cached:
            if progress_cb:
                progress_cb(100, "Contenido cargado desde cache")
            content_html, toc_html = cached
            return doc, content_html, toc_html

        if progress_cb:
            progress_cb(48, "Leyendo markdown")
        raw_md = loader.read_raw(abs_path)
        if progress_cb:
            progress_cb(68, "Renderizando HTML")
        content_html = renderer.render(raw_md, current_doc_id=doc_id)
        if progress_cb:
            progress_cb(85, "Generando tabla de contenidos")
        toc_html = renderer.render_toc(doc.headings)
        if progress_cb:
            progress_cb(94, "Guardando cache persistente")
        render_cache.set(doc_id, doc.content_hash, content_html, toc_html)
        if progress_cb:
            progress_cb(100, "Documento listo")
        return doc, content_html, toc_html

    if progress_cb:
        progress_cb(48, "Leyendo markdown")
    raw_md = loader.read_raw(abs_path)
    if progress_cb:
        progress_cb(85, "Renderizando HTML")
    content_html = renderer.render(raw_md, current_doc_id=doc_id)
    if progress_cb:
        progress_cb(100, "Documento listo")
    return None, content_html, ""


def _prune_prepare_jobs(now_ts: float | None = None) -> None:
    """Delete stale completed/failed prepare jobs."""
    now = now_ts or time.time()
    with _prepare_jobs_lock:
        expired = []
        for job_id, job in _prepare_jobs.items():
            if (
                job["status"] in {"completed", "failed"}
                and (now - job["updated_at"]) > _PREPARE_JOB_TTL_SECONDS
            ):
                expired.append(job_id)
        for job_id in expired:
            _prepare_jobs.pop(job_id, None)


def _update_prepare_job(
    job_id: str,
    *,
    progress: int | None = None,
    message: str | None = None,
    status: str | None = None,
    error: str | None = None,
) -> None:
    now = time.time()
    with _prepare_jobs_lock:
        job = _prepare_jobs.get(job_id)
        if not job:
            return
        if progress is not None:
            job["progress"] = max(0, min(100, progress))
        if message is not None:
            job["message"] = message
        if status is not None:
            job["status"] = status
        if error is not None:
            job["error"] = error
        job["updated_at"] = now
        elapsed = max(0.001, now - job["started_at"])
        current_progress = max(1, job["progress"])
        if current_progress >= 100:
            job["eta_seconds"] = 0.0
        else:
            rate = current_progress / elapsed
            job["eta_seconds"] = round(max(0.1, (100 - current_progress) / max(rate, 0.1)), 1)


async def _run_prepare_job(job_id: str, doc_id: str, abs_path: Path) -> None:
    """Background task that prepares/caches one document and reports progress."""
    try:
        _update_prepare_job(job_id, status="running", progress=8, message="Inicializando")

        def _progress_update(progress: int, message: str) -> None:
            _update_prepare_job(job_id, progress=progress, message=message)

        await asyncio.to_thread(_render_doc_content, doc_id, abs_path, _progress_update)
        _update_prepare_job(job_id, status="completed", progress=100, message="Listo")
    except Exception as exc:  # pragma: no cover - defensive logging path
        log.exception("Prepare job failed for %s", doc_id)
        _update_prepare_job(
            job_id,
            status="failed",
            message="Error preparando documento",
            error=str(exc),
        )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Dashboard home page."""
    recent_docs = []
    for module in registry.all_modules:
        for chapter in module.chapters:
            abs_path = registry.resolve(chapter.doc_id)
            if abs_path and abs_path.is_file():
                recent_docs.append({
                    "doc_id": chapter.doc_id,
                    "title": chapter.title,
                    "module_title": module.title,
                    "mtime": abs_path.stat().st_mtime,
                })
    recent_docs.sort(key=lambda x: x["mtime"], reverse=True)

    return templates.TemplateResponse(
        "home.html",
        {
            "request": request,
            "title": settings.app_title,
            "modules": registry.all_modules,
            "nav_tree": registry.nav_tree,
            "active_doc_id": None,
            "total_docs": sum(len(m.chapters) for m in registry.all_modules),
            "recent_docs": recent_docs[:8],
        },
    )


@app.get("/docs/{module_id}/{chapter_id}", response_class=HTMLResponse)
async def view_doc(request: Request, module_id: str, chapter_id: str):
    """Render a documentation page."""
    doc_id = f"{module_id}/{chapter_id}"
    abs_path = registry.resolve(doc_id)

    if abs_path is None:
        return templates.TemplateResponse(
            "doc.html",
            {
                "request": request,
                "title": "Not Found",
                "modules": registry.all_modules,
                "nav_tree": registry.nav_tree,
                "active_doc_id": doc_id,
                "doc": None,
                "content_html": "<p class='error'>Document not found.</p>",
                "toc_html": "",
                "breadcrumb": _breadcrumb(module_id, chapter_id),
            },
            status_code=404,
        )

    doc, content_html, toc_html = _render_doc_content(doc_id, abs_path)

    return templates.TemplateResponse(
        "doc.html",
        {
            "request": request,
            "title": doc.title if doc else "Untitled",
            "modules": registry.all_modules,
            "nav_tree": registry.nav_tree,
            "active_doc_id": doc_id,
            "doc": doc,
            "content_html": content_html,
            "toc_html": toc_html,
            "breadcrumb": _breadcrumb(module_id, chapter_id),
        },
    )


@app.get("/search", response_class=HTMLResponse)
async def search_page(request: Request, q: str = "", module: str = ""):
    """Full-text search with results page."""
    results = []
    if q.strip():
        results = search_index.search(q, module=module or None)

    return templates.TemplateResponse(
        "search.html",
        {
            "request": request,
            "title": f"Search: {q}" if q else "Search",
            "modules": registry.all_modules,
            "nav_tree": registry.nav_tree,
            "active_doc_id": None,
            "query": q,
            "active_module": module,
            "results": results,
            "result_count": len(results),
            "indexed_count": search_index.doc_count(),
        },
    )


@app.get("/validate", response_class=HTMLResponse)
async def validate_page(request: Request):
    """Validation results page."""
    report = validator.last_report
    return templates.TemplateResponse(
        "validate.html",
        {
            "request": request,
            "title": "Validation",
            "modules": registry.all_modules,
            "nav_tree": registry.nav_tree,
            "active_doc_id": None,
            "report": report,
        },
    )


@app.post("/api/validate")
async def api_validate():
    """Run validation and return JSON report."""
    doc_map = {}
    for module in registry.all_modules:
        for chapter in module.chapters:
            abs_path = registry.resolve(chapter.doc_id)
            if abs_path:
                doc_map[chapter.doc_id] = abs_path

    report = validator.validate(doc_map, settings.resolved_doc_roots)
    return report.to_dict()


@app.get("/api/search")
async def api_search(q: str = "", module: str = "", limit: int = 20):
    """JSON search endpoint for programmatic access."""
    if not q.strip():
        return {"query": q, "results": [], "count": 0}
    results = search_index.search(q, module=module or None, limit=limit)
    return {"query": q, "results": results, "count": len(results)}


@app.get("/api/tree")
async def api_tree():
    """Return the full doc tree as JSON."""
    result = []
    for module in registry.all_modules:
        result.append(
            {
                "id": module.id,
                "title": module.title,
                "chapters": [
                    {"id": ch.id, "title": ch.title, "doc_id": ch.doc_id} for ch in module.chapters
                ],
            }
        )
    return result


@app.get("/api/recent-changes")
async def api_recent_changes(limit: int = 8):
    """Return most recently modified documents."""
    recent = []
    for module in registry.all_modules:
        for chapter in module.chapters:
            abs_path = registry.resolve(chapter.doc_id)
            if abs_path and abs_path.is_file():
                recent.append({
                    "doc_id": chapter.doc_id,
                    "title": chapter.title,
                    "module_title": module.title,
                    "mtime": abs_path.stat().st_mtime,
                })
    recent.sort(key=lambda x: x["mtime"], reverse=True)
    return recent[:limit]


@app.get("/api/docs-list")
async def api_docs_list():
    """Return flat list of all documents for the Quick Switcher."""
    result = []
    for module in registry.all_modules:
        for chapter in module.chapters:
            result.append({
                "doc_id": chapter.doc_id,
                "title": chapter.title,
                "module_title": module.title,
            })
    return result


@app.get("/api/doc-version/{module_id}/{chapter_id}")
async def api_doc_version(module_id: str, chapter_id: str):
    """Return content hash and mtime for a document (used for change detection)."""
    doc_id = f"{module_id}/{chapter_id}"
    abs_path = registry.resolve(doc_id)
    if not abs_path or not abs_path.exists():
        raise HTTPException(status_code=404, detail="Document not found")
    doc = loader.load(doc_id, abs_path)
    return {
        "doc_id": doc_id,
        "hash": doc.content_hash if doc else "",
        "mtime": abs_path.stat().st_mtime,
    }


@app.post("/api/docs/{module_id}/{chapter_id}/prepare")
async def api_prepare_doc(module_id: str, chapter_id: str):
    """Start async document preparation and return a job id for polling."""
    _prune_prepare_jobs()
    doc_id = f"{module_id}/{chapter_id}"
    abs_path = registry.resolve(doc_id)
    if not abs_path:
        raise HTTPException(status_code=404, detail="Document not found")

    job_id = uuid.uuid4().hex
    now = time.time()
    with _prepare_jobs_lock:
        _prepare_jobs[job_id] = {
            "job_id": job_id,
            "doc_id": doc_id,
            "status": "queued",
            "progress": 0,
            "message": "En cola",
            "eta_seconds": None,
            "error": None,
            "started_at": now,
            "updated_at": now,
        }

    asyncio.create_task(_run_prepare_job(job_id, doc_id, abs_path))
    return {"job_id": job_id, "doc_id": doc_id, "status": "queued"}


@app.get("/api/prepare/{job_id}")
async def api_prepare_status(job_id: str):
    """Get current progress/status for one document preparation job."""
    _prune_prepare_jobs()
    with _prepare_jobs_lock:
        job = _prepare_jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return {
            "job_id": job["job_id"],
            "doc_id": job["doc_id"],
            "status": job["status"],
            "progress": job["progress"],
            "message": job["message"],
            "eta_seconds": job["eta_seconds"],
            "error": job["error"],
        }


@app.get("/status")
async def status():
    """Health check / status endpoint."""
    return {
        "app": settings.app_title,
        "version": settings.app_version,
        "doc_roots": [str(r) for r in settings.resolved_doc_roots],
        "modules": len(registry.all_modules),
        "docs": sum(len(m.chapters) for m in registry.all_modules),
        "indexed": search_index.doc_count(),
        "watcher": {
            "running": watcher.running,
            "changes_detected": watcher.change_count,
            "last_change": watcher.last_change_time or None,
        },
        "validation": {
            "last_run": validator.last_report.timestamp if validator.last_report else None,
            "issues": validator.last_report.total_issues if validator.last_report else None,
        },
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _breadcrumb(module_id: str, chapter_id: str) -> list[dict]:
    """Build breadcrumb trail."""
    module = registry.get_module(module_id)
    module_title = module.title if module else module_id
    chapter = registry.get_chapter(f"{module_id}/{chapter_id}")
    chapter_title = chapter.title if chapter else chapter_id

    return [
        {"label": "Home", "url": "/"},
        {
            "label": module_title,
            "url": f"/docs/{module_id}/{module_id.split('_')[-1] if '_' in module_id else 'intro'}",
        },
        {"label": chapter_title, "url": None},
    ]
