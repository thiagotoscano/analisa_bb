"""
Catalogo de libraries, tabelas e colunas.

Duas correcoes em relacao ao codigo anterior:

1. dictionary.libnames devolve uma linha por caminho concatenado, nao uma
   por library. O inventario antigo tinha 54 linhas para muito menos
   librefs - MAPS aparecia 6 vezes. Todas as consultas aqui usam DISTINCT.

2. Nenhum identificador vai para o SAS sem passar por validar_nome(). Um
   libref ou nome de tabela vindo da interface e entrada de usuario, e
   dentro de um PROC SQL nao existe parametro ligado - a unica defesa e
   recusar o que nao for um nome SAS valido.
"""

from __future__ import annotations

import re

import pandas as pd


NOME_SAS = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,31}$")

MARCA_CONTAGEM = "ANALISA_N"


class NomeInvalido(ValueError):
    """Identificador que nao e um nome SAS valido."""


def validar_nome(valor: str, papel: str = "nome") -> str:
    """
    Aceita apenas nomes SAS validos: comeca com letra ou sublinhado, ate 32
    caracteres, sem espaco, aspas ou ponto e virgula.

    Recusar e melhor do que escapar. Um nome que nao passa aqui nao e um
    nome de tabela - e uma tentativa de injetar codigo, ou um bug.
    """
    limpo = (valor or "").strip()

    if not NOME_SAS.match(limpo):
        raise NomeInvalido(f"{papel} invalido para o SAS: {valor!r}")

    return limpo.upper()


def _submeter(sas, codigo: str) -> str:
    """Submete e devolve o LOG, levantando se houver ERROR."""
    log = sas.submit(codigo, results="TEXT").get("LOG", "")

    if "ERROR:" in log.upper():
        for linha in log.splitlines():
            if linha.strip().upper().startswith("ERROR"):
                raise RuntimeError(linha.strip())
        raise RuntimeError("Erro no SAS sem linha ERROR identificavel.")

    return log


# ============================================================
# INVENTARIO
# ============================================================

def inventario_libraries(sas) -> pd.DataFrame:
    """Libraries atribuidas, sem as duplicatas de caminho concatenado."""
    _submeter(
        sas,
        """
        proc sql;
            create table work.analisa_libraries as
            select distinct libname, engine, path
              from dictionary.libnames
             order by libname, path;
        quit;
        """,
    )

    return sas.sasdata2dataframe(table="analisa_libraries", libref="WORK")


def listar_tabelas(sas, libref: str) -> pd.DataFrame:
    """
    Tabelas e views de uma library.

    Para libraries DB2 e PostgreSQL isso consulta metadados remotos e pode
    demorar. nobs costuma vir ausente ou negativo em engines externas - a
    contagem confiavel vem de contar_registros().
    """
    lib = validar_nome(libref, "libref")

    _submeter(
        sas,
        f"""
        proc sql;
            create table work.analisa_tabelas as
            select distinct libname, memname, memtype, nobs, nvar
              from dictionary.tables
             where libname = '{lib}'
             order by memname;
        quit;
        """,
    )

    return sas.sasdata2dataframe(table="analisa_tabelas", libref="WORK")


def listar_colunas(sas, libref: str, tabela: str) -> pd.DataFrame:
    """Colunas de uma tabela, na ordem em que existem nela."""
    lib = validar_nome(libref, "libref")
    mem = validar_nome(tabela, "tabela")

    _submeter(
        sas,
        f"""
        proc sql;
            create table work.analisa_colunas as
            select distinct varnum, name, type, length, format, informat, label
              from dictionary.columns
             where libname = '{lib}' and memname = '{mem}'
             order by varnum;
        quit;
        """,
    )

    return sas.sasdata2dataframe(table="analisa_colunas", libref="WORK")


# ============================================================
# VOLUME
# ============================================================

def contar_registros(sas, libref: str, tabela: str, onde: str = "") -> int:
    """
    Conta os registros que a extracao traria, aplicando o mesmo filtro.

    Chamar antes de extrair. E o que separa uma consulta de 18 linhas de
    uma que traria a tabela inteira para a memoria do Python.

    `onde` deve vir de consulta.montar_where(), nunca de texto digitado
    direto pelo usuario.
    """
    lib = validar_nome(libref, "libref")
    mem = validar_nome(tabela, "tabela")
    filtro = f"where {onde}" if onde.strip() else ""

    log = _submeter(
        sas,
        f"""
        proc sql noprint;
            select count(*) into :analisa_n trimmed
              from {lib}.{mem}
             {filtro};
        quit;
        %put {MARCA_CONTAGEM}=&analisa_n;
        """,
    )

    achado = re.search(rf"{MARCA_CONTAGEM}=(\d+)", log)

    if not achado:
        raise RuntimeError("O SAS nao devolveu a contagem de registros.")

    return int(achado.group(1))


def extrair(
    sas,
    libref: str,
    tabela: str,
    colunas: list[str] | None = None,
    onde: str = "",
    limite: int | None = None,
) -> pd.DataFrame:
    """
    Traz os dados para o Python.

    Colunas e filtro sao aplicados no SAS, antes da transferencia. Trazer
    tudo e filtrar em pandas desperdicaria rede e memoria, e no caso de
    tabelas DB2 grandes simplesmente nao termina.
    """
    lib = validar_nome(libref, "libref")
    mem = validar_nome(tabela, "tabela")

    opcoes: dict[str, str | int] = {}

    if colunas:
        validadas = [validar_nome(c, "coluna") for c in colunas]
        opcoes["keep"] = " ".join(validadas)

    if onde.strip():
        opcoes["where"] = onde

    if limite is not None:
        opcoes["obs"] = int(limite)

    return sas.sasdata2dataframe(table=mem, libref=lib, dsopts=opcoes)
