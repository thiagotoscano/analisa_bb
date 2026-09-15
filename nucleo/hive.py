"""
Catalogo e consulta do Hive, por pass-through.

POR QUE NAO PELA LIBNAME

O LIBNAME do Hadoop fixa um schema: `schema=hive_m4e`. Isso funciona para
um banco com meia duzia de schemas - e o Hive deste ambiente tem
CENTENAS. `show databases` devolve aseg_teste1, big_inventario, dados, e
dezenas de db2*, que parecem os schemas do DB2 replicados.

Uma libref por schema seria uma lista impraticavel na tela e uma sessao
cheia de conexoes. E o schema que o LIBNAME aponta hoje, hive_m4e, esta
vazio: o SAS conecta, le a versao do Hive, e nao encontra membro nenhum.

Entao aqui se faz como no Oracle: uma conexao so, e as perguntas vao para
o proprio Hive. SHOW DATABASES, SHOW TABLES IN, DESCRIBE. O catalogo do
SAS nao participa.

O QUE E DIFERENTE DO ORACLE

Hive nao tem ROWNUM: o limite e LIMIT, no fim da consulta. Nao tem
ALL_TAB_COLUMNS: a estrutura vem de DESCRIBE, que devolve uma tabela de
tres colunas onde as linhas apos uma linha em branco sao metadado de
particao, e nao colunas.
"""

from __future__ import annotations

import re

import pandas as pd

from nucleo import cache


# Identificador do Hive: letra ou sublinhado, depois letra, digito ou
# sublinhado. Vai para dentro de um comando enviado ao banco, entao e
# conferido aqui - a mesma regra do resto da plataforma, recusar em vez
# de escapar.
NOME_HIVE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")

LIMITE_PADRAO = 100

# DESCRIBE devolve, depois das colunas, um bloco de metadado de particao
# que comeca com uma linha em branco e um cabecalho. Sao linhas da mesma
# tabela, e passariam por colunas se ninguem olhasse.
FIM_DAS_COLUNAS = re.compile(r"(?i)^\s*(#|$)")


class ConsultaHiveInvalida(ValueError):
    """Identificador ou pedido que nao da para mandar ao Hive."""


def validar(nome: str, papel: str = "nome") -> str:
    """
    Identificador do Hive, em minuscula.

    O Hive nao distingue caixa, mas grava e devolve tudo em minuscula -
    normalizar aqui faz o SQL gerado parecer com o que o proprio banco
    escreveria, e faz duas chaves de cache diferirem so quando o objeto
    e outro.
    """
    limpo = (nome or "").strip()

    if not NOME_HIVE.match(limpo):
        raise ConsultaHiveInvalida(f"{papel} invalido para o Hive: {nome!r}")

    return limpo.lower()


def validar_libref(nome: str) -> str:
    """
    Libref do SAS, em maiuscula.

    Separado de validar() porque sao dois mundos: HIVEM4E e um nome do
    SAS, e db2acc e um nome do Hive. Rebaixar o libref junto deixaria o
    SQL gerado com "connect using hivem4e", que funciona e confunde quem
    le - o libref aparece em maiuscula em todo o resto da plataforma.
    """
    limpo = (nome or "").strip()

    if not NOME_HIVE.match(limpo):
        raise ConsultaHiveInvalida(f"libref invalido: {nome!r}")

    return limpo.upper()


def _passagem(libref: str, consulta: str, destino: str) -> str:
    """Envolve um comando do Hive no pass-through do SAS."""
    lib = validar_libref(libref)
    alvo = validar(destino, "destino")

    return f"""
proc sql;
    connect using {lib};

    create table work.{alvo} as
    select * from connection to {lib} (
        {consulta}
    );

    disconnect from {lib};
quit;
"""


# ============================================================
# SQL
# ============================================================

def sql_databases(libref: str) -> str:
    return _passagem(libref, "show databases", "analisa_hive_db")


def sql_tabelas(libref: str, database: str) -> str:
    return _passagem(
        libref, f"show tables in {validar(database, 'database')}", "analisa_hive_tab"
    )


def sql_colunas(libref: str, database: str, tabela: str) -> str:
    """
    DESCRIBE em vez de um catalogo consultavel.

    O Hive nao tem ALL_TAB_COLUMNS; DESCRIBE e o caminho, e devolve uma
    tabela de tres colunas - nome, tipo e comentario.
    """
    alvo = f"{validar(database, 'database')}.{validar(tabela, 'tabela')}"

    return _passagem(libref, f"describe {alvo}", "analisa_hive_col")


def sql_consulta(
    libref: str,
    database: str,
    tabela: str,
    colunas: list[str] | None = None,
    condicoes: list[str] | None = None,
    limite: int | None = LIMITE_PADRAO,
    destino: str = "resultado_hive",
) -> str:
    """
    A consulta em si.

    LIMIT, e nao ROWNUM nem outobs: e o Hive que precisa parar de
    produzir. Um LIMIT no fim faz o motor distribuido encerrar cedo; o
    outobs do SAS so pararia de gravar depois de tudo ter atravessado.
    """
    alvo = f"{validar(database, 'database')}.{validar(tabela, 'tabela')}"
    escolhidas = [validar(c, "coluna") for c in (colunas or [])]
    selecao = ", ".join(escolhidas) if escolhidas else "*"

    partes = [f"select {selecao}", f"  from {alvo}"]

    if condicoes:
        partes.append("  where " + " and ".join(condicoes))

    if limite is not None:
        partes.append(f"  limit {int(limite)}")

    return _passagem(libref, "\n        ".join(partes), destino)


# ============================================================
# LEITURA
# ============================================================

def _submeter(sas, codigo: str) -> None:
    log = sas.submit(codigo, results="TEXT").get("LOG", "")

    if "ERROR:" in log.upper():
        primeira = next(
            (l.strip() for l in log.splitlines() if l.strip().upper().startswith("ERROR")),
            "erro sem linha ERROR identificavel",
        )
        raise ConsultaHiveInvalida(primeira[:300])


def _uma_coluna(dados: pd.DataFrame) -> list[str]:
    """Os valores da primeira coluna, que e como SHOW devolve as listas."""
    if dados.empty or not len(dados.columns):
        return []

    return [str(v).strip() for v in dados[dados.columns[0]] if str(v).strip()]


def listar_databases(sas, libref: str, servidor: str = "", forcar: bool = False) -> list[str]:
    """Os schemas que o usuario enxerga. Sao centenas; por isso a busca."""
    chave = f"{validar_libref(libref)}_databases"

    if servidor and not forcar:
        guardado = cache.ler(servidor, "hive", chave)

        if guardado is not None:
            return _uma_coluna(guardado.dados)

    _submeter(sas, sql_databases(libref))
    dados = sas.sasdata2dataframe(table="analisa_hive_db", libref="WORK")

    if servidor:
        cache.gravar(servidor, "hive", chave, dados)

    return _uma_coluna(dados)


def listar_tabelas(
    sas, libref: str, database: str, servidor: str = "", forcar: bool = False
) -> list[str]:
    chave = f"{validar_libref(libref)}_{validar(database, 'database')}"

    if servidor and not forcar:
        guardado = cache.ler(servidor, "hive", chave)

        if guardado is not None:
            return _uma_coluna(guardado.dados)

    _submeter(sas, sql_tabelas(libref, database))
    dados = sas.sasdata2dataframe(table="analisa_hive_tab", libref="WORK")

    if servidor:
        cache.gravar(servidor, "hive", chave, dados)

    return _uma_coluna(dados)


def separar_colunas(bruto: pd.DataFrame) -> pd.DataFrame:
    """
    Do resultado de DESCRIBE, so as colunas de verdade.

    Depois das colunas, o Hive continua a mesma tabela com o metadado de
    particao: uma linha em branco, um cabecalho iniciado por # e as
    colunas de particao repetidas. Quem nao parar na linha em branco leva
    "# Partition Information" para a lista como se fosse coluna.
    """
    if bruto.empty or not len(bruto.columns):
        return pd.DataFrame(columns=["name", "tipo", "comentario"])

    nomes = bruto.columns

    linhas = []

    for _, linha in bruto.iterrows():
        nome = str(linha[nomes[0]]).strip()

        if FIM_DAS_COLUNAS.match(nome):
            break

        linhas.append(
            {
                "name": nome,
                "tipo": str(linha[nomes[1]]).strip() if len(nomes) > 1 else "",
                "comentario": str(linha[nomes[2]]).strip() if len(nomes) > 2 else "",
            }
        )

    return pd.DataFrame(linhas, columns=["name", "tipo", "comentario"])


def listar_colunas(
    sas, libref: str, database: str, tabela: str, servidor: str = "", forcar: bool = False
) -> pd.DataFrame:
    chave = f"{validar_libref(libref)}_{validar(database, 'database')}_{validar(tabela, 'tabela')}"[:64]

    if servidor and not forcar:
        guardado = cache.ler(servidor, "hive", chave)

        if guardado is not None:
            return guardado.dados

    _submeter(sas, sql_colunas(libref, database, tabela))
    bruto = sas.sasdata2dataframe(table="analisa_hive_col", libref="WORK")
    dados = separar_colunas(bruto)

    if servidor:
        cache.gravar(servidor, "hive", chave, dados)

    return dados


def consultar(
    sas,
    libref: str,
    database: str,
    tabela: str,
    colunas: list[str] | None = None,
    condicoes: list[str] | None = None,
    limite: int | None = LIMITE_PADRAO,
):
    """Roda a consulta e devolve (dados, sql)."""
    sql = sql_consulta(libref, database, tabela, colunas, condicoes, limite)

    _submeter(sas, sql)

    return sas.sasdata2dataframe(table="resultado_hive", libref="WORK"), sql


def procurar(databases: list[str], termo: str, limite: int = 200) -> list[str]:
    """
    Filtra a lista de schemas.

    Existe porque sao centenas: um selectbox com tudo e inutil, e rolar
    uma lista de trezentos nomes para achar db2anc nao e navegar.
    """
    procurado = (termo or "").strip().lower()

    if not procurado:
        return databases[:limite]

    return [d for d in databases if procurado in d.lower()][:limite]
