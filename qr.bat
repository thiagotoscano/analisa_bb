@echo off
REM Abre a pagina que transforma texto em QR code, para ler com o celular.
REM Cole o texto nela (Ctrl+V). A aba "Ler blocos AQR" faz o caminho de volta.
REM So precisa de um navegador: funciona do pendrive, em qualquer maquina.
REM Numeros longos e codigos de CAR saem so com o final.
start "" "%~dp0qr.html"
