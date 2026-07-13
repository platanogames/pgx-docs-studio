# Contributing to PGX Docs Studio

PGX Docs Studio welcomes focused fixes and improvements to the local
documentation-reading experience.

## Development setup

```bash
git clone https://github.com/platanogames/pgx-docs-studio.git
cd pgx-docs-studio
python -m venv .venv
python -m pip install -e ".[dev]"
```

Run the development server with:

```bash
python run.py
```

## Verification

Before opening a pull request:

```bash
ruff check .
pytest
```

Run `build.bat` as an additional release check when changing packaging,
runtime discovery, or Windows-specific behavior.

## Contribution guidelines

- Keep the application local-first; do not introduce a required cloud service.
- Preserve safe Markdown/HTML rendering and validate changes involving links,
  embedded content, or user-provided documents.
- Add tests for parser, index, search, or API behavior changes.
- Update the README or authoring guides when syntax or workflows change.
- Do not commit generated builds, local document libraries, or private content.

Pull requests should describe the user-visible change and list the commands
used to verify it.
