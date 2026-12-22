"""
O parecer em PDF (bloco 1.5): converte o .docx de documento.py, para o
PDF sair igual ao Word.

Quem converte, na ordem:
1. LibreOffice (soffice), se houver: é o caminho do servidor, na etapa 2;
2. o Word da máquina do analista, pelo COM, via PowerShell.

Sem nenhum dos dois, levanta SemConversor e a tela oferece imprimir a
folha pelo navegador (Salvar como PDF).

O Word exporta com IncludeDocProps desligado: o PDF sai sem autor nem
título nas propriedades. O comando vai codificado (-EncodedCommand), sem
arquivo .ps1, para não depender da política de execução de scripts.
"""

from __future__ import annotations

import base64
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PRAZO = 180  # segundos; o Word frio demora a abrir

LIBREOFFICE = (
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "LibreOffice" / "program" / "soffice.exe",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "LibreOffice" / "program" / "soffice.exe",
)

# ExportAsFixedFormat: arquivo, 17 = PDF, não abrir, 0 = para impressão,
# 0 = tudo, de, até, 0 = só o conteúdo, IncludeDocProps = falso, KeepIRM,
# 1 = marcadores pelos títulos, tags de estrutura, bitmap de fonte ausente,
# sem PDF/A.
WORD = r"""
$ErrorActionPreference = 'Stop'
$antes = @(Get-Process WINWORD -ErrorAction SilentlyContinue | ForEach-Object Id)
$word = New-Object -ComObject Word.Application
# O processo deste Word, para o Python encerrar se travar (o do analista fica).
@(Get-Process WINWORD -ErrorAction SilentlyContinue | Where-Object { $antes -notcontains $_.Id } |
  ForEach-Object Id) -join ',' | Set-Content -Encoding ascii '{pid}'
try {
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $doc = $word.Documents.Open('{entrada}', $false, $true, $false)
  try {
    $doc.ExportAsFixedFormat('{saida}', 17, $false, 0, 0, 1, 1, 0, $false, $true, 1, $true, $true, $false)
  } finally {
    $doc.Close(0)
  }
} finally {
  try { $word.Quit() } catch { }
  [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
"""


class SemConversor(RuntimeError):
    """Nem LibreOffice nem Word nesta máquina."""


class FalhaNaConversao(RuntimeError):
    pass


def libreoffice() -> str:
    achado = shutil.which("soffice") or shutil.which("libreoffice")
    if achado:
        return achado
    return next((str(p) for p in LIBREOFFICE if p.is_file()), "")


def tem_word() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"))
        return True
    except OSError:
        return False


def conversor() -> str:
    """'libreoffice', 'word' ou '' (nenhum)."""
    if libreoffice():
        return "libreoffice"
    if tem_word():
        return "word"
    return ""


def _rodar(comando: list[str], ao_falhar=None) -> None:
    try:
        r = subprocess.run(comando, capture_output=True, timeout=PRAZO,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as erro:
        if ao_falhar:
            ao_falhar()
        raise FalhaNaConversao(f"a conversão passou de {PRAZO} s") from erro
    if r.returncode != 0:
        if ao_falhar:
            ao_falhar()
        raise FalhaNaConversao(_motivo(_texto(r.stderr or r.stdout))
                               or f"código {r.returncode}")


def _texto(saida: bytes) -> str:
    """O PowerShell 5.1 escreve na página de código do console (OEM), não em UTF-8."""
    try:
        return saida.decode("utf-8")
    except UnicodeDecodeError:
        return saida.decode("oem" if sys.platform == "win32" else "latin-1", "replace")


def _motivo(saida: str) -> str:
    """A primeira linha de erro; o PowerShell manda o erro em CLIXML."""
    erros = re.findall(r'<S S="Error">(.*?)</S>', saida, re.S)
    if erros:
        saida = html.unescape("".join(erros)).replace("_x000D__x000A_", "\n")
    linhas = [l.strip() for l in saida.splitlines() if l.strip()]
    return linhas[0][:300] if linhas else ""


def _comando_word(entrada: Path, saida: Path, pid: Path) -> list[str]:
    def literal(p: Path) -> str:  # dentro de aspas simples do PowerShell
        return str(p).replace("'", "''")

    script = (WORD.replace("{entrada}", literal(entrada)).replace("{saida}", literal(saida))
              .replace("{pid}", literal(pid)))
    codificado = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", codificado]


def _encerrar_word(arquivo: Path) -> None:
    """Fecha só o Word que a conversão abriu, se ele ficou para trás."""
    try:
        ids = [i for i in arquivo.read_text(encoding="ascii").strip().split(",") if i.isdigit()]
    except OSError:
        return
    for i in ids:
        subprocess.run(["taskkill", "/PID", i, "/F"], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def converter(docx: bytes) -> bytes:
    quem = conversor()
    if not quem:
        raise SemConversor("sem Word nem LibreOffice nesta máquina")
    with tempfile.TemporaryDirectory(prefix="analisa_pdf_") as pasta:
        entrada = Path(pasta) / "parecer.docx"
        saida = Path(pasta) / "parecer.pdf"
        entrada.write_bytes(docx)
        if quem == "libreoffice":
            _rodar([libreoffice(), "--headless", "--norestore", "--convert-to", "pdf",
                    "--outdir", pasta, str(entrada)])
        else:
            pid = Path(pasta) / "word.pid"
            _rodar(_comando_word(entrada, saida, pid), lambda: _encerrar_word(pid))
        if not saida.is_file() or saida.read_bytes()[:5] != b"%PDF-":
            raise FalhaNaConversao("o conversor não gerou o PDF")
        return saida.read_bytes()
