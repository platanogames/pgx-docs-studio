@echo off
setlocal enabledelayedexpansion

echo ============================================================
echo   PGX Docs Studio — Build Script
echo ============================================================
echo.

:: -----------------------------------------------------------
:: 1. Verify venv
:: -----------------------------------------------------------
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found at .venv\
    echo         Run: python -m venv .venv ^&^& .venv\Scripts\pip install -e ".[dev]"
    exit /b 1
)

set PYTHON=.venv\Scripts\python.exe
set PIP=.venv\Scripts\pip.exe

:: -----------------------------------------------------------
:: 2. Install PyInstaller if missing
:: -----------------------------------------------------------
%PYTHON% -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo [INFO] Installing PyInstaller...
    %PIP% install pyinstaller
    if errorlevel 1 (
        echo [ERROR] Failed to install PyInstaller
        exit /b 1
    )
)

:: -----------------------------------------------------------
:: 3. Run tests
:: -----------------------------------------------------------
echo.
echo [STEP] Running tests...
%PYTHON% -m pytest tests/ -v
if errorlevel 1 (
    echo.
    echo [ERROR] Tests failed — aborting build
    exit /b 1
)

:: -----------------------------------------------------------
:: 4. Clean previous build
:: -----------------------------------------------------------
echo.
echo [STEP] Cleaning previous build...
if exist "dist\PGXDocsStudio" rmdir /s /q "dist\PGXDocsStudio"
if exist "build\PGXDocsStudio" rmdir /s /q "build\PGXDocsStudio"

:: -----------------------------------------------------------
:: 5. Run PyInstaller
:: -----------------------------------------------------------
echo.
echo [STEP] Building with PyInstaller...
%PYTHON% -m PyInstaller pgxdocs.spec --noconfirm
if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller build failed
    exit /b 1
)

:: -----------------------------------------------------------
:: 6. Copy Docs
:: -----------------------------------------------------------
echo.
echo [STEP] Copying documentation files...
if exist "Docs\PGX" (
    xcopy "Docs\PGX" "dist\PGXDocsStudio\Docs\PGX\" /E /I /Q /Y
    if errorlevel 1 (
        echo [WARNING] Failed to copy Docs\PGX
    )
) else (
    echo [WARNING] Docs\PGX not found — skipping
)

:: -----------------------------------------------------------
:: 7. Verify
:: -----------------------------------------------------------
echo.
if exist "dist\PGXDocsStudio\PGXDocsStudio.exe" (
    echo ============================================================
    echo   BUILD SUCCESSFUL
    echo   Output: dist\PGXDocsStudio\PGXDocsStudio.exe
    echo ============================================================
) else (
    echo [ERROR] PGXDocsStudio.exe not found in dist\PGXDocsStudio\
    exit /b 1
)

endlocal
