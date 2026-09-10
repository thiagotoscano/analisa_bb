"""
Testes da montagem livre de consultas com varias tabelas.

O modo e livre - o usuario escolhe as chaves que quiser - mas tres travas
ficam. Cada teste aqui corresponde a um erro real ja observado no
projeto, e existe para que ele nao volte.
"""

from __future__ import annotations

import pandas as pd
import pytest

from nucleo import cache
from nucleo.consulta import Filtro
from nucleo.juncao import (
    Fonte,
    JuncaoInvalida,
    Ligacao,
    montar_sql,
    resumo,
    verificar_tipos,
)


SERVIDOR = "TESTE_JUNCAO"


@pytest.fixture
def fontes():
    return {
        "a": Fonte("RESULTS", "TCOP183_TXT", "a", ["NR_UNCO_OPR", "NRO_PROP"]),
        "b": Fonte("DB2COP", "TCOP142", "b", ["COD_BEM"]),
        "c": Fonte("DB2MCI", "IMOVEL_RURAL", "c", ["CD_REG_CAR"]),
    }


@pytest.fixture
def ligacoes():
    return [
        Ligacao("a", "b", [("NRO_PROP", "NRO_PROP")], "interna"),
        Ligacao("b", "c", [("COD_BEM", "F_BEM_COD")], "todas da esquerda"),
    ]


@pytest.fixture
def cache_limpo():
    cache.esquecer(SERVIDOR)
    yield
    cache.esquecer(SERVIDOR)


# ============================================================
# MONTAGEM
# ============================================================

def test_sql_encadeia_as_tabelas_na_ordem_das_ligacoes(fontes, ligacoes):
    sql = montar_sql(fontes, ligacoes)

    assert "from RESULTS.TCOP183_TXT A" in sql
    assert "inner join DB2COP.TCOP142 B" in sql
    assert "on A.NRO_PROP = B.NRO_PROP" in sql
    assert "left join DB2MCI.IMOVEL_RURAL C" in sql
    assert "on B.COD_BEM = C.F_BEM_COD" in sql


def test_colunas_saem_qualificadas(fontes, ligacoes):
    sql = montar_sql(fontes, ligacoes)

    assert "A.NR_UNCO_OPR" in sql
    assert "C.CD_REG_CAR" in sql


def test_fonte_sem_colunas_escolhidas_traz_todas(ligacoes):
    fontes = {
        "a": Fonte("RESULTS", "TCOP183_TXT", "a", ["NRO_PROP"]),
        "b": Fonte("DB2COP", "TCOP142", "b"),
    }

    sql = montar_sql(fontes, [ligacoes[0]])

    assert "B.*" in sql


def test_filtro_qualificado_evita_ambiguidade(fontes, ligacoes):
    """
    Coluna que existe em duas tabelas do join precisa dizer de qual e,
    senao o SAS recusa por ambiguidade.
    """
    sql = montar_sql(
        fontes,
        ligacoes,
        [Filtro("NRO_PROP", "numero", "igual a", "10", alias="a")],
    )

    assert "where A.NRO_PROP = 10" in sql


def test_destino_invalido_e_recusado(fontes, ligacoes):
    with pytest.raises(ValueError):
        montar_sql(fontes, ligacoes, destino="resultado; drop table x")


# ============================================================
# TRAVA 1: PRODUTO CARTESIANO
# ============================================================

def test_tabela_solta_e_recusada(fontes, ligacoes):
    """
    O caso do projeto Enterprise Guide: uma tabela no FROM sem condicao de
    juncao. Com DISTINCT o efeito se anulava, ate a tabela ficar vazia -
    ai o resultado inteiro zerava sem erro no log.
    """
    fontes["d"] = Fonte("DB2ARG", "MUN", "d", ["NM_MUN"])

    with pytest.raises(JuncaoInvalida, match="sem ligacao com o resto"):
        montar_sql(fontes, ligacoes)


def test_ligacao_sem_colunas_e_recusada(fontes):
    ligacoes = [
        Ligacao("a", "b", [("NRO_PROP", "NRO_PROP")], "interna"),
        Ligacao("b", "c", [], "interna"),
    ]

    with pytest.raises(JuncaoInvalida, match="nenhuma coluna de ligacao"):
        montar_sql(fontes, ligacoes)


def test_cruzamento_total_explicito_e_permitido(fontes):
    """A trava obriga a dizer que quer, nao impede."""
    ligacoes = [
        Ligacao("a", "b", [("NRO_PROP", "NRO_PROP")], "interna"),
        Ligacao("b", "c", [], cruzamento_total=True),
    ]

    assert "cross join DB2MCI.IMOVEL_RURAL C" in montar_sql(fontes, ligacoes)


def test_consulta_sem_tabela_e_recusada():
    with pytest.raises(JuncaoInvalida, match="nenhuma tabela"):
        montar_sql({}, [])


# ============================================================
# TRAVA 2: TIPOS
# ============================================================

def _guardar(chave: str, nomes, tipos, tamanhos):
    cache.gravar(
        SERVIDOR,
        "colunas",
        chave,
        pd.DataFrame({"name": nomes, "type": tipos, "length": tamanhos}),
    )


def test_tipo_incompativel_e_apontado(fontes, cache_limpo):
    """
    A falha da etapa 2 do modelo Audit: char(17) contra numerico. O SAS
    dizia so "components that are of different data types", sem nomear a
    coluna.
    """
    _guardar("RESULTS.TCOP183_TXT", ["NR_UNCO_OPR"], ["char"], [17])
    _guardar("DB2COP.TCOP142", ["NR_UNCO_OPR"], ["num"], [8])

    ligacoes = [Ligacao("a", "b", [("NR_UNCO_OPR", "NR_UNCO_OPR")], "interna")]
    problemas = verificar_tipos(SERVIDOR, fontes, ligacoes)

    assert len(problemas) == 1
    assert "char(17)" in problemas[0]
    assert "num(8)" in problemas[0]


def test_tipos_iguais_nao_geram_ruido(fontes, cache_limpo):
    _guardar("RESULTS.TCOP183_TXT", ["NRO_PROP"], ["num"], [8])
    _guardar("DB2COP.TCOP142", ["NRO_PROP"], ["num"], [8])

    ligacoes = [Ligacao("a", "b", [("NRO_PROP", "NRO_PROP")], "interna")]

    assert verificar_tipos(SERVIDOR, fontes, ligacoes) == []


def test_tamanho_diferente_em_char_e_so_aviso(fontes, cache_limpo):
    _guardar("RESULTS.TCOP183_TXT", ["CHAVE"], ["char"], [17])
    _guardar("DB2COP.TCOP142", ["CHAVE"], ["char"], [20])

    problemas = verificar_tipos(
        SERVIDOR, fontes, [Ligacao("a", "b", [("CHAVE", "CHAVE")], "interna")]
    )

    assert len(problemas) == 1
    assert "costuma funcionar" in problemas[0]


def test_tabela_nao_lida_nao_gera_falso_ok(fontes, cache_limpo):
    """
    Sem metadata em cache a verificacao fica silenciosa. Silencio aqui
    significa "nao sei", e a tela precisa dizer isso - nao "esta tudo bem".
    """
    ligacoes = [Ligacao("a", "b", [("NRO_PROP", "NRO_PROP")], "interna")]

    assert verificar_tipos(SERVIDOR, fontes, ligacoes) == []


def test_cruzamento_total_nao_verifica_tipo(fontes, cache_limpo):
    _guardar("RESULTS.TCOP183_TXT", ["X"], ["char"], [10])
    _guardar("DB2COP.TCOP142", ["X"], ["num"], [8])

    ligacoes = [Ligacao("a", "b", [], cruzamento_total=True)]

    assert verificar_tipos(SERVIDOR, fontes, ligacoes) == []


# ============================================================
# RESUMO
# ============================================================

def test_resumo_descreve_cada_ligacao(fontes, ligacoes):
    tabela = resumo(fontes, ligacoes)

    assert len(tabela) == 2
    assert tabela.iloc[0]["de"] == "RESULTS.TCOP183_TXT"
    assert tabela.iloc[0]["por"] == "NRO_PROP = NRO_PROP"
    assert tabela.iloc[1]["tipo"] == "todas da esquerda"


def test_ligacao_pode_apontar_para_tabela_que_entra_depois(fontes):
    """
    A tela deixa escolher com qual tabela cada uma se liga, sem obrigar a
    ordem em que foram acrescentadas. Entao a ligacao de c pode citar b,
    que so entra no FROM depois de c.

    O ON tem de sair com a ligacao que ja da para resolver - a de c com a -
    e nao com a primeira que casa por nome. Citar um alias que o SAS ainda
    nao viu produz "variable not found" apontando o alias, e nao a ligacao
    que causou o problema.
    """
    ligacoes = [
        Ligacao("c", "b", [("CD_REG_CAR", "COD_BEM")], "interna"),
        Ligacao("a", "c", [("NRO_PROP", "CD_REG_CAR")], "interna"),
    ]

    sql = montar_sql(fontes, ligacoes)

    # c entra antes de b, porque so c consegue se ligar a base
    assert sql.index("IMOVEL_RURAL C") < sql.index("TCOP142 B")

    # e cada ON so cita alias que ja apareceu acima dele
    assert "on A.NRO_PROP = C.CD_REG_CAR" in sql
    assert "on C.CD_REG_CAR = B.COD_BEM" in sql


def test_amostra_limita_no_sas_e_nao_no_python(fontes, ligacoes):
    """
    outobs faz o SAS parar de gravar na linha N. Trazer tudo e cortar no
    Python custaria a consulta inteira - que e justamente o que uma
    amostra existe para evitar.
    """
    sql = montar_sql(fontes, ligacoes, limite=100)

    assert sql.startswith("proc sql outobs=100 nowarn;")


def test_sem_limite_nao_ha_outobs(fontes, ligacoes):
    """O modelo publicado roda inteiro; limite e so da amostra na tela."""
    assert montar_sql(fontes, ligacoes).startswith("proc sql;")
