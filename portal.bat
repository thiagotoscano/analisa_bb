@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Ambiente virtual nao encontrado.
    echo Crie com:  python -m venv .venv
    echo Depois:    .venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)

REM Portal de pareceres nesta maquina: http://127.0.0.1:8601
".venv\Scripts\python.exe" -m portal %*
pause
