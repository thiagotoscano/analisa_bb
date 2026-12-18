@echo off
setlocal

REM Copia o pacote deste pendrive para c:\export, onde o atualizar.bat o le.
REM Usa a pasta onde este .bat esta, entao funciona com qualquer letra de
REM unidade que o pendrive receber. Roda do pendrive, nao daqui:
REM exportar_pendrive.bat o copia para la a cada exportacao.

set "ORIGEM=%~dp0analisa_bb.bundle"
set "DESTINO=C:\export"

echo === Copiando o pacote para %DESTINO% ===
echo.

if not exist "%ORIGEM%" (
    echo Nao achei analisa_bb.bundle ao lado deste arquivo.
    echo Rode exportar_pendrive.bat na outra maquina primeiro.
    pause
    exit /b 1
)

if not exist "%DESTINO%" mkdir "%DESTINO%"

copy /y "%ORIGEM%" "%DESTINO%\analisa_bb.bundle" >nul
if errorlevel 1 (
    echo Falha ao copiar para %DESTINO%.
    pause
    exit /b 1
)

REM Confere a copia byte a byte: pendrive mal ejetado corrompe sem avisar.
fc /b "%ORIGEM%" "%DESTINO%\analisa_bb.bundle" >nul
if errorlevel 1 (
    echo A copia ficou diferente do original. Rode de novo.
    pause
    exit /b 1
)

echo Copiado e conferido.
where git >nul 2>&1
if not errorlevel 1 (
    echo.
    echo Versao no pacote:
    git bundle list-heads "%DESTINO%\analisa_bb.bundle" refs/heads/main
)

echo.
echo Agora rode atualizar.bat na pasta do ANALISA_BB.
pause
exit /b 0
