"""PGX Docs Studio — Entry point (opens the desktop launcher)."""

import os
import sys
import traceback

from app.paths import APP_DIR, IS_FROZEN

if IS_FROZEN:
    os.chdir(APP_DIR)

    # PyInstaller windowed mode (console=False) sets sys.stdout/stderr to None.
    # Uvicorn and other libs crash when they call .isatty() on None.
    # Redirect to devnull so all stdio calls succeed silently.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    # In frozen mode, write all errors to a log file next to the .exe
    _log_path = APP_DIR / "pgxdocs_crash.log"

    def _excepthook(exc_type, exc_value, exc_tb):
        msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            with open(_log_path, "a", encoding="utf-8") as f:
                f.write(msg + "\n")
        except OSError:
            pass
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = _excepthook

from launcher import LauncherApp

if __name__ == "__main__":
    try:
        app = LauncherApp()
        app.mainloop()
    except Exception:
        if IS_FROZEN:
            with open(APP_DIR / "pgxdocs_crash.log", "a", encoding="utf-8") as f:
                traceback.print_exc(file=f)
        raise
