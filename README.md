# PGX Docs Studio

Local-first documentation viewer for technical teams, with diagrams, full-text search, and a desktop launcher.

[![CI](https://github.com/<your-user>/<your-repo>/actions/workflows/ci.yml/badge.svg)](https://github.com/<your-user>/<your-repo>/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)

## Why This Exists

PGX Docs Studio is designed for teams that need an offline-friendly, visual documentation portal that is fast to navigate and easy to maintain. It combines markdown docs, a module/chapter structure, cross-linking, diagrams, and search in one local app.

## Key Features

- `Search`: SQLite FTS5 full-text search across docs.
- `Diagrams`: `pgxgraph` fenced blocks rendered as visual graph output.
- `Cross-links`: `[[Doc:module/chapter]]` style references.
- `Live reload`: Watches documentation changes and reindexes automatically.
- `Desktop launcher`: Tkinter launcher to run the server quickly with presets.

## Quick Start

### Prerequisites

- Python 3.11+
- Graphviz installed in your system path (for diagram rendering)

### Installation

```bash
pip install -e ".[dev]"
```

### Run

```bash
python run.py
```

The launcher starts the FastAPI server and opens the docs in your browser.

## Documentation Syntax

### Cross-reference

```md
[[Doc:core/intro]]
[[Doc:core/intro#anchors]]
[[Url:https://example.com]]
```

### Diagram block

````md
```pgxgraph
Player --> Inventory
Inventory --> ItemDatabase
```
````

## Project Structure

```text
app/                    # FastAPI app, services, templates, static files
Docs/PGX/               # Source documentation content (manifests + markdown)
Docs/dev/               # Technical/developer docs
Docs/assets/            # README visual assets (screenshots, gifs)
tests/                  # Pytest suite
.github/workflows/      # CI automation
launcher.py             # Desktop launcher
run.py                  # Launcher entrypoint
```

## Gallery

Add screenshots and gifs in `Docs/assets/`, then reference them here:

- `Docs/assets/home.png` (home screen)
- `Docs/assets/doc-view.png` (document view)
- `Docs/assets/search.png` (search results)

## Development

```bash
ruff check .
pytest
```

## License

MIT. See `LICENSE`.
