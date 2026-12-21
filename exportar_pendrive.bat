@echo off
setlocal
cd /d "%~dp0"

REM O mesmo pacote de exportar.bat, ja copiado para a pasta do pendrive.
REM Outro destino: exportar_pendrive.bat "G:\outra\pasta"

set "DESTINO=F:\ANALISA_BB_TESTES\export"
if not "%~1"=="" set "DESTINO=%~1"

echo === Gerando o pacote e copiando para %DESTINO% ===
echo.

where git >nul 2>&1
if errorlevel 1 (
    echo Git nao encontrado no PATH.
    pause
    exit /b 1
)

REM O pendrive e criptografado: se ainda nao foi aberto, a unidade nao
REM aparece. Melhor avisar antes de gastar tempo gerando o bundle.
if not exist "%DESTINO%\.." (
    echo A pasta %DESTINO% nao esta acessivel.
    echo Conecte e desbloqueie o pendrive e rode de novo.
    pause
    exit /b 1
)

if not exist "export" mkdir "export"

git bundle create "export\analisa_bb.bundle" --all
if errorlevel 1 (
    echo Falha ao gerar o bundle.
    pause
    exit /b 1
)

copy /y "INSTALAR.md" "export\INSTALAR.md" >nul

echo.
git bundle verify "export\analisa_bb.bundle"
if errorlevel 1 (
    echo O bundle gerado nao passou na verificacao.
    pause
    exit /b 1
)

if not exist "%DESTINO%" mkdir "%DESTINO%"

copy /y "export\analisa_bb.bundle" "%DESTINO%\analisa_bb.bundle" >nul
if errorlevel 1 (
    echo Falha ao copiar o bundle para %DESTINO%.
    pause
    exit /b 1
)
copy /y "export\INSTALAR.md" "%DESTINO%\INSTALAR.md" >nul
REM O importar viaja junto: se o pendrive for trocado, ele volta sozinho.
copy /y "importar.bat" "%DESTINO%\importar.bat" >nul
REM A pagina de QR tambem: so precisa de navegador, entao serve na outra
REM maquina mesmo quando o Git ou o Python dela nao funcionam.
copy /y "qr.html" "%DESTINO%\qr.html" >nul
copy /y "qr.bat" "%DESTINO%\qr.bat" >nul

REM Confere a copia, nao so o original: pendrive mal ejetado corrompe.
git bundle verify "%DESTINO%\analisa_bb.bundle" >nul 2>&1
if errorlevel 1 (
    echo A copia em %DESTINO% nao passou na verificacao. Rode de novo.
    pause
    exit /b 1
)

echo.
echo === Pronto ===
git log -1 --format="Ultimo commit no pacote: %%h  %%s"
echo Copiado para %DESTINO%\analisa_bb.bundle
echo.
echo Na outra maquina, copie o bundle para c:\export por cima do antigo
echo e rode atualizar.bat.
pause
exit /b 0
