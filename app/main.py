"""PGX Docs Studio — FastAPI application."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.services.diagrams import DiagramRenderer
from app.services.loader import DocLoader
from app.services.registry import DocRegistry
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

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title=settings.app_title, version=settings.app_version)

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
validator = Validator()
watcher = DocWatcher(settings.resolved_doc_roots, settings.ignored_paths)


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
                            log.info("Reindexed: %s", chapter.doc_id)
                        break


@app.on_event("startup")
async def startup() -> None:
    log.info("PGX Docs Studio v%s starting...", settings.app_version)
    log.info("Doc roots: %s", settings.resolved_doc_roots)
    registry.scan()

    # Build search index
    search_index.open()
    _build_search_index()

    # Start file watcher
    watcher.start(_on_file_changes)


@app.on_event("shutdown")
async def shutdown() -> None:
    watcher.stop()
    search_index.close()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Redirect to first doc or show home."""
    first = registry.get_first_doc_id()
    if first:
        return RedirectResponse(url=f"/docs/{first}", status_code=302)

    return templates.TemplateResponse("home.html", {
        "request": request,
        "title": settings.app_title,
        "modules": registry.all_modules,
        "nav_tree": registry.nav_tree,
        "active_doc_id": None,
    })


@app.get("/docs/{module_id}/{chapter_id}", response_class=HTMLResponse)
async def view_doc(request: Request, module_id: str, chapter_id: str):
    """Render a documentation page."""
    doc_id = f"{module_id}/{chapter_id}"
    abs_path = registry.resolve(doc_id)

    if abs_path is None:
        return templates.TemplateResponse("doc.html", {
            "request": request,
            "title": "Not Found",
            "modules": registry.all_modules,
            "nav_tree": registry.nav_tree,
            "active_doc_id": doc_id,
            "doc": None,
            "content_html": "<p class='error'>Document not found.</p>",
            "toc_html": "",
            "breadcrumb": _breadcrumb(module_id, chapter_id),
        }, status_code=404)

    # Load document metadata
    doc = loader.load(doc_id, abs_path)
    raw_md = loader.read_raw(abs_path)

    # Render
    content_html = renderer.render(raw_md, current_doc_id=doc_id)
    toc_html = renderer.render_toc(doc.headings) if doc else ""

    return templates.TemplateResponse("doc.html", {
        "request": request,
        "title": doc.title if doc else "Untitled",
        "modules": registry.all_modules,
        "nav_tree": registry.nav_tree,
        "active_doc_id": doc_id,
        "doc": doc,
        "content_html": content_html,
        "toc_html": toc_html,
        "breadcrumb": _breadcrumb(module_id, chapter_id),
    })


@app.get("/search", response_class=HTMLResponse)
async def search_page(request: Request, q: str = "", module: str = ""):
    """Full-text search with results page."""
    results = []
    if q.strip():
        results = search_index.search(q, module=module or None)

    return templates.TemplateResponse("search.html", {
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
    })


@app.get("/validate", response_class=HTMLResponse)
async def validate_page(request: Request):
    """Validation results page."""
    report = validator.last_report
    return templates.TemplateResponse("validate.html", {
        "request": request,
        "title": "Validation",
        "modules": registry.all_modules,
        "nav_tree": registry.nav_tree,
        "active_doc_id": None,
        "report": report,
    })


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
        result.append({
            "id": module.id,
            "title": module.title,
            "chapters": [
                {"id": ch.id, "title": ch.title, "doc_id": ch.doc_id}
                for ch in module.chapters
            ],
        })
    return result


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
        {"label": module_title, "url": f"/docs/{module_id}/{module_id.split('_')[-1] if '_' in module_id else 'intro'}"},
        {"label": chapter_title, "url": None},
    ]
