"""
Catalogo lido do proprio Oracle, por pass-through.

POR QUE ISSO EXISTE

O SAS nao mostra tudo que existe numa tabela Oracle. A coluna OG_CAR de
ORASIG.CAR_ORG_EXNO e do tipo MDSYS.SDO_GEOMETRY - um tipo de objeto,
definido pelo usuario, com atributos dentro dele (SDO_GTYPE, SDO_SRID,
SDO_POINT com X, Y e Z, SDO_ELEM_INFO, SDO_ORDINATES). O SAS/ACCESS nao
tem como representar isso numa coluna de dataset, entao ele simplesmente
OMITE a coluna. Sem erro, sem nota no log: a coluna nao aparece.

O efeito pratico e o que se ve comparando com o DBeaver: a tabela tem 14
colunas la e menos aqui. E quem olha so pelo SAS conclui que o dado nao
existe, quando ele existe e so nao atravessa.

O mesmo vale para a lista de tabelas quando o LIBNAME aponta para um
schema e o usuario tem acesso a outros.

COMO SE RESOLVE

Perguntando ao Oracle, nao ao SAS. ALL_TAB_COLUMNS e ALL_TABLES sao o
catalogo do proprio banco, e chegam ate aqui pelo mesmo pass-through que
o modelo consulta_car ja usa - CONNECT USING sobre a LIBNAME atribuida,
sem repetir credencial.

O QUE SE FAZ COM A COLUNA QUE NAO ATRAVESSA

Ela nao vira invisivel de novo: aparece marcada, com a expressao de
pass-through que a traz em formato que o SAS entende. Para geometria, e
a conversao para WKT - o mesmo caminho do modelo consulta_car.
"""

from __future__ import annotations

import re

import pandas as pd

from nucleo import cache


# Nome de objeto Oracle: letra, depois letra/digito/underscore/$/#. Vai
# para dentro de um literal SQL no pass-through, entao e conferido aqui,
# pela mesma regra de catalogo.validar_nome - recusar em vez de escapar.
NOME_ORACLE = re.compile(r"^[A-Za-z][A-Za-z0-9_$#]{0,127}$")

# Tipos embutidos que o SAS tambem nao traz, ou traz truncado. Tipo de
# objeto - SDO_GEOMETRY e companhia - nao entra nesta lista porque e
# reconhecido por outro caminho, mais confiavel: ter dono.
TIPOS_SEM_SAS = {"XMLTYPE", "BFILE", "LONG RAW", "ANYDATA", "ANYTYPE", "ROWID", "UROWID"}

# Conversoes que trazem, em texto, o que o tipo original nao deixa passar.
# Chave e o nome do tipo; valor e um molde com {coluna}.
PASSTHROUGH = {
    "SDO_GEOMETRY": (
        "DBMS_LOB.SUBSTR(SDO_UTIL.TO_WKTGEOMETRY({coluna}), 32767, 1) AS {coluna}_WKT"
    ),
    "XMLTYPE": "XMLSERIALIZE(CONTENT {coluna} AS CLOB) AS {coluna}_XML",
}


class ConsultaOracleInvalida(ValueError):
    """Identificador que nao da para mandar para o Oracle."""


def validar(nome: str, papel: str = "nome") -> str:
    limpo = (nome or "").strip()

    if not NOME_ORACLE.match(limpo):
        raise ConsultaOracleInvalida(f"{papel} invalido para o Oracle: {nome!r}")

    return limpo.upper()


# ============================================================
# SQL
# ============================================================

def sql_colunas(libref: str, tabela: str, schema: str = "") -> str:
    """
    Pass-through que le ALL_TAB_COLUMNS com os comentarios das colunas.

    O comentario vem de ALL_COL_COMMENTS por LEFT JOIN: tabela sem
    comentario e o caso comum, e nao pode deixar a consulta sem linhas.

    DATA_TYPE_OWNER e a coluna que decide se o SAS consegue trazer: ela so
    tem valor quando o tipo e definido pelo usuario, que e exatamente o
    caso que o SAS omite.
    """
    lib = validar(libref, "libref")
    mem = validar(tabela, "tabela")
    dono = validar(schema or libref, "schema")

    return f"""
proc sql;
    connect using {lib};

    create table work.analisa_ora_col as
    select * from connection to {lib} (
        select
            c.COLUMN_ID,
            c.COLUMN_NAME,
            c.DATA_TYPE,
            c.DATA_TYPE_OWNER,
            c.DATA_LENGTH,
            c.DATA_PRECISION,
            c.DATA_SCALE,
            c.NULLABLE,
            m.COMMENTS
        from ALL_TAB_COLUMNS c
        left join ALL_COL_COMMENTS m
          on  m.OWNER = c.OWNER
          and m.TABLE_NAME = c.TABLE_NAME
          and m.COLUMN_NAME = c.COLUMN_NAME
        where c.OWNER = '{dono}'
          and c.TABLE_NAME = '{mem}'
        order by c.COLUMN_ID
    );

    disconnect from {lib};
quit;
"""


def sql_tabelas(libref: str, schema: str = "") -> str:
    """
    Tabelas e views do schema, do catalogo do Oracle.

    ALL_TABLES e ALL_VIEWS mostram o que o usuario alcanca, e nao so o que
    o LIBNAME resolveu expor.
    """
    lib = validar(libref, "libref")
    dono = validar(schema or libref, "schema")

    return f"""
proc sql;
    connect using {lib};

    create table work.analisa_ora_tab as
    select * from connection to {lib} (
        select TABLE_NAME as NOME, 'TABELA' as TIPO from ALL_TABLES
         where OWNER = '{dono}'
        union all
        select VIEW_NAME as NOME, 'VISAO' as TIPO from ALL_VIEWS
         where OWNER = '{dono}'
        order by 1
    );

    disconnect from {lib};
quit;
"""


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
        raise ConsultaOracleInvalida(primeira[:300])


def _texto(valor) -> str:
    return "" if pd.isna(valor) else str(valor).strip()


# Valores que voltam do cache no lugar de True. O cache grava tudo como
# texto - cache.gravar faz astype(str) - entao um booleano volta como a
# palavra "False", que em Python e verdadeira. Sem esta normalizacao, uma
# coluna que o SAS nao traz passa a parecer que traz, e o aviso some.
VERDADEIROS = {"true", "1", "sim", "verdadeiro"}


def como_bool(serie: pd.Series) -> pd.Series:
    """Coluna booleana, venha ela do pandas ou de texto do cache."""
    if serie.dtype == bool:
        return serie

    return serie.astype(str).str.strip().str.lower().isin(VERDADEIROS)


def _restaurar(dados: pd.DataFrame) -> pd.DataFrame:
    """Devolve ao quadro os tipos que a ida ao cache achatou em texto."""
    if dados.empty:
        return dados

    recuperado = dados.copy()

    for coluna in ("no_sas", "nulo"):
        if coluna in recuperado.columns:
            recuperado[coluna] = como_bool(recuperado[coluna])

    if "ordem" in recuperado.columns:
        recuperado["ordem"] = pd.to_numeric(recuperado["ordem"], errors="coerce")

    return recuperado


def descrever_tipo(linha) -> str:
    """
    O tipo como o DBeaver mostra: NUMBER(18,0), VARCHAR2(60), DATE.

    Precisao e escala so aparecem quando existem - NUMBER sem precisao
    declarada e diferente de NUMBER(0,0), e escrever o segundo seria
    inventar uma restricao que a tabela nao tem.
    """
    tipo = _texto(linha.get("DATA_TYPE"))
    dono = _texto(linha.get("DATA_TYPE_OWNER"))
    completo = f"{dono}.{tipo}" if dono else tipo

    precisao = linha.get("DATA_PRECISION")
    escala = linha.get("DATA_SCALE")
    tamanho = linha.get("DATA_LENGTH")

    if tipo in ("NUMBER", "FLOAT") and not pd.isna(precisao):
        casas = 0 if pd.isna(escala) else int(escala)
        return f"{completo}({int(precisao)},{casas})"

    if tipo.startswith(("VARCHAR", "CHAR", "NVARCHAR", "RAW")) and not pd.isna(tamanho):
        return f"{completo}({int(tamanho)})"

    return completo


def alcanca_o_sas(linha) -> bool:
    """
    O SAS consegue trazer esta coluna pela LIBNAME?

    Tipo com dono e tipo de objeto, definido pelo usuario - SDO_GEOMETRY
    e o caso desta base - e o SAS/ACCESS nao tem como representa-lo. Ele
    omite a coluna sem dizer nada, que e o que torna esta verificacao
    necessaria: o sintoma e uma ausencia, nao um erro.
    """
    if _texto(linha.get("DATA_TYPE_OWNER")):
        return False

    return _texto(linha.get("DATA_TYPE")).upper() not in TIPOS_SEM_SAS


def conversao(linha) -> str:
    """A expressao de pass-through que traz a coluna, quando ha uma."""
    tipo = _texto(linha.get("DATA_TYPE")).upper()
    molde = PASSTHROUGH.get(tipo)

    return molde.format(coluna=_texto(linha.get("COLUMN_NAME"))) if molde else ""


def listar_colunas(
    sas,
    libref: str,
    tabela: str,
    schema: str = "",
    servidor: str = "",
    forcar: bool = False,
) -> pd.DataFrame:
    """
    Colunas como o Oracle as ve, com o que o SAS deixa de fora marcado.

    Guardadas no cache sob um tipo proprio - colunas_oracle - para conviver
    com as colunas lidas por PROC CONTENTS, em vez de disputar a mesma
    chave. As duas listas sao verdadeiras sobre coisas diferentes: uma diz
    o que existe na tabela, a outra o que chega ate o SAS.
    """
    chave = f"{validar(libref)}.{validar(tabela)}"

    if servidor and not forcar:
        guardado = cache.ler(servidor, "colunas_oracle", chave)

        if guardado is not None:
            return _restaurar(guardado.dados)

    _submeter(sas, sql_colunas(libref, tabela, schema))
    bruto = sas.sasdata2dataframe(table="analisa_ora_col", libref="WORK")
    bruto.columns = [str(c).upper() for c in bruto.columns]

    if bruto.empty:
        vazio = pd.DataFrame(
            columns=["ordem", "name", "tipo", "nulo", "no_sas", "conversao", "comentario"]
        )

        if servidor:
            cache.gravar(servidor, "colunas_oracle", chave, vazio)

        return vazio

    dados = pd.DataFrame(
        {
            "ordem": bruto["COLUMN_ID"].astype(int),
            "name": bruto["COLUMN_NAME"].astype(str),
            "tipo": [descrever_tipo(l) for _, l in bruto.iterrows()],
            "nulo": [_texto(v) == "Y" for v in bruto["NULLABLE"]],
            "no_sas": [alcanca_o_sas(l) for _, l in bruto.iterrows()],
            "conversao": [conversao(l) for _, l in bruto.iterrows()],
            "comentario": [_texto(v) for v in bruto.get("COMMENTS", "")],
        }
    ).sort_values("ordem").reset_index(drop=True)

    if servidor:
        cache.gravar(servidor, "colunas_oracle", chave, dados)

    return dados


def listar_tabelas(
    sas,
    libref: str,
    schema: str = "",
    servidor: str = "",
    forcar: bool = False,
) -> pd.DataFrame:
    """Tabelas e views do schema, do catalogo do Oracle."""
    lib = validar(libref)

    if servidor and not forcar:
        guardado = cache.ler(servidor, "tabelas_oracle", lib)

        if guardado is not None:
            return guardado.dados

    _submeter(sas, sql_tabelas(libref, schema))
    bruto = sas.sasdata2dataframe(table="analisa_ora_tab", libref="WORK")
    bruto.columns = [str(c).upper() for c in bruto.columns]

    dados = pd.DataFrame(
        {
            "tabela": bruto["NOME"].astype(str) if not bruto.empty else [],
            "tipo": bruto["TIPO"].astype(str) if not bruto.empty else [],
        }
    )

    if servidor:
        cache.gravar(servidor, "tabelas_oracle", lib, dados)

    return dados


# ============================================================
# CONSULTA POR PASS-THROUGH
# ============================================================

# Operadores oferecidos na tela, e o que cada um vira no SQL do Oracle.
# E um conjunto menor que o dos filtros do SAS de proposito: cada um aqui
# precisa de uma conversao de valor conferida, e operador sem uso nao
# paga o risco de existir.
OPERADORES = {
    "igual a": "=",
    "diferente de": "<>",
    "contem": "like",
    "comeca com": "like inicio",
    "esta na lista": "in",
    "maior ou igual a": ">=",
    "menor ou igual a": "<=",
    "esta vazio": "is null",
    "nao esta vazio": "is not null",
}

SEM_VALOR = {"is null", "is not null"}


def literal(valor, tipo: str) -> str:
    """
    Valor convertido para literal do Oracle.

    Mesma regra do resto da plataforma: converter pelo tipo declarado, e
    nunca concatenar texto cru. Aspa simples dentro de texto e dobrada,
    que e o escape do Oracle - e a unica forma de um apostrofo em nome
    proprio nao virar erro de sintaxe, ou coisa pior.
    """
    if tipo == "numero":
        try:
            return repr(float(str(valor).strip().replace(",", ".")))
        except (TypeError, ValueError) as erro:
            raise ConsultaOracleInvalida(f"{valor!r} nao e um numero") from erro

    if tipo == "data":
        texto = str(valor)[:10]

        if not re.match(r"^\d{4}-\d{2}-\d{2}$", texto):
            raise ConsultaOracleInvalida(f"data invalida: {valor!r}")

        return f"TO_DATE('{texto}', 'YYYY-MM-DD')"

    return "'" + str(valor).replace("'", "''") + "'"


def condicao(coluna: str, operador: str, valor, tipo: str = "texto") -> str:
    """Uma clausula WHERE do Oracle, com o valor ja convertido."""
    nome = validar(coluna, "coluna")
    bruto = OPERADORES.get(operador)

    if bruto is None:
        raise ConsultaOracleInvalida(f"operador desconhecido: {operador!r}")

    if bruto in SEM_VALOR:
        return f"{nome} {bruto}"

    if bruto == "in":
        itens = valor if isinstance(valor, (list, tuple, set)) else str(valor or "").replace("\n", ",").split(",")
        limpos = [i for i in (str(x).strip() for x in itens) if i]

        if not limpos:
            raise ConsultaOracleInvalida(f"lista vazia em {nome}")

        return f"{nome} in ({', '.join(literal(i, tipo) for i in limpos)})"

    if bruto == "like":
        return f"{nome} like {literal('%' + str(valor) + '%', 'texto')}"

    if bruto == "like inicio":
        return f"{nome} like {literal(str(valor) + '%', 'texto')}"

    return f"{nome} {bruto} {literal(valor, tipo)}"


def _selecionadas(colunas: pd.DataFrame, escolhidas: list[str]) -> list[str]:
    """
    A lista do SELECT, ja com as conversoes no lugar.

    Coluna que o SAS nao traz entra pela expressao de conversao - a
    geometria vira WKT aqui dentro do Oracle, antes de atravessar. Sem
    conversao conhecida, ela fica de fora: manda-la crua faria o SAS
    recusar o resultado inteiro, derrubando tambem as colunas que
    funcionariam.
    """
    partes: list[str] = []

    for nome in escolhidas:
        linha = colunas[colunas["name"].astype(str).str.upper() == nome.upper()]

        if linha.empty:
            partes.append(validar(nome, "coluna"))
            continue

        primeira = linha.iloc[0]

        if como_bool(linha["no_sas"]).iloc[0]:
            partes.append(validar(str(primeira["name"]), "coluna"))
        elif _texto(primeira["conversao"]):
            partes.append(_texto(primeira["conversao"]))

    return partes


def nome_final(expressao: str) -> str:
    """
    O nome com que a expressao chega ao SAS.

    "DBMS_LOB.SUBSTR(...) AS OG_CAR_WKT" chega como OG_CAR_WKT. E o nome
    que a consulta do segundo passo tem de usar - usar OG_CAR ali daria
    "variable not found" apontando uma coluna que o usuario ve na tela.
    """
    partes = re.split(r"(?i)\s+as\s+", expressao.strip())

    return partes[-1].strip().strip('"')


def selecao(colunas: pd.DataFrame, escolhidas: list[str]) -> tuple[list[str], list[str]]:
    """
    Devolve (expressoes do SELECT, nomes como chegam em WORK).

    As duas listas andam juntas e por isso saem juntas: separa-las em duas
    chamadas e como se perdem de vista.
    """
    expressoes = _selecionadas(colunas, escolhidas)

    return expressoes, [nome_final(e) for e in expressoes]


def montar_passagem(
    libref: str,
    tabela: str,
    expressoes: list[str],
    destino: str,
    schema: str = "",
    condicoes: list[str] | None = None,
    limite: int | None = None,
) -> str:
    """
    O pass-through que materializa a tabela em WORK, para a etapa seguinte.

    Diferente de montar_consulta so no proposito: aqui o destino e nomeado
    por quem chama, porque a consulta do segundo passo vai procurar a
    tabela por esse nome.
    """
    lib = validar(libref, "libref")
    mem = validar(tabela, "tabela")
    dono = validar(schema or libref, "schema")

    # validar confere e devolve em maiuscula; o nome sai em minuscula para
    # casar com o que Fonte.qualificada escreve na etapa seguinte. O SAS
    # nao distingue, mas quem le os dois arquivos lado a lado distingue.
    alvo = validar(destino, "destino").lower()

    if not expressoes:
        raise ConsultaOracleInvalida(f"{mem}: nenhuma coluna selecionada")

    filtros = list(condicoes or [])

    if limite is not None:
        filtros.append(f"ROWNUM <= {int(limite)}")

    onde = "\n         where " + "\n           and ".join(filtros) if filtros else ""

    return f"""proc sql;
    connect using {lib};

    create table work.{alvo} as
    select * from connection to {lib} (
        select
            {(',' + chr(10) + '            ').join(expressoes)}
          from {dono}.{mem}{onde}
    );

    disconnect from {lib};
quit;
"""


def montar_consulta(
    libref: str,
    tabela: str,
    colunas: pd.DataFrame,
    escolhidas: list[str],
    schema: str = "",
    condicoes: list[str] | None = None,
    limite: int | None = 100,
    destino: str = "resultado_oracle",
) -> str:
    """
    O pass-through que traz os dados, geometria inclusive.

    ROWNUM e o limite do lado do Oracle, e nao outobs do lado do SAS: o
    objetivo aqui e o banco parar de produzir, nao o SAS parar de gravar
    depois de ja ter recebido tudo.
    """
    lib = validar(libref, "libref")
    mem = validar(tabela, "tabela")
    dono = validar(schema or libref, "schema")
    alvo = validar(destino, "destino")

    partes = _selecionadas(colunas, escolhidas)

    if not partes:
        raise ConsultaOracleInvalida("nenhuma coluna selecionada")

    filtros = list(condicoes or [])

    if limite is not None:
        filtros.append(f"ROWNUM <= {int(limite)}")

    onde = "\n         where " + "\n           and ".join(filtros) if filtros else ""

    return f"""
proc sql;
    connect using {lib};

    create table work.{alvo} as
    select * from connection to {lib} (
        select
            {(',' + chr(10) + '            ').join(partes)}
          from {dono}.{mem}{onde}
    );

    disconnect from {lib};
quit;
"""


def consultar(
    sas,
    libref: str,
    tabela: str,
    colunas: pd.DataFrame,
    escolhidas: list[str],
    schema: str = "",
    condicoes: list[str] | None = None,
    limite: int | None = 100,
):
    """Roda o pass-through e devolve (dados, sql)."""
    sql = montar_consulta(
        libref, tabela, colunas, escolhidas, schema, condicoes, limite
    )

    _submeter(sas, sql)

    return sas.sasdata2dataframe(table="resultado_oracle", libref="WORK"), sql


def ocultas(colunas: pd.DataFrame) -> pd.DataFrame:
    """
    As colunas que o SAS nao traz pela LIBNAME.

    Normaliza antes de negar: o quadro pode ter vindo do cache, onde o
    booleano virou texto - e negar texto com ~ levanta TypeError, que foi
    o que aconteceu no primeiro uso real.
    """
    if colunas.empty or "no_sas" not in colunas.columns:
        return colunas

    return colunas[~como_bool(colunas["no_sas"])]
