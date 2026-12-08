@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"
set "PY="

py -3.12 -c "import sys" >nul 2>nul
if not errorlevel 1 set "PY=py -3.12"
if defined PY goto run

python -c "import sys" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto run

echo [!] Python не найден. Установи Python 3.12 и повтори запуск.
pause
exit /b 1

:run
%PY% launcher.py %*
if errorlevel 1 pause
endlocal