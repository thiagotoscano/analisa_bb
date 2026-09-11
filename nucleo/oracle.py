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
from dataclasses import dataclass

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

# O SQL do Oracle nao devolve VARCHAR2 maior que 4.000 bytes. DBMS_LOB.SUBStr
# pedindo 32.767 de uma vez nao traz o WKT inteiro - falha, ou volta cortado,
# conforme a configuracao do banco.
#
# Por isso a geometria vem em FATIAS: oito pedacos de 4.000, que o SAS junta
# depois numa coluna $32767. E a tecnica do programa Baixar Glebas, que ja
# rodava em producao quando esta plataforma nasceu - e que corrigiu o que
# estava escrito aqui antes.
FATIA = 4000
FATIAS = 8

# Conversoes de uma expressao so, para tipos que cabem em 4.000.
PASSTHROUGH = {
    "XMLTYPE": "XMLSERIALIZE(CONTENT {coluna} AS CLOB) AS {coluna}_XML",
}

# Tipos que precisam do fatiamento e da juncao no SAS.
FATIADOS = {"SDO_GEOMETRY": "SDO_UTIL.TO_WKTGEOMETRY({coluna})"}


def sufixo_convertido(tipo: str) -> str:
    """O que se acrescenta ao nome da coluna convertida."""
    return "_WKT" if tipo.upper() == "SDO_GEOMETRY" else "_TXT"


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
    """
    A expressao que converte a coluna, com o nome que ela tera.

    E a conversao em si, nao o SQL de transporte: o fatiamento em
    pedacos de 4.000 e decidido na hora de montar a consulta, porque e
    detalhe de como o texto atravessa, e nao do que ele e.
    """
    tipo = _texto(linha.get("DATA_TYPE")).upper()
    coluna = _texto(linha.get("COLUMN_NAME"))

    if tipo in FATIADOS:
        return (
            FATIADOS[tipo].format(coluna=coluna)
            + f" AS {coluna}{sufixo_convertido(tipo)}"
        )

    molde = PASSTHROUGH.get(tipo)

    return molde.format(coluna=coluna) if molde else ""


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
    """As expressoes de conversao das colunas escolhidas, na ordem."""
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


def expressoes_de(colunas: pd.DataFrame, escolhidas: list[str]) -> list[str]:
    """
    As expressoes de conversao, como a fonte do rascunho as guarda.

    Guardar a conversao, e nao o SQL pronto, e o que permite mudar o
    transporte sem reescrever modelo publicado - foi assim que o
    fatiamento em 4.000 entrou sem tocar em nenhum modelo.
    """
    return _selecionadas(colunas, escolhidas)


def nome_final(expressao: str) -> str:
    """
    O nome com que a expressao chega ao SAS.

    "SDO_UTIL.TO_WKTGEOMETRY(OG_CAR) AS OG_CAR_WKT" chega como OG_CAR_WKT.
    E o nome que a consulta seguinte tem de usar - usar OG_CAR ali daria
    "variable not found" apontando uma coluna que o usuario ve na tela.
    """
    partes = re.split(r"(?i)\s+as\s+", expressao.strip())

    return partes[-1].strip().strip('"')


@dataclass(frozen=True)
class Selecao:
    """
    Como uma escolha de colunas vira SQL.

    Sao duas listas porque a consulta tem dois niveis. A conversao da
    geometria acontece na subconsulta, UMA VEZ por linha; o nivel de fora
    so fatia o resultado pronto. Calcular a conversao em cada fatia faria
    o Oracle refazer oito vezes a parte mais cara da consulta.
    """

    internas: list[str]
    externas: list[str]
    nomes: list[str]
    juntar: list[str]

    @property
    def fatiada(self) -> bool:
        return bool(self.juntar)


def selecao(colunas: pd.DataFrame, escolhidas: list[str]) -> Selecao:
    """
    Monta os dois niveis do SELECT e diz o que o SAS tera de juntar.

    O que decide o formato e o limite de 4.000 bytes do VARCHAR2 no SQL
    do Oracle: um WKT de gleba passa disso com folga, entao ele vem em
    oito fatias e e reunido no SAS, onde cabe $32767.
    """
    internas: list[str] = []
    externas: list[str] = []
    nomes: list[str] = []
    juntar: list[str] = []

    for expressao in _selecionadas(colunas, escolhidas):
        final = nome_final(expressao)

        if not _e_fatiada(expressao):
            internas.append(expressao)
            externas.append(validar(final, "coluna"))
            nomes.append(final)
            continue

        # a conversao fica na subconsulta, com o resultado nomeado
        internas.append(expressao + "_CLOB")
        externas += [
            f"DBMS_LOB.SUBSTR({final}_CLOB, {FATIA}, {1 + i * FATIA}) AS {final}_{i + 1}"
            for i in range(FATIAS)
        ]
        nomes.append(final)
        juntar.append(final)

    return Selecao(internas, externas, nomes, juntar)


def _e_fatiada(expressao: str) -> bool:
    """Se a expressao produz texto maior do que o SQL do Oracle devolve."""
    return any(
        molde.split("(")[0].upper() in expressao.upper() for molde in FATIADOS.values()
    )


def juntar_no_sas(dataset: str, colunas: list[str]) -> str:
    """
    O DATA step que remonta o texto fatiado.

    Sem ele, quem recebe a tabela ve OG_CAR_WKT_1 ate _8 e nao a coluna
    que pediu. cats junta sem inserir espaco, que e o que preserva o WKT.
    """
    if not colunas:
        return ""

    alvo = validar(dataset, "dataset").lower()
    linhas = [f"data work.{alvo};", ""]

    for coluna in colunas:
        linhas.append(f"    length {coluna} $32767;")

    linhas += ["", f"    set work.{alvo};", ""]

    for coluna in colunas:
        pedacos = ", ".join(f"{coluna}_{i + 1}" for i in range(FATIAS))
        linhas.append(f"    {coluna} = cats({pedacos});")

    linhas.append("")

    for coluna in colunas:
        pedacos = " ".join(f"{coluna}_{i + 1}" for i in range(FATIAS))
        linhas.append(f"    drop {pedacos};")

    linhas += ["", "run;"]

    return "\n".join(linhas)


def _corpo(
    libref: str,
    tabela: str,
    escolha: Selecao,
    schema: str,
    condicoes: list[str] | None,
    limite: int | None,
) -> str:
    """O SELECT de dois niveis, com filtros e limite na subconsulta."""
    validar(libref, "libref")  # confere, ainda que o nome nao entre aqui
    mem = validar(tabela, "tabela")
    dono = validar(schema or libref, "schema")

    if not escolha.externas:
        raise ConsultaOracleInvalida(f"{mem}: nenhuma coluna selecionada")

    filtros = list(condicoes or [])

    if limite is not None:
        filtros.append(f"ROWNUM <= {int(limite)}")

    onde = "\n                 where " + "\n                   and ".join(filtros) if filtros else ""

    # niveis diferentes, recuos diferentes: o SQL gerado e lido por gente
    de_fora = ",\n            ".join(escolha.externas)
    de_dentro = ",\n                ".join(escolha.internas)

    return f"""        select
            {de_fora}
          from (
            select
                {de_dentro}
              from {dono}.{mem}{onde}
        )"""


def montar_passagem(
    libref: str,
    tabela: str,
    expressoes: list[str],
    destino: str,
    schema: str = "",
    condicoes: list[str] | None = None,
    limite: int | None = None,
    colunas: pd.DataFrame | None = None,
) -> str:
    """
    O pass-through que materializa a tabela em WORK, para a etapa seguinte.

    Recebe as expressoes ja escolhidas - e o que a fonte do rascunho
    guarda - e cuida do fatiamento e da juncao por conta propria.
    """
    lib = validar(libref, "libref")
    alvo = validar(destino, "destino").lower()

    escolha = _da_expressoes(expressoes)
    corpo = _corpo(libref, tabela, escolha, schema, condicoes, limite)

    bloco = f"""proc sql;
    connect using {lib};

    create table work.{alvo} as
    select * from connection to {lib} (
{corpo}
    );

    disconnect from {lib};
quit;
"""

    juncao_sas = juntar_no_sas(alvo, escolha.juntar)

    return bloco + ("\n" + juncao_sas + "\n" if juncao_sas else "")


def _da_expressoes(expressoes: list[str]) -> Selecao:
    """
    Reconstroi a Selecao a partir das expressoes guardadas na fonte.

    O rascunho guarda a expressao de conversao, nao o SQL pronto - e o
    fatiamento e detalhe de transporte, decidido na hora de gerar.
    """
    internas: list[str] = []
    externas: list[str] = []
    nomes: list[str] = []
    juntar: list[str] = []

    for expressao in expressoes:
        final = nome_final(expressao)

        if not _e_fatiada(expressao):
            internas.append(expressao)
            externas.append(validar(final, "coluna"))
            nomes.append(final)
            continue

        internas.append(expressao + "_CLOB")
        externas += [
            f"DBMS_LOB.SUBSTR({final}_CLOB, {FATIA}, {1 + i * FATIA}) AS {final}_{i + 1}"
            for i in range(FATIAS)
        ]
        nomes.append(final)
        juntar.append(final)

    return Selecao(internas, externas, nomes, juntar)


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
    alvo = validar(destino, "destino").lower()

    escolha = selecao(colunas, escolhidas)
    corpo = _corpo(libref, tabela, escolha, schema, condicoes, limite)

    bloco = f"""proc sql;
    connect using {lib};

    create table work.{alvo} as
    select * from connection to {lib} (
{corpo}
    );

    disconnect from {lib};
quit;
"""

    juncao_sas = juntar_no_sas(alvo, escolha.juntar)

    return bloco + ("\n" + juncao_sas + "\n" if juncao_sas else "")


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
