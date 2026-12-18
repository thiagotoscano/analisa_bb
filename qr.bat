@echo off
REM Mostra em QR code o texto copiado (Ctrl+C), para ler com o celular.
REM Numeros longos e codigos de CAR saem so com o final.
cd /d "%~dp0"
".venv\Scripts\python.exe" diagnostico\qr.py
if errorlevel 1 pause
