@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
  if not errorlevel 1 goto usepy
)
where python >nul 2>nul
if not errorlevel 1 (
  python -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
  if not errorlevel 1 goto usepython
)
echo Instale Python 3.11+ com Tkinter e SQLite.
pause
exit /b 1
:usepy
py -3 -B GERAR_RETORNO.py %*
set "RC=%ERRORLEVEL%"
goto done
:usepython
python -B GERAR_RETORNO.py %*
set "RC=%ERRORLEVEL%"
:done
echo Codigo de saida: %RC%
pause
exit /b %RC%
