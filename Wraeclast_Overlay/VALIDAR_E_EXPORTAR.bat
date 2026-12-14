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
echo Python 3.11+ com Tcl/Tk necessario.
pause
exit /b 1
:runpy
py -3 -B coletar_validacao.py --out "%USERPROFILE%\Downloads\Wraeclast_Validacao_%RANDOM%_%RANDOM%" --engines
set "RC=%ERRORLEVEL%"
goto done
:runpython
python -B coletar_validacao.py --out "%USERPROFILE%\Downloads\Wraeclast_Validacao_%RANDOM%_%RANDOM%" --engines
set "RC=%ERRORLEVEL%"
:done
echo Codigo de saida: %RC%. Revise o ZIP indicado antes de compartilhar.
pause
exit /b %RC%
