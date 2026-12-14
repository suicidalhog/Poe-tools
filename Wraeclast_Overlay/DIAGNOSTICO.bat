@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys, tkinter; assert sys.version_info >= (3,11)" >nul 2>&1
    if not errorlevel 1 goto runpy
)
python -c "import sys, tkinter; assert sys.version_info >= (3,11)" >nul 2>&1
if errorlevel 1 (
    echo Python 3.11+ com Tcl/Tk indisponivel.
    pause
    exit /b 1
)
python -m unittest -v
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
:runpy
py -3 -m unittest -v
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
