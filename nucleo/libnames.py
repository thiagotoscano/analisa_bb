"""
Atribuicao de libraries com relatorio individual.

O programa antigo submetia todas as libnames em um unico bloco. Com
dezenas de librefs apontando para diretorios e schemas de permissao
diferente por usuario, falha parcial e o caso normal - e um unico ERROR
no log derrubava a sessao inteira, sem dizer qual library falhou.

Aqui cada libname e atribuida isoladamente e verificada com a funcao
libref() do SAS, que devolve 0 quando a library esta atribuida. O
resultado e um relatorio por libref, nao um sucesso ou fracasso global.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from string import Template

import pandas as pd


RAIZ = Path(__file__).resolve().parent.parent
ARQUIVO_PADRAO = RAIZ / "sas" / "libnames" / "padrao_dirag.sas"
ARQUIVO_OPCIONAIS = RAIZ / "sas" / "libnames" / "conexoes_opcionais.sas.tmpl"

MARCA = "ANALISA_LIB"


@dataclass(frozen=True)
class Conjunto:
    """Um arquivo .sas de libnames que o usuario pode escolher."""

    nome: str
    caminho: Path
    descricao: str
    librefs: int

    def __str__(self) -> str:
        return self.nome


def listar_conjuntos(pasta: Path | None = None) -> list[Conjunto]:
    """
    Conjuntos de libnames disponiveis em sas/libnames/.

    Um conjunto e so um arquivo .sas com comandos libname. Acrescentar um
    e copiar um arquivo para a pasta - nao mexe em codigo. A descricao sai
    de um comentario /* @descricao: ... */ no topo; sem ele, fica vazia.

    O .tmpl das conexoes opcionais fica de fora: ele tem marcadores de
    senha e nao e um conjunto que se atribua sozinho.
    """
    pasta = pasta or (RAIZ / "sas" / "libnames")

    if not pasta.exists():
        return []

    achados: list[Conjunto] = []

    for arquivo in sorted(pasta.glob("*.sas")):
        try:
            _, libnames = ler_programa(arquivo)
        except Exception:
            continue

        achado = re.search(
            r"/\*\s*@descricao:\s*(.*?)\s*\*/",
            arquivo.read_text(encoding="utf-8"),
        )

        achados.append(
            Conjunto(
                nome=arquivo.stem,
                caminho=arquivo,
                descricao=achado.group(1) if achado else "",
                librefs=len(libnames),
            )
        )

    # o maior primeiro: e o padrao de quem quer navegar o catalogo inteiro
    return sorted(achados, key=lambda c: -c.librefs)


@dataclass(frozen=True)
class Atribuicao:
    """Resultado da tentativa de atribuir uma library."""

    libref: str
    engine: str
    atribuida: bool
    detalhe: str
    comando: str


# ============================================================
# LEITURA DO ARQUIVO SAS
# ============================================================

def _sem_comentarios(texto: str) -> str:
    """Remove comentarios /* ... */ para nao confundir o separador."""
    return re.sub(r"/\*.*?\*/", " ", texto, flags=re.DOTALL)


def ler_programa(caminho: Path = ARQUIVO_PADRAO) -> tuple[str, list[tuple[str, str, str]]]:
    """
    Separa o preambulo dos comandos libname.

    Devolve o preambulo (options e %let, submetidos uma unica vez antes de
    tudo) e a lista de (libref, engine, comando) na ordem do arquivo.
    """
    if not caminho.exists():
        raise FileNotFoundError(f"Programa de libnames nao encontrado: {caminho}")

    limpo = _sem_comentarios(caminho.read_text(encoding="utf-8"))

    preambulo: list[str] = []
    libnames: list[tuple[str, str, str]] = []

    for bruto in limpo.split(";"):
        comando = " ".join(bruto.split())

        if not comando:
            continue

        achado = re.match(r"(?i)^libname\s+(\w+)\s+(.*)$", comando)

        if achado:
            libref = achado.group(1).upper()
            resto = achado.group(2).strip()
            engine = "diretorio" if resto.startswith('"') else resto.split()[0].lower()
            libnames.append((libref, engine, comando + ";"))
        elif re.match(r"(?i)^(options|%let)\b", comando):
            preambulo.append(comando + ";")

    return "\n".join(preambulo), libnames


def montar_opcionais(
    credenciais: dict[str, str],
    caminho: Path = ARQUIVO_OPCIONAIS,
) -> list[tuple[str, str, str]]:
    """
    Monta os blocos de conexao que exigem senha.

    Um bloco so e gerado quando a senha correspondente foi informada. Sem
    senha nao ha bloco, e portanto nada aparece no log do SAS.
    """
    if not caminho.exists():
        return []

    texto = caminho.read_text(encoding="utf-8")
    blocos: list[tuple[str, str, str]] = []

    padrao = re.compile(
        r"/\* --- BLOCO (\w+) --- \*/(.*?)/\* --- FIM \1 --- \*/",
        re.DOTALL,
    )

    for achado in padrao.finditer(texto):
        nome = achado.group(1)
        corpo = achado.group(2).strip()

        if not credenciais.get(f"{nome}_password"):
            continue

        try:
            montado = Template(corpo).substitute(credenciais)
        except KeyError as erro:
            raise ValueError(
                f"Credencial ausente para o bloco {nome}: {erro}"
            ) from erro

        libref = re.search(r"(?i)libname\s+(\w+)", montado)
        engine = re.search(r"(?i)libname\s+\w+\s+(\w+)", montado)

        blocos.append(
            (
                libref.group(1).upper() if libref else nome.upper(),
                engine.group(1).lower() if engine else "?",
                montado,
            )
        )

    return blocos


# ============================================================
# ATRIBUICAO
# ============================================================

def _erro_do_log(log: str) -> str:
    """Primeira linha de ERROR do log, encurtada para caber no relatorio."""
    for linha in log.splitlines():
        despido = linha.strip()
        if despido.startswith("ERROR"):
            return despido[:160]
    return "nao atribuida (sem ERROR explicito no log)"


def atribuir_uma(sas, libref: str, engine: str, comando: str) -> Atribuicao:
    """Atribui uma library e confirma com libref()."""
    codigo = (
        f"{comando}\n"
        f"%put {MARCA}={libref} RC=%sysfunc(libref({libref}));"
    )

    try:
        log = sas.submit(codigo, results="TEXT").get("LOG", "")
    except Exception as erro:
        return Atribuicao(libref, engine, False, f"{type(erro).__name__}: {erro}"[:160], comando)

    if f"{MARCA}={libref} RC=0" in log:
        return Atribuicao(libref, engine, True, "", comando)

    return Atribuicao(libref, engine, False, _erro_do_log(log), comando)


def atribuir_todas(
    sas,
    credenciais: dict[str, str] | None = None,
    progresso=None,
    caminho: Path | None = None,
) -> pd.DataFrame:
    """
    Executa o preambulo e atribui todas as libraries, uma por vez.

    `progresso` e um callback opcional (feito, total, libref) para a barra
    de progresso da interface - sao mais de 70 submissoes e o usuario
    precisa ver o andamento.

    Devolve um DataFrame com uma linha por libref.
    """
    preambulo, libnames = ler_programa(caminho or ARQUIVO_PADRAO)

    if preambulo:
        sas.submit(preambulo, results="TEXT")

    itens = list(libnames) + montar_opcionais(credenciais or {})
    total = len(itens)
    resultados: list[Atribuicao] = []

    for indice, (libref, engine, comando) in enumerate(itens, start=1):
        if progresso is not None:
            progresso(indice, total, libref)

        resultados.append(atribuir_uma(sas, libref, engine, comando))

    return pd.DataFrame(
        [
            {
                "libref": r.libref,
                "engine": r.engine,
                "situacao": "atribuida" if r.atribuida else "falhou",
                "detalhe": r.detalhe,
            }
            for r in resultados
        ]
    )


def resumir(relatorio: pd.DataFrame) -> tuple[int, int]:
    """Devolve (atribuidas, falhas)."""
    if relatorio.empty:
        return 0, 0

    atribuidas = int((relatorio["situacao"] == "atribuida").sum())
    return atribuidas, len(relatorio) - atribuidas
