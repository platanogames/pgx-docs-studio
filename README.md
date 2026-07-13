# PGX Docs Studio

Local-first documentation viewer for Unreal Engine projects. Converts Markdown docs into a fast, well-formatted reading experience with syntax highlighting, diagrams, full-text search, and a keyboard-driven interface.

[![CI](https://github.com/platanogames/pgx-docs-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/platanogames/pgx-docs-studio/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/platanogames/pgx-docs-studio?include_prereleases&label=release)](https://github.com/platanogames/pgx-docs-studio/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)

## Why This Exists

When working on large Unreal Engine projects with LLM-generated documentation, you end up with a lot of Markdown files that are hard to navigate. PGX Docs Studio provides a local web app that renders those docs beautifully — with syntax highlighting for C++/Blueprint code, cross-references between chapters, Mermaid diagrams, and instant full-text search. No cloud required.

## Features

### Reading Experience
- **Syntax highlighting** — C++, Blueprint, Python, HLSL and more (server-side via Pygments)
- **Mermaid diagrams** — fenced ` ```mermaid ` blocks rendered client-side
- **PGX diagram graphs** — `pgxgraph` fenced blocks for dependency graphs
- **Reading preferences** — font size, line width, font family (persisted)
- **Focus / Zen mode** — hides sidebar and TOC, `F` to toggle
- **Print / PDF export** — `@media print` optimised layout

### Navigation
- **Quick Switcher** (`Ctrl+P`) — instant fuzzy document search
- **TOC scroll tracking** — active heading highlighted as you scroll
- **Bookmarks** — star any document, persisted in localStorage
- **Dashboard home** — recently modified docs, recently viewed, bookmarks, module overview

### Content
- **YAML frontmatter** — status badges (`draft`, `wip`, `stable`, `deprecated`) and tags
- **Cross-references** — `[[Doc:module/chapter]]`, `[[UE:ClassName]]`, `[[UAPI:Symbol]]`
- **Personal annotations** — per-heading notes stored locally (pencil button on hover)
- **Copy code button** — one-click copy with language label on every code block
- **Live reload** — file watcher reindexes changed docs automatically

### Search
- SQLite FTS5 full-text search across all documents
- Filter by module
- Results page with highlighted excerpts

## Quick Start

### Option A — Download (no Python needed)

1. Go to [**Releases**](https://github.com/platanogames/pgx-docs-studio/releases) and download the latest `.zip`
2. Extract anywhere on your machine
3. Place your `Docs/PGX/` folder next to the executable (or configure paths in the launcher)
4. Run **`PGXDocsStudio.exe`**

> The launcher opens a Tkinter GUI where you can configure doc roots, server port, and preferred browser. Click **"Abrir Documentacion"** and the docs open in your browser.

### Option B — From source

#### Prerequisites

- Python 3.11+
- Graphviz (for `pgxgraph` diagram rendering, optional)

#### Install

```bash
pip install -e ".[dev]"
```

#### Run

```bash
python run.py
```

Opens the desktop launcher at `http://127.0.0.1:8080`.

## Documentation Syntax

### Frontmatter

```yaml
---
status: draft          # draft | wip | stable | deprecated
tags: [unreal, c++]
title: Custom Title    # optional, overrides H1
---
```

### Cross-references

```md
[[Doc:core/intro]]              # internal link
[[Doc:core/intro#section]]      # with anchor
[[UE:AActor]]                   # Unreal Engine docs
[[UAPI:Runtime/Engine/AActor]]  # UE API reference
[[Url:https://example.com]]     # external link
```

### Mermaid diagram

````md
```mermaid
graph TD
    Player --> Inventory
    Inventory --> ItemDatabase
```
````

### PGX dependency graph

````md
```pgxgraph
Player --> Inventory
Inventory --> ItemDatabase
```
````

## Project Structure

```text
app/                    # FastAPI app
  services/             # loader, renderer, search, watcher, registry, cache
  templates/            # Jinja2 HTML templates
  static/css/           # Stylesheet
  models/               # Data models
Docs/PGX/               # Your documentation content (manifests + markdown)
Docs/dev/               # Developer/architecture docs
tests/                  # Pytest suite
launcher.py             # Desktop Tkinter launcher
run.py                  # Server entrypoint
```

## Development

```bash
ruff check .
pytest
```

## Building the Distributable

To package PGX Docs Studio as a standalone `.exe` (Windows):

```bash
build.bat
```

This will:
1. Run the test suite (aborts on failure)
2. Build with PyInstaller into `dist/PGXDocsStudio/`
3. Copy `Docs/PGX/` into the dist folder

The resulting `dist/PGXDocsStudio/` folder is fully self-contained — no Python installation required.

## Author

**Yavé Ramos Molina** — [PlatanoGames](https://www.platanogames.es/)
Unreal Authorized Instructor | Senior Gameplay Systems Developer & Technical Artist

## Project policies

- [Contribution guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Code of conduct](CODE_OF_CONDUCT.md)

## License

MIT — see [LICENSE](LICENSE).
