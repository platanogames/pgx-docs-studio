from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from pydantic_settings import BaseSettings

from app.paths import APP_DIR


def _read_app_version() -> str:
    try:
        return version("pgx-docs-studio")
    except PackageNotFoundError:
        return "0.1.0"


class Settings(BaseSettings):
    """PGX Docs Studio configuration."""

    app_title: str = "PGX Docs Studio"
    app_version: str = _read_app_version()

    # Documentation roots (absolute or relative to project root)
    doc_roots: list[str] = ["Docs/PGX"]

    # Cache directory for generated assets (diagrams, index)
    cache_dir: str = ".pgxdocs/cache"

    # Server
    host: str = "127.0.0.1"
    port: int = 8080
    debug: bool = True

    # Ignored paths (folder names to skip during scan/watch)
    ignored_paths: list[str] = ["__pycache__", ".git", ".venv", "node_modules"]

    # Security
    allow_external_links: bool = False

    @property
    def project_root(self) -> Path:
        return APP_DIR

    @property
    def resolved_doc_roots(self) -> list[Path]:
        roots = []
        for r in self.doc_roots:
            p = Path(r)
            if not p.is_absolute():
                p = self.project_root / p
            roots.append(p.resolve())
        return roots

    @property
    def resolved_cache_dir(self) -> Path:
        p = Path(self.cache_dir)
        if not p.is_absolute():
            p = self.project_root / p
        p.mkdir(parents=True, exist_ok=True)
        return p.resolve()

    model_config = {"env_prefix": "PGXDOCS_", "env_file": str(APP_DIR / ".env")}


settings = Settings()


def reload_settings() -> None:
    """Re-read settings from env/file. Call after writing a new .env."""
    global settings
    settings = Settings()
