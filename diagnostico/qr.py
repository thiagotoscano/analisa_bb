"""
Leva um texto da maquina do banco para fora, por QR code na tela.

A maquina do banco nao tem como mandar arquivo para ca. O celular le o QR
e entrega o texto exato, sem o erro de leitura de uma foto da tela.

Os numeros longos e os codigos de CAR sao mascarados antes, como no
relatorio da prova. Mesmo assim, so use com saida de diagnostico: nunca
com planilha de dados.

Uso:
    python diagnostico\\qr.py saidas\\prova_gleba.txt
    python algum_programa.py 2>&1 | python diagnostico\\qr.py -

Gera saidas\\<nome>_qr.html e abre no navegador. Texto grande vira varios
QR, numerados: leia em ordem e cole tudo junto.

Precisa do segno. Sem internet, instale pelo pacote que vem no repositorio:
    .venv\\Scripts\\python.exe -m pip install --no-index pacotes\\segno-1.6.6-py3-none-any.whl
"""

from __future__ import annotations

import argparse
import html
import sys
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from diagnostico.prova_gleba import mascarar  # noqa: E402

SAIDAS = RAIZ / "saidas"

# Cabe com folga num QR que a camera de celular comum le a meio metro da tela.
TAMANHO = 600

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


def pagina(texto: str, titulo: str) -> str:
    """Pagina HTML com um QR por bloco. O texto vai mascarado."""
    import segno

    blocos = pedacos(mascarar(texto))
    total = len(blocos)
    partes = []

    for ordem, bloco in enumerate(blocos, start=1):
        conteudo = f"[{ordem}/{total}]\n{bloco}" if total > 1 else bloco
        qr = segno.make(conteudo, error="l", micro=False)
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
        "<p>Leia com a câmera do celular, em ordem. Números longos e CAR saem "
        "só com o final.</p>" + "".join(partes) + "</html>"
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Texto em QR code, mascarado")
    parser.add_argument("arquivo", help="arquivo de texto, ou - para ler da entrada")
    args = parser.parse_args()

    if args.arquivo == "-":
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
