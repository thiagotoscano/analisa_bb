@echo off
setlocal
cd /d "%~dp0"

echo === Atualizando ANALISA_BB ===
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
REM Funciona igual nos dois casos: origin sendo o GitHub, ou sendo o arquivo
REM c:\export\analisa_bb.bundle na maquina que nao alcanca a internet. No
REM caso do bundle, copie o arquivo novo antes de rodar - o Git le o que
REM estiver la, e um bundle velho atualiza para um estado velho, sem erro.
git pull --ff-only
if errorlevel 1 (
    echo.
    echo Pull recusado. Leia a mensagem do Git acima - ela costuma ser exata.
    echo Os tres casos comuns:
    echo   - "untracked working tree files would be overwritten": existe aqui
    echo     um arquivo com o mesmo nome de um que vem no pull, criado a mao e
    echo     fora do Git. Apague-o; o pull traz a versao do repositorio.
    echo   - historico divergiu: esta maquina tem commits proprios.
    echo   - o remoto nao respondeu.
    echo Confira com:
    echo     git remote -v
    echo     git log --oneline --graph --all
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

REM Opcional: so serve para mostrar diagnostico em QR code. Vem do proprio
REM repositorio, sem internet, e uma falha aqui nao impede o resto.
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check --no-index pacotes\segno-1.6.6-py3-none-any.whl >nul 2>&1
if errorlevel 1 echo Aviso: o segno nao instalou. O QR code dos diagnosticos fica indisponivel.

echo.
echo === Atualizado ===
git log -1 --format="%%h  %%s"
echo.
echo Se a plataforma estava aberta, feche a janela preta do run_app.bat.
echo Depois, rode a plataforma com run_app.bat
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
