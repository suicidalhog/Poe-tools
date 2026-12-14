@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys, tkinter; assert sys.version_info >= (3,11)" >nul 2>&1
    if not errorlevel 1 goto runpy
)
where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys, tkinter; assert sys.version_info >= (3,11)" >nul 2>&1
    if not errorlevel 1 goto runpython
)
echo Python 3.11+ com Tcl/Tk nao encontrado.
echo Instale pelo site https://www.python.org/downloads/windows/ e marque Add Python to PATH.
pause
exit /b 1
:runpy
py -3 overlay.py %*
goto result
:runpython
python overlay.py %*
:result
if errorlevel 1 (
    echo Falha ao iniciar ou outra instancia aberta. Confira a mensagem acima.
    echo Logs: %%LOCALAPPDATA%%\WraeclastOverlay\overlay.log
    pause
    exit /b 1
)
exit /b 0
