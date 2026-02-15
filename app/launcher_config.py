"""Launcher configuration models and persistence."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("pgxdocs.launcher_config")

CONFIG_FILENAME = "launcher_config.json"


@dataclass
class PresetProfile:
    """A named configuration profile."""

    name: str
    doc_roots: list[str] = field(default_factory=lambda: ["Docs/PGX"])
    ignored_paths: list[str] = field(
        default_factory=lambda: ["__pycache__", ".git", ".venv", "node_modules"]
    )
    host: str = "127.0.0.1"
    port: int = 8080
    browser: str = "default"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "doc_roots": self.doc_roots,
            "ignored_paths": self.ignored_paths,
            "host": self.host,
            "port": self.port,
            "browser": self.browser,
        }

    @classmethod
    def from_dict(cls, data: dict) -> PresetProfile:
        return cls(
            name=data.get("name", "default"),
            doc_roots=data.get("doc_roots", ["Docs/PGX"]),
            ignored_paths=data.get(
                "ignored_paths", ["__pycache__", ".git", ".venv", "node_modules"]
            ),
            host=data.get("host", "127.0.0.1"),
            port=data.get("port", 8080),
            browser=data.get("browser", "default"),
        )


@dataclass
class LauncherConfig:
    """Top-level launcher configuration with preset management."""

    active_preset: str = "default"
    presets: dict[str, PresetProfile] = field(default_factory=dict)
    minimize_to_tray: bool = True

    def __post_init__(self) -> None:
        if not self.presets:
            self.presets["default"] = PresetProfile(name="default")

    @property
    def active(self) -> PresetProfile:
        """Return the currently active preset profile."""
        if self.active_preset not in self.presets:
            self.active_preset = next(iter(self.presets))
        return self.presets[self.active_preset]

    def to_dict(self) -> dict:
        return {
            "active_preset": self.active_preset,
            "presets": {k: v.to_dict() for k, v in self.presets.items()},
            "minimize_to_tray": self.minimize_to_tray,
        }

    @classmethod
    def from_dict(cls, data: dict) -> LauncherConfig:
        presets = {}
        for k, v in data.get("presets", {}).items():
            presets[k] = PresetProfile.from_dict(v)
        return cls(
            active_preset=data.get("active_preset", "default"),
            presets=presets,
            minimize_to_tray=data.get("minimize_to_tray", True),
        )

    def save(self, path: Path) -> None:
        """Serialize config to JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        log.info("Config saved to %s", path)

    @classmethod
    def load(cls, path: Path) -> LauncherConfig:
        """Deserialize config from JSON file, or return defaults."""
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                log.info("Config loaded from %s", path)
                return cls.from_dict(data)
            except (json.JSONDecodeError, OSError) as exc:
                log.warning("Failed to load config: %s — using defaults", exc)
        return cls()

    def write_env(self, env_path: Path) -> None:
        """Write a .env file with PGXDOCS_* variables for the server."""
        preset = self.active
        lines = [
            f'PGXDOCS_DOC_ROOTS={json.dumps(preset.doc_roots)}',
            f'PGXDOCS_IGNORED_PATHS={json.dumps(preset.ignored_paths)}',
            f"PGXDOCS_HOST={preset.host}",
            f"PGXDOCS_PORT={preset.port}",
        ]
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        log.info("Env written to %s", env_path)
