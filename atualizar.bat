@echo off
setlocal
cd /d "%~dp0"

echo === Atualizando ANALISA_BB a partir do GitHub ===
echo.

where git >nul 2>&1
if errorlevel 1 (
    echo Git nao encontrado no PATH. Instale o Git para Windows.
    pause
    exit /b 1
)

REM Trabalho local nao comitado seria perdido ou entraria em conflito com o
REM merge. Melhor parar e deixar a decisao com quem esta na maquina.
git diff --quiet
if errorlevel 1 goto sujo
git diff --cached --quiet
if errorlevel 1 goto sujo

echo [1/3] Baixando commits...
git pull --ff-only
if errorlevel 1 (
    echo.
    echo Pull recusado. Em geral e porque esta maquina tem commits proprios
    echo que nao estao no GitHub - o historico divergiu e o avanco direto
    echo nao e possivel. Confira com:  git log --oneline --graph --all
    pause
    exit /b 1
)

echo.
echo [2/3] Ambiente virtual...
if not exist ".venv\Scripts\python.exe" (
    echo Criando .venv ...
    python -m venv .venv
    if errorlevel 1 (
        echo Falha ao criar o ambiente virtual. Verifique a instalacao do Python.
        pause
        exit /b 1
    )
)

echo.
echo [3/3] Dependencias...
REM Barato quando nada mudou: o pip apenas confirma o que ja esta instalado.
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo Falha ao instalar as dependencias de requirements.txt.
    pause
    exit /b 1
)

echo.
echo === Atualizado ===
git log -1 --format="%%h  %%s"
echo.
echo Rode a plataforma com run_app.bat
pause
exit /b 0

:sujo
echo Ha alteracoes locais nao comitadas nesta maquina:
echo.
git status --short
echo.
echo Comite, descarte ou guarde (git stash) antes de atualizar.
pause
exit /b 1
