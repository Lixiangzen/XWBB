@echo off
rem ---------------------------------------------------------------------------
rem Windows 7 compatible build wrapper.
rem
rem All real logic lives in build.py, because .bat files with UTF-8 Chinese
rem text get mangled by the cmd.exe codepage and truncate commands.
rem This file stays pure ASCII on purpose.
rem
rem Requires Python 3.7 + PyInstaller 5.13.2 (see build.py for the reasons).
rem ---------------------------------------------------------------------------
setlocal

set "PYEXE="

rem 1) project-local build environment (preferred)
if exist "%~dp0.buildenv\python37-32\python.exe" (
    set "PYEXE=%~dp0.buildenv\python37-32\python.exe"
)

rem 2) any Python on PATH is fine -- build.py locates Python 3.7 itself
if not defined PYEXE (
    for %%p in (python.exe) do (
        if not defined PYEXE set "PYEXE=%%~$PATH:p"
    )
)

if not defined PYEXE (
    echo [ERROR] No Python found on PATH.
    echo         Install Python 3.7.9 32-bit and make sure "python" works:
    echo         https://www.python.org/ftp/python/3.7.9/python-3.7.9.exe
    pause
    exit /b 1
)

cd /d "%~dp0"
"%PYEXE%" "%~dp0build.py"
set "RC=%ERRORLEVEL%"

echo.
if not "%RC%"=="0" echo Build finished with errors.
pause
exit /b %RC%
