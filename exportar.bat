@echo off
setlocal
cd /d "%~dp0"

REM A outra maquina nao alcanca o GitHub (403 no proxy do banco), entao a
REM atualizacao dela vem por bundle: um arquivo unico que o Git trata como
REM repositorio remoto. Este .bat regenera esse arquivo; atualizar.bat, do
REM outro lado, puxa dele. Ver export\RESTAURAR.md.

echo === Gerando o pacote para a maquina sem acesso ao GitHub ===
echo.

where git >nul 2>&1
if errorlevel 1 (
    echo Git nao encontrado no PATH.
    pause
    exit /b 1
)

if not exist "export" mkdir "export"

REM --all para levar todas as refs; um bundle so de main deixaria de fora
REM qualquer outro ramo e o historico ficaria incompleto no destino.
git bundle create "export\analisa_bb.bundle" --all
if errorlevel 1 (
    echo Falha ao gerar o bundle.
    pause
    exit /b 1
)

REM O guia de instalacao e versionado na raiz, mas quem recebe o pacote
REM ainda nao tem o repositorio - entao ele viaja junto, dentro de export.
copy /y "INSTALAR.md" "export\INSTALAR.md" >nul

echo.
git bundle verify "export\analisa_bb.bundle"
if errorlevel 1 (
    echo O bundle gerado nao passou na verificacao.
    pause
    exit /b 1
)

echo.
echo === Pronto ===
git log -1 --format="Ultimo commit no pacote: %%h  %%s"
echo.
echo Copie export\analisa_bb.bundle para a pasta c:\export da outra maquina,
echo por cima do arquivo antigo, e rode atualizar.bat la.
pause
exit /b 0
