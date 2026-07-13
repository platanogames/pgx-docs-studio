"""PGX Docs Studio — Desktop Launcher (Tkinter)."""

from __future__ import annotations

import logging
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
import winreg
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from app.launcher_config import LauncherConfig, PresetProfile
from app.paths import APP_DIR, CONFIG_DIR, IS_FROZEN

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
log = logging.getLogger("pgxdocs.launcher")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
CONFIG_PATH = CONFIG_DIR / "launcher_config.json"
ENV_PATH = APP_DIR / ".env"
PYTHON_EXE = APP_DIR / ".venv" / "Scripts" / "python.exe"
UVICORN_EXE = APP_DIR / ".venv" / "Scripts" / "uvicorn.exe"

# ---------------------------------------------------------------------------
# Theme colors (matching the web app)
# ---------------------------------------------------------------------------
COLORS = {
    "bg_primary": "#1a1a2e",
    "bg_secondary": "#16213e",
    "bg_input": "#0f1525",
    "accent": "#7c3aed",
    "accent_hover": "#6d28d9",
    "text_primary": "#e2e8f0",
    "text_secondary": "#94a3b8",
    "border": "#2a2a4a",
    "success": "#22c55e",
    "error": "#ef4444",
    "warning": "#f59e0b",
}

# ---------------------------------------------------------------------------
# Lazy imports for tray (pystray + Pillow optional)
# ---------------------------------------------------------------------------
_pystray = None
_PIL_Image = None
_PIL_ImageDraw = None


def _load_tray_deps() -> bool:
    """Try to import pystray and Pillow. Returns True if available."""
    global _pystray, _PIL_Image, _PIL_ImageDraw
    try:
        import pystray
        from PIL import Image, ImageDraw

        _pystray = pystray
        _PIL_Image = Image
        _PIL_ImageDraw = ImageDraw
        return True
    except ImportError:
        return False


# ---------------------------------------------------------------------------
# Browser detection (Windows)
# ---------------------------------------------------------------------------

KNOWN_BROWSERS: list[tuple[str, str]] = [
    ("Google Chrome", r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"),
    ("Mozilla Firefox", r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\firefox.exe"),
    ("Microsoft Edge", r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"),
    ("Brave", r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\brave.exe"),
    ("Opera", r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\opera.exe"),
    ("Vivaldi", r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\vivaldi.exe"),
]


def detect_browsers() -> list[tuple[str, str]]:
    """Return list of (display_name, exe_path) for browsers found on Windows."""
    found: list[tuple[str, str]] = []
    for name, reg_key in KNOWN_BROWSERS:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_key) as key:
                exe_path, _ = winreg.QueryValueEx(key, "")
                if exe_path and Path(exe_path).is_file():
                    found.append((name, exe_path))
        except OSError:
            pass
        # Also check HKCU
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_key) as key:
                exe_path, _ = winreg.QueryValueEx(key, "")
                if exe_path and Path(exe_path).is_file():
                    if not any(p == exe_path for _, p in found):
                        found.append((name, exe_path))
        except OSError:
            pass
    return found


def open_in_browser(url: str, browser_choice: str, browsers: list[tuple[str, str]]) -> None:
    """Open URL in the selected browser."""
    if browser_choice == "default":
        webbrowser.open(url)
        return
    # Find the exe path for the chosen browser
    for name, exe_path in browsers:
        if name == browser_choice:
            try:
                webbrowser.get(f'"{exe_path}" %s').open(url)
            except webbrowser.Error:
                webbrowser.open(url)
            return
    webbrowser.open(url)


# ---------------------------------------------------------------------------
# In-process uvicorn server (frozen mode)
# ---------------------------------------------------------------------------


class _InProcessUvicornServer:
    """Wraps uvicorn.Server to run without installing signal handlers."""

    def __init__(self, config) -> None:
        import uvicorn

        self._server = uvicorn.Server(config)
        self._server.install_signal_handlers = lambda: None  # type: ignore[assignment]

    @property
    def should_exit(self) -> bool:
        return self._server.should_exit

    @should_exit.setter
    def should_exit(self, value: bool) -> None:
        self._server.should_exit = value

    def run(self) -> None:
        self._server.run()


class _ServerThread(threading.Thread):
    """Daemon thread: imports app, builds services, and runs uvicorn."""

    def __init__(self, host: str, port: int) -> None:
        super().__init__(daemon=True)
        self.host = host
        self.port = port
        self._server: _InProcessUvicornServer | None = None
        self.error: Exception | None = None

    def run(self) -> None:
        try:
            import uvicorn

            from app.config import reload_settings

            reload_settings()

            from app.main import app as asgi_app

            config = uvicorn.Config(
                asgi_app,
                host=self.host,
                port=self.port,
                log_level="info",
            )
            self._server = _InProcessUvicornServer(config)
            self._server.run()
        except Exception as exc:
            self.error = exc
            log.error("Server thread crashed: %s", exc, exc_info=True)

    def request_stop(self) -> None:
        if self._server:
            self._server.should_exit = True


class _TkLogHandler(logging.Handler):
    """Logging handler that forwards records to the Tkinter log panel."""

    def __init__(self, app: LauncherApp) -> None:
        super().__init__()
        self._app = app

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record) + "\n"
            tag = "error" if record.levelno >= logging.ERROR else "info"
            self._app.after(0, self._app._log_append, msg, tag)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------


class LauncherApp(tk.Tk):
    """PGX Docs Studio desktop launcher."""

    def __init__(self) -> None:
        super().__init__()

        self.title("PGX Docs Studio")
        self.geometry("620x720")
        self.minsize(520, 600)
        self.configure(bg=COLORS["bg_primary"])
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # State
        self._config = LauncherConfig.load(CONFIG_PATH)
        self._browsers = detect_browsers()
        self._browser_names = ["Default"] + [name for name, _ in self._browsers]
        self._server_proc: subprocess.Popen | None = None
        self._server_thread: _ServerThread | None = None
        self._log_thread: threading.Thread | None = None
        self._health_thread: threading.Thread | None = None
        self._running = False
        self._tray_icon = None
        self._tray_available = _load_tray_deps()

        # Write .env early (before app.main can be imported by in-process uvicorn)
        self._config.write_env(ENV_PATH)

        # Build UI
        self._build_styles()
        self._build_ui()
        self._load_preset_to_ui()

    # ------------------------------------------------------------------
    # Styles
    # ------------------------------------------------------------------

    def _build_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")

        # General frame/label
        style.configure("Dark.TFrame", background=COLORS["bg_primary"])
        style.configure("Surface.TFrame", background=COLORS["bg_secondary"])
        style.configure(
            "Dark.TLabel",
            background=COLORS["bg_primary"],
            foreground=COLORS["text_primary"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Header.TLabel",
            background=COLORS["bg_primary"],
            foreground=COLORS["text_primary"],
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "Section.TLabel",
            background=COLORS["bg_primary"],
            foreground=COLORS["text_secondary"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "Status.TLabel",
            background=COLORS["bg_primary"],
            foreground=COLORS["error"],
            font=("Segoe UI", 10, "bold"),
        )

        # Buttons
        style.configure(
            "Accent.TButton",
            background=COLORS["accent"],
            foreground=COLORS["text_primary"],
            font=("Segoe UI", 10, "bold"),
            padding=(12, 6),
        )
        style.map(
            "Accent.TButton",
            background=[("active", COLORS["accent_hover"]), ("disabled", COLORS["border"])],
        )
        style.configure(
            "Small.TButton",
            background=COLORS["bg_secondary"],
            foreground=COLORS["text_primary"],
            font=("Segoe UI", 9),
            padding=(8, 3),
        )
        style.map(
            "Small.TButton",
            background=[("active", COLORS["border"])],
        )

        # Combobox
        style.configure(
            "Dark.TCombobox",
            fieldbackground=COLORS["bg_input"],
            background=COLORS["bg_secondary"],
            foreground=COLORS["text_primary"],
            selectbackground=COLORS["accent"],
            selectforeground=COLORS["text_primary"],
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", COLORS["bg_input"])],
            selectbackground=[("readonly", COLORS["accent"])],
        )

        # Entry
        style.configure(
            "Dark.TEntry",
            fieldbackground=COLORS["bg_input"],
            foreground=COLORS["text_primary"],
            insertcolor=COLORS["text_primary"],
        )

        # LabelFrame
        style.configure(
            "Dark.TLabelframe",
            background=COLORS["bg_primary"],
            foreground=COLORS["text_primary"],
        )
        style.configure(
            "Dark.TLabelframe.Label",
            background=COLORS["bg_primary"],
            foreground=COLORS["text_secondary"],
            font=("Segoe UI", 9, "bold"),
        )

        # Separator
        style.configure("Dark.TSeparator", background=COLORS["border"])

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        main = ttk.Frame(self, style="Dark.TFrame", padding=12)
        main.pack(fill=tk.BOTH, expand=True)

        # Title row
        title_frame = ttk.Frame(main, style="Dark.TFrame")
        title_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(
            title_frame,
            text="\u25c6 PGX Docs Studio",
            style="Header.TLabel",
            font=("Segoe UI", 14, "bold"),
        ).pack(side=tk.LEFT)

        # --- Presets section ---
        self._build_preset_section(main)

        # --- Doc roots section ---
        self._build_listbox_section(
            main,
            "Rutas de Documentaci\u00f3n:",
            "_doc_roots_listbox",
            self._add_doc_root,
            self._remove_doc_root,
        )

        # --- Ignored paths section ---
        self._build_listbox_section(
            main,
            "Carpetas Ignoradas:",
            "_ignored_listbox",
            self._add_ignored_path,
            self._remove_ignored_path,
        )

        # --- Server section ---
        self._build_server_section(main)

        # --- Launch button + status ---
        self._build_launch_section(main)

        # --- Log panel ---
        self._build_log_panel(main)

    def _build_preset_section(self, parent: ttk.Frame) -> None:
        frame = ttk.Frame(parent, style="Dark.TFrame")
        frame.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(frame, text="Preset:", style="Dark.TLabel").pack(side=tk.LEFT, padx=(0, 6))

        self._preset_var = tk.StringVar(value=self._config.active_preset)
        self._preset_combo = ttk.Combobox(
            frame,
            textvariable=self._preset_var,
            values=list(self._config.presets.keys()),
            state="readonly",
            style="Dark.TCombobox",
            width=25,
        )
        self._preset_combo.pack(side=tk.LEFT, padx=(0, 6))
        self._preset_combo.bind("<<ComboboxSelected>>", self._on_preset_changed)

        ttk.Button(frame, text="+", style="Small.TButton", width=3, command=self._add_preset).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(
            frame, text="\u2212", style="Small.TButton", width=3, command=self._remove_preset
        ).pack(side=tk.LEFT, padx=2)

    def _build_listbox_section(
        self,
        parent: ttk.Frame,
        label: str,
        attr_name: str,
        add_cmd,
        remove_cmd,
    ) -> None:
        lf = ttk.LabelFrame(parent, text=label, style="Dark.TLabelframe", padding=6)
        lf.pack(fill=tk.X, pady=4)

        inner = ttk.Frame(lf, style="Dark.TFrame")
        inner.pack(fill=tk.X)

        listbox = tk.Listbox(
            inner,
            height=3,
            bg=COLORS["bg_input"],
            fg=COLORS["text_primary"],
            selectbackground=COLORS["accent"],
            selectforeground=COLORS["text_primary"],
            borderwidth=1,
            relief="flat",
            highlightthickness=1,
            highlightcolor=COLORS["border"],
            highlightbackground=COLORS["border"],
            font=("Consolas", 9),
        )
        listbox.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        setattr(self, attr_name, listbox)

        btn_frame = ttk.Frame(inner, style="Dark.TFrame")
        btn_frame.pack(side=tk.RIGHT, fill=tk.Y)
        ttk.Button(btn_frame, text="A\u00f1adir", style="Small.TButton", command=add_cmd).pack(
            fill=tk.X, pady=(0, 3)
        )
        ttk.Button(btn_frame, text="Eliminar", style="Small.TButton", command=remove_cmd).pack(
            fill=tk.X
        )

    def _build_server_section(self, parent: ttk.Frame) -> None:
        lf = ttk.LabelFrame(parent, text="Servidor", style="Dark.TLabelframe", padding=6)
        lf.pack(fill=tk.X, pady=4)

        row1 = ttk.Frame(lf, style="Dark.TFrame")
        row1.pack(fill=tk.X, pady=(0, 4))

        ttk.Label(row1, text="Host:", style="Dark.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        self._host_var = tk.StringVar()
        host_entry = ttk.Entry(row1, textvariable=self._host_var, style="Dark.TEntry", width=16)
        host_entry.pack(side=tk.LEFT, padx=(0, 12))

        ttk.Label(row1, text="Port:", style="Dark.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        self._port_var = tk.StringVar()
        port_entry = ttk.Entry(row1, textvariable=self._port_var, style="Dark.TEntry", width=8)
        port_entry.pack(side=tk.LEFT)

        row2 = ttk.Frame(lf, style="Dark.TFrame")
        row2.pack(fill=tk.X)

        ttk.Label(row2, text="Navegador:", style="Dark.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        self._browser_var = tk.StringVar(value="Default")
        browser_combo = ttk.Combobox(
            row2,
            textvariable=self._browser_var,
            values=self._browser_names,
            state="readonly",
            style="Dark.TCombobox",
            width=25,
        )
        browser_combo.pack(side=tk.LEFT)

    def _build_launch_section(self, parent: ttk.Frame) -> None:
        frame = ttk.Frame(parent, style="Dark.TFrame")
        frame.pack(fill=tk.X, pady=8)

        # Status indicator
        self._status_frame = tk.Frame(frame, bg=COLORS["bg_primary"])
        self._status_frame.pack(side=tk.LEFT)

        self._status_dot = tk.Canvas(
            self._status_frame,
            width=14,
            height=14,
            bg=COLORS["bg_primary"],
            highlightthickness=0,
        )
        self._status_dot.pack(side=tk.LEFT, padx=(0, 6))
        self._status_dot_id = self._status_dot.create_oval(
            2, 2, 12, 12, fill=COLORS["error"], outline=""
        )

        self._status_label = ttk.Label(self._status_frame, text="Detenido", style="Status.TLabel")
        self._status_label.pack(side=tk.LEFT)

        # Launch button
        self._launch_btn = ttk.Button(
            frame,
            text="\u25b6  Abrir Documentaci\u00f3n",
            style="Accent.TButton",
            command=self._toggle_server,
        )
        self._launch_btn.pack(side=tk.RIGHT)

    def _build_log_panel(self, parent: ttk.Frame) -> None:
        lf = ttk.LabelFrame(parent, text="Log", style="Dark.TLabelframe", padding=4)
        lf.pack(fill=tk.BOTH, expand=True, pady=(0, 0))

        self._log_text = tk.Text(
            lf,
            height=8,
            bg=COLORS["bg_input"],
            fg=COLORS["text_secondary"],
            insertbackground=COLORS["text_primary"],
            selectbackground=COLORS["accent"],
            borderwidth=0,
            highlightthickness=1,
            highlightcolor=COLORS["border"],
            highlightbackground=COLORS["border"],
            font=("Consolas", 9),
            wrap=tk.WORD,
            state=tk.DISABLED,
        )
        self._log_text.pack(fill=tk.BOTH, expand=True)

        # Tag for coloring
        self._log_text.tag_configure("info", foreground=COLORS["text_secondary"])
        self._log_text.tag_configure("error", foreground=COLORS["error"])
        self._log_text.tag_configure("success", foreground=COLORS["success"])
        self._log_text.tag_configure("warning", foreground=COLORS["warning"])

    # ------------------------------------------------------------------
    # Preset management
    # ------------------------------------------------------------------

    def _load_preset_to_ui(self) -> None:
        """Populate UI fields from the active preset."""
        preset = self._config.active

        self._doc_roots_listbox.delete(0, tk.END)
        for r in preset.doc_roots:
            self._doc_roots_listbox.insert(tk.END, r)

        self._ignored_listbox.delete(0, tk.END)
        for p in preset.ignored_paths:
            self._ignored_listbox.insert(tk.END, p)

        self._host_var.set(preset.host)
        self._port_var.set(str(preset.port))

        # Browser
        if preset.browser == "default":
            self._browser_var.set("Default")
        else:
            self._browser_var.set(preset.browser)

    def _save_ui_to_preset(self) -> None:
        """Save current UI values back to the active preset."""
        preset = self._config.active
        preset.doc_roots = list(self._doc_roots_listbox.get(0, tk.END))
        preset.ignored_paths = list(self._ignored_listbox.get(0, tk.END))
        preset.host = self._host_var.get().strip() or "127.0.0.1"
        try:
            preset.port = int(self._port_var.get().strip())
        except ValueError:
            preset.port = 8080
        browser_display = self._browser_var.get()
        preset.browser = "default" if browser_display == "Default" else browser_display
        self._config.save(CONFIG_PATH)

    def _on_preset_changed(self, _event=None) -> None:
        self._save_ui_to_preset()
        self._config.active_preset = self._preset_var.get()
        self._config.save(CONFIG_PATH)
        self._load_preset_to_ui()

    def _add_preset(self) -> None:
        dialog = _InputDialog(self, "Nuevo Preset", "Nombre del preset:")
        self.wait_window(dialog)
        name = dialog.result
        if not name or name in self._config.presets:
            return
        self._save_ui_to_preset()
        self._config.presets[name] = PresetProfile(name=name)
        self._config.active_preset = name
        self._config.save(CONFIG_PATH)
        self._preset_combo["values"] = list(self._config.presets.keys())
        self._preset_var.set(name)
        self._load_preset_to_ui()

    def _remove_preset(self) -> None:
        name = self._preset_var.get()
        if name == "default":
            messagebox.showwarning(
                "Preset", "No se puede eliminar el preset por defecto.", parent=self
            )
            return
        if len(self._config.presets) <= 1:
            return
        del self._config.presets[name]
        self._config.active_preset = next(iter(self._config.presets))
        self._config.save(CONFIG_PATH)
        self._preset_combo["values"] = list(self._config.presets.keys())
        self._preset_var.set(self._config.active_preset)
        self._load_preset_to_ui()

    # ------------------------------------------------------------------
    # Doc roots / ignored paths
    # ------------------------------------------------------------------

    def _add_doc_root(self) -> None:
        path = filedialog.askdirectory(
            title="Seleccionar carpeta de documentaci\u00f3n", parent=self
        )
        if path:
            self._doc_roots_listbox.insert(tk.END, path)
            self._save_ui_to_preset()
            self._restart_if_running()

    def _remove_doc_root(self) -> None:
        sel = self._doc_roots_listbox.curselection()
        if sel:
            self._doc_roots_listbox.delete(sel[0])
            self._save_ui_to_preset()
            self._restart_if_running()

    def _add_ignored_path(self) -> None:
        dialog = _InputDialog(self, "Carpeta Ignorada", "Nombre de carpeta a ignorar:")
        self.wait_window(dialog)
        if dialog.result:
            self._ignored_listbox.insert(tk.END, dialog.result)
            self._save_ui_to_preset()
            self._restart_if_running()

    def _remove_ignored_path(self) -> None:
        sel = self._ignored_listbox.curselection()
        if sel:
            self._ignored_listbox.delete(sel[0])
            self._save_ui_to_preset()
            self._restart_if_running()

    # ------------------------------------------------------------------
    # Server lifecycle
    # ------------------------------------------------------------------

    def _toggle_server(self) -> None:
        if self._running:
            self._stop_server()
        else:
            self._start_server()

    def _restart_if_running(self) -> None:
        """Restart the server if it's currently running (config changed)."""
        if self._running:
            self._log_append(
                "Configuraci\u00f3n modificada \u2014 reiniciando servidor...\n", "warning"
            )
            self._restart_server()

    def _restart_server(self) -> None:
        """Stop and start the server with updated config."""
        self._stop_server()
        # Wait for stop to finish before starting again
        self._poll_restart()

    def _poll_restart(self) -> None:
        """Wait until the old server is fully stopped, then start a new one."""
        if self._server_thread and self._server_thread.is_alive():
            self.after(150, self._poll_restart)
            return
        if self._running:
            # _stop_server polling hasn't finished yet
            self.after(150, self._poll_restart)
            return
        self.after(200, self._start_server)

    def _start_server(self) -> None:
        self._save_ui_to_preset()
        preset = self._config.active

        # Write .env so the server picks up launcher settings
        self._config.write_env(ENV_PATH)

        host = preset.host
        port = preset.port

        if IS_FROZEN:
            self._start_server_inprocess(host, port)
        else:
            self._start_server_subprocess(host, port)

        self._running = True
        self._update_status(True)

        # Health check thread
        self._health_thread = threading.Thread(target=self._health_polling, daemon=True)
        self._health_thread.start()

        # Open browser after brief delay
        url = f"http://{host}:{port}"
        self.after(2500, lambda: self._open_browser(url))

    def _start_server_inprocess(self, host: str, port: int) -> None:
        """Start uvicorn in-process (frozen / .exe mode).

        All heavy work (import app.main, scan docs, build index) runs
        in the server thread so the Tkinter UI never freezes.
        """
        self._log_append(f"Iniciando servidor in-process ({host}:{port})...\n", "info")

        # Attach log handler BEFORE starting the thread so early logs show up
        handler = _TkLogHandler(self)
        handler.setFormatter(logging.Formatter("%(asctime)s [%(name)s] %(levelname)s: %(message)s"))
        for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access", "pgxdocs"):
            logging.getLogger(logger_name).addHandler(handler)

        self._server_thread = _ServerThread(host, port)
        self._server_thread.start()

    def _start_server_subprocess(self, host: str, port: int) -> None:
        """Start uvicorn as a subprocess (dev mode)."""
        port_str = str(port)

        if UVICORN_EXE.is_file():
            cmd = [str(UVICORN_EXE), "app.main:app", "--host", host, "--port", port_str]
        elif PYTHON_EXE.is_file():
            cmd = [
                str(PYTHON_EXE),
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                host,
                "--port",
                port_str,
            ]
        else:
            self._log_append("ERROR: No se encontr\u00f3 el entorno virtual (.venv)\n", "error")
            return

        self._log_append(f"Iniciando servidor: {' '.join(cmd)}\n", "info")

        try:
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NO_WINDOW
            self._server_proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                cwd=str(APP_DIR),
                creationflags=creation_flags,
                encoding="utf-8",
                errors="replace",
            )
        except OSError as exc:
            self._log_append(f"ERROR al iniciar: {exc}\n", "error")
            return

        # Log reader thread
        self._log_thread = threading.Thread(target=self._read_server_output, daemon=True)
        self._log_thread.start()

    def _stop_server(self) -> None:
        # Stop in-process server (non-blocking)
        if self._server_thread:
            self._log_append("Deteniendo servidor in-process...\n", "info")
            self._server_thread.request_stop()
            # Poll until the thread finishes — never blocks the UI
            self._poll_server_stop()
            return

        # Stop subprocess server (fast — terminate is near-instant on Windows)
        if self._server_proc:
            self._log_append("Deteniendo servidor...\n", "info")
            try:
                self._server_proc.terminate()
                self._server_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._server_proc.kill()
            except OSError:
                pass
            self._server_proc = None

        self._running = False
        self._update_status(False)
        self._log_append("Servidor detenido.\n", "info")

    def _poll_server_stop(self) -> None:
        """Non-blocking poll: wait for the server thread to finish."""
        if self._server_thread and self._server_thread.is_alive():
            self.after(150, self._poll_server_stop)
            return
        # Thread finished
        self._server_thread = None
        self._running = False
        self._update_status(False)
        self._log_append("Servidor detenido.\n", "info")

    def _read_server_output(self) -> None:
        """Read server stdout in a background thread."""
        proc = self._server_proc
        if not proc or not proc.stdout:
            return
        try:
            for line in proc.stdout:
                self.after(0, self._log_append, line, "info")
        except (ValueError, OSError):
            pass
        # Process ended
        self.after(0, self._on_server_exited)

    def _on_server_exited(self) -> None:
        if self._running:
            self._running = False
            self._update_status(False)
            self._log_append("El servidor se detuvo inesperadamente.\n", "error")

    def _health_polling(self) -> None:
        """Poll /status endpoint every 2s while server is running."""
        import urllib.error
        import urllib.request

        preset = self._config.active
        url = f"http://{preset.host}:{preset.port}/status"

        while self._running:
            time.sleep(2)
            if not self._running:
                break
            try:
                with urllib.request.urlopen(url, timeout=2) as resp:
                    if resp.status == 200:
                        self.after(0, self._update_status, True)
            except (urllib.error.URLError, OSError):
                pass

    def _open_browser(self, url: str) -> None:
        if not self._running:
            return
        browser_display = self._browser_var.get()
        browser_choice = "default" if browser_display == "Default" else browser_display
        try:
            open_in_browser(url, browser_choice, self._browsers)
            self._log_append(f"Navegador abierto: {url}\n", "success")
        except Exception as exc:
            self._log_append(f"Error al abrir navegador: {exc}\n", "error")

    # ------------------------------------------------------------------
    # UI helpers
    # ------------------------------------------------------------------

    def _update_status(self, running: bool) -> None:
        if running:
            self._status_dot.itemconfig(self._status_dot_id, fill=COLORS["success"])
            self._status_label.configure(text="Ejecutando", foreground=COLORS["success"])
            self._launch_btn.configure(text="\u25a0  Detener Servidor")
        else:
            self._status_dot.itemconfig(self._status_dot_id, fill=COLORS["error"])
            self._status_label.configure(text="Detenido", foreground=COLORS["error"])
            self._launch_btn.configure(text="\u25b6  Abrir Documentaci\u00f3n")

    def _log_append(self, text: str, tag: str = "info") -> None:
        self._log_text.configure(state=tk.NORMAL)
        self._log_text.insert(tk.END, text, tag)
        self._log_text.see(tk.END)
        self._log_text.configure(state=tk.DISABLED)

    # ------------------------------------------------------------------
    # System tray
    # ------------------------------------------------------------------

    def _create_tray_icon(self):
        """Create a system tray icon with pystray."""
        if not self._tray_available or not _pystray or not _PIL_Image:
            return None

        # Generate a small icon: purple diamond on dark background
        img = _PIL_Image.new("RGBA", (64, 64), COLORS["bg_primary"])
        draw = _PIL_ImageDraw.Draw(img)
        # Diamond shape
        diamond = [(32, 4), (60, 32), (32, 60), (4, 32)]
        draw.polygon(diamond, fill=COLORS["accent"])

        menu = _pystray.Menu(
            _pystray.MenuItem("Abrir ventana", self._tray_show_window, default=True),
            _pystray.MenuItem("Abrir en navegador", self._tray_open_browser),
            _pystray.Menu.SEPARATOR,
            _pystray.MenuItem("Detener servidor", self._tray_stop_server),
            _pystray.MenuItem("Salir", self._tray_quit),
        )

        icon = _pystray.Icon("pgxdocs", img, "PGX Docs Studio", menu)
        return icon

    def _tray_show_window(self, *_args) -> None:
        self.after(0, self._show_from_tray)

    def _show_from_tray(self) -> None:
        self.deiconify()
        self.lift()
        self.focus_force()

    def _tray_open_browser(self, *_args) -> None:
        preset = self._config.active
        url = f"http://{preset.host}:{preset.port}"
        browser_display = self._browser_var.get()
        browser_choice = "default" if browser_display == "Default" else browser_display
        open_in_browser(url, browser_choice, self._browsers)

    def _tray_stop_server(self, *_args) -> None:
        self.after(0, self._stop_server)

    def _tray_quit(self, *_args) -> None:
        self.after(0, self._full_quit)

    def _minimize_to_tray(self) -> None:
        """Minimize to system tray instead of closing."""
        if not self._tray_icon:
            self._tray_icon = self._create_tray_icon()
            if self._tray_icon:
                tray_thread = threading.Thread(target=self._tray_icon.run, daemon=True)
                tray_thread.start()

        if self._tray_icon:
            self.withdraw()
        else:
            # Tray not available, just minimize normally
            self.iconify()

    # ------------------------------------------------------------------
    # Close / Quit
    # ------------------------------------------------------------------

    def _on_close(self) -> None:
        self._save_ui_to_preset()
        if self._running and self._tray_available and self._config.minimize_to_tray:
            self._minimize_to_tray()
        else:
            self._full_quit()

    def _full_quit(self) -> None:
        self._save_ui_to_preset()
        self._stop_server()
        if self._tray_icon:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
        # Clean up .env
        if ENV_PATH.is_file():
            try:
                ENV_PATH.unlink()
            except OSError:
                pass
        self.destroy()


# ---------------------------------------------------------------------------
# Input dialog (themed)
# ---------------------------------------------------------------------------


class _InputDialog(tk.Toplevel):
    """Simple themed input dialog."""

    def __init__(self, parent: tk.Tk, title: str, prompt: str) -> None:
        super().__init__(parent)
        self.title(title)
        self.configure(bg=COLORS["bg_primary"])
        self.resizable(False, False)
        self.geometry("350x130")
        self.transient(parent)
        self.grab_set()

        self.result: str | None = None

        ttk.Label(
            self,
            text=prompt,
            style="Dark.TLabel",
        ).pack(padx=16, pady=(16, 6), anchor=tk.W)

        self._entry_var = tk.StringVar()
        entry = ttk.Entry(self, textvariable=self._entry_var, style="Dark.TEntry", width=35)
        entry.pack(padx=16, pady=(0, 12))
        entry.focus_set()
        entry.bind("<Return>", self._on_ok)

        btn_frame = ttk.Frame(self, style="Dark.TFrame")
        btn_frame.pack(pady=(0, 12))
        ttk.Button(btn_frame, text="Aceptar", style="Accent.TButton", command=self._on_ok).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(btn_frame, text="Cancelar", style="Small.TButton", command=self._on_cancel).pack(
            side=tk.LEFT, padx=4
        )

        self.bind("<Escape>", self._on_cancel)

    def _on_ok(self, _event=None) -> None:
        val = self._entry_var.get().strip()
        if val:
            self.result = val
        self.destroy()

    def _on_cancel(self, _event=None) -> None:
        self.destroy()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = LauncherApp()
    app.mainloop()
