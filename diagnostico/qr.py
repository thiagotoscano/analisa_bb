"""
Leva um texto da maquina do banco para fora, por QR code na tela.

A maquina do banco nao tem como mandar arquivo para ca. O celular le o QR
e entrega o texto exato, sem o erro de leitura de uma foto da tela.

Os numeros longos e os codigos de CAR sao mascarados antes, como no
relatorio da prova. Mesmo assim, so use com saida de diagnostico: nunca
com planilha de dados.

Para colar um texto qualquer, sem Python, use o qr.bat: ele abre o qr.html,
que faz o mesmo no navegador e tambem le os blocos de volta.

Uso:
    python diagnostico\\qr.py                    o que estiver copiado (Ctrl+C)
    python diagnostico\\qr.py saidas\\prova_gleba.txt
    python algum_programa.py 2>&1 | python diagnostico\\qr.py -

Gera saidas\\<nome>_qr.html e abre no navegador. Texto grande vira varios
QR, numerados: leia em ordem e cole tudo junto.

Precisa do segno. Sem internet, instale pelo pacote que vem no repositorio:
    .venv\\Scripts\\python.exe -m pip install --no-index pacotes\\segno-1.6.6-py3-none-any.whl
"""

from __future__ import annotations

import argparse
import base64
import html
import re
import sys
import zlib
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from diagnostico.prova_gleba import mascarar  # noqa: E402

SAIDAS = RAIZ / "saidas"

# Cabe com folga num QR que a camera de celular comum le a meio metro da tela.
TAMANHO = 600

# Texto que passa disto vai compactado: zlib, e depois base32 sem o "=".
# Base32 so tem maiuscula e digito, e o QR guarda isso no modo
# alfanumerico, mais denso que o de bytes. O celular le como texto comum.
# A primeira prova completa deu 75 QR em texto puro.
LIMITE_TEXTO = 3
TAMANHO_COMPACTO = 1700
MARCA = "AQR"

INSTALAR = (
    r".venv\Scripts\python.exe -m pip install --no-index "
    r"pacotes\segno-1.6.6-py3-none-any.whl"
)


def pedacos(texto: str, tamanho: int = TAMANHO) -> list[str]:
    """Divide em blocos de ate `tamanho` caracteres, quebrando entre linhas."""
    blocos: list[str] = []
    atual = ""

    for linha in texto.splitlines(keepends=True):
        while len(linha) > tamanho:
            if atual:
                blocos.append(atual)
                atual = ""
            blocos.append(linha[:tamanho])
            linha = linha[tamanho:]

        if len(atual) + len(linha) > tamanho:
            blocos.append(atual)
            atual = ""

        atual += linha

    if atual.strip() or not blocos:
        blocos.append(atual)

    return blocos


def compactar(texto: str, tamanho: int = TAMANHO_COMPACTO) -> list[str]:
    """Blocos AQR.<ordem>.<total>.<base32>, prontos para o QR."""
    dados = base64.b32encode(zlib.compress(texto.encode("utf-8"), 9))
    corpo = dados.decode("ascii").rstrip("=")
    fatias = [corpo[i:i + tamanho] for i in range(0, len(corpo), tamanho)] or [""]
    total = len(fatias)

    return [f"{MARCA}.{ordem}.{total}.{fatia}" for ordem, fatia in enumerate(fatias, 1)]


def descompactar(colado: str) -> str:
    """
    O caminho de volta, deste lado. Aceita os blocos colados em qualquer
    ordem e com texto em volta, separados por espaco ou quebra de linha.
    """
    # Cada bloco e uma linha so: o que vem depois de um espaco ou quebra de
    # linha ja nao faz parte dele, mesmo sendo letra.
    achados = re.findall(rf"{MARCA}\.(\d+)\.(\d+)\.([A-Z2-7]+)", colado.upper())

    if not achados:
        raise ValueError("nenhum bloco AQR no texto")

    total = int(achados[0][1])
    por_ordem = {int(ordem): corpo for ordem, _, corpo in achados}
    faltando = sorted(set(range(1, total + 1)) - set(por_ordem))

    if faltando:
        raise ValueError(f"faltam os blocos {faltando} de {total}")

    corpo = "".join(por_ordem[i] for i in range(1, total + 1))
    corpo += "=" * (-len(corpo) % 8)

    return zlib.decompress(base64.b32decode(corpo)).decode("utf-8")


def pagina(texto: str, titulo: str) -> str:
    """
    Pagina HTML com um QR por bloco. O texto vai mascarado.

    Texto curto vai como esta, legivel no celular. Longo vai compactado,
    e o texto mascarado aparece por inteiro no fim da pagina: e o que sai
    da maquina, e quem le precisa poder conferir.
    """
    import segno

    mascarado = mascarar(texto)
    blocos = pedacos(mascarado)
    compacto = len(blocos) > LIMITE_TEXTO

    if compacto:
        blocos = compactar(mascarado)

    total = len(blocos)
    partes = []

    for ordem, bloco in enumerate(blocos, start=1):
        if compacto:
            qr = segno.make(bloco, error="l", micro=False)
            partes.append(
                f"<section><h2>{ordem} de {total}</h2>{qr.svg_inline(scale=4)}</section>"
            )
            continue

        conteudo = f"[{ordem}/{total}]\n{bloco}" if total > 1 else bloco
        # UTF-8 declarado. Sem isso o segno grava em Latin-1, e o leitor do
        # celular adivinha Shift_JIS: OPERACAO acentuado chegou como
        # "OPERAﾇﾃO" na primeira leitura.
        qr = segno.make(conteudo, error="l", micro=False, encoding="utf-8")
        partes.append(
            f'<section><h2>{ordem} de {total}</h2>{qr.svg_inline(scale=5)}'
            f"<pre>{html.escape(bloco)}</pre></section>"
        )

    return (
        "<!DOCTYPE html><html lang='pt-BR'><meta charset='utf-8'>"
        f"<title>{html.escape(titulo)}</title>"
        "<style>body{font-family:sans-serif;margin:24px}"
        "section{display:flex;gap:24px;align-items:flex-start;"
        "page-break-after:always;margin-bottom:48px}"
        "pre{font-size:11px;max-width:60ch;white-space:pre-wrap;color:#555}"
        "</style>"
        f"<h1>{html.escape(titulo)}</h1>"
        + (
            "<p>Compactado: o celular mostra só letras e números. Leia todos e "
            "cole tudo junto; a ordem não importa. Abaixo dos códigos está o "
            "texto que eles levam.</p>"
            if compacto else
            "<p>Leia com a câmera do celular, em ordem.</p>"
        )
        + "<p>Números longos e CAR saem só com o final.</p>" + "".join(partes)
        + (f"<h2>O que os códigos levam</h2><pre>{html.escape(mascarado)}</pre>"
           if compacto else "")
        + "</html>"
    )


def gerar(texto: str, nome: str, abrir: bool = True) -> Path | None:
    """Grava saidas/<nome>_qr.html. Sem o segno, explica e devolve None."""
    try:
        conteudo = pagina(texto, nome)
    except ImportError:
        print("\nPara mostrar em QR code, instale o segno uma vez:")
        print(f"    {INSTALAR}")
        return None

    SAIDAS.mkdir(exist_ok=True)
    destino = SAIDAS / f"{nome}_qr.html"
    destino.write_text(conteudo, encoding="utf-8")

    if abrir:
        webbrowser.open(destino.resolve().as_uri())

    return destino


def copiado() -> str:
    """
    O texto da area de transferencia.

    Pelo tkinter, que vem com o Python. Se ele faltar, pelo PowerShell,
    que todo Windows tem.
    """
    try:
        import tkinter

        janela = tkinter.Tk()
        janela.withdraw()
        try:
            return janela.clipboard_get()
        finally:
            janela.destroy()
    except Exception:
        import subprocess

        saida = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"],
            capture_output=True, check=False,
        )
        return saida.stdout.decode("utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description="Texto em QR code, mascarado")
    parser.add_argument(
        "arquivo", nargs="?",
        help="arquivo de texto, - para ler da entrada, ou nada para usar o copiado",
    )
    parser.add_argument(
        "--ler", action="store_true",
        help="o contrario: recebe os blocos AQR colados e mostra o texto",
    )
    args = parser.parse_args()

    if args.ler:
        bruto = (
            sys.stdin.read() if args.arquivo in (None, "-")
            else Path(args.arquivo).read_text(encoding="utf-8-sig")
        )
        sys.stdout.reconfigure(encoding="utf-8")
        print(descompactar(bruto))
        return 0

    if not args.arquivo:
        texto, nome = copiado(), "copiado"
        if not texto.strip():
            print("Não há texto copiado. Selecione o texto, aperte Ctrl+C e rode de novo.")
            return 1
    elif args.arquivo == "-":
        texto, nome = sys.stdin.read(), "entrada"
    else:
        caminho = Path(args.arquivo)
        texto = caminho.read_text(encoding="utf-8-sig", errors="replace")
        nome = caminho.stem

    destino = gerar(texto, nome)

    if destino is None:
        return 1

    print(f"QR code em {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
