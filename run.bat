@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PYTHON=python"
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"

if not exist "output" mkdir "output"

echo [1/2] Модульные тесты и авто-аудит
%PYTHON% -m unittest discover -s tests -v
if errorlevel 1 exit /b 1

echo [2/2] Синтаксис, диагностика и предметные примеры
powershell -NoProfile -ExecutionPolicy Bypass -File "tests\test_syntax.ps1"
if errorlevel 1 exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -File "tests\test_errors.ps1"
if errorlevel 1 exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -File "tests\test_examples.ps1"
if errorlevel 1 exit /b 1

echo Все проверки пройдены.
exit /b 0
