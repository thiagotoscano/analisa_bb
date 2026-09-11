"""
Testes da leitura do catalogo do Oracle.

O caso concreto que motivou tudo: ORASIG.CAR_ORG_EXNO tem 14 colunas no
DBeaver, e menos no SAS. A que some e OG_CAR, do tipo MDSYS.SDO_GEOMETRY,
porque o SAS/ACCESS nao representa tipo de objeto e omite a coluna - sem
erro e sem nota no log.

O que os testes garantem e que essa ausencia deixa de ser silenciosa.
"""

from __future__ import annotations

import pandas as pd
import pytest

from nucleo import cache
from nucleo import oracle as ora


SERVIDOR = "TESTE_ORACLE"


# Recorte real de ALL_TAB_COLUMNS para CAR_ORG_EXNO, na ordem em que o
# DBeaver mostra. OG_CAR e a coluna que o SAS nao traz.
BRUTO = pd.DataFrame(
    {
        "COLUMN_ID": [1, 2, 3, 4, 5, 6],
        "COLUMN_NAME": [
            "CD_CJT_DADO_GER", "CD_IDFR_CAR", "CD_CAR",
            "TX_EST_CAR", "OG_CAR", "NR_TAM_AREA_CAR",
        ],
        "DATA_TYPE": [
            "NUMBER", "NUMBER", "VARCHAR2", "VARCHAR2", "SDO_GEOMETRY", "NUMBER",
        ],
        "DATA_TYPE_OWNER": [None, None, None, None, "MDSYS", None],
        "DATA_LENGTH": [22, 22, 60, 8, 1, 22],
        "DATA_PRECISION": [18, 11, None, None, None, 14],
        "DATA_SCALE": [0, 0, None, None, None, 4],
        "NULLABLE": ["N", "N", "N", "Y", "N", "Y"],
        "COMMENTS": [
            "Codigo que identifica", "Codigo Gerado pelo", "Codigo do CAR",
            "Estado (situacao)", "Geometria da area", None,
        ],
    }
)


class _SasFalso:
    def __init__(self, dados=BRUTO, log="NOTE: ok"):
        self.dados = dados
        self.log = log
        self.submetido = ""

    def submit(self, codigo, results="TEXT"):
        self.submetido = codigo
        return {"LOG": self.log}

    def sasdata2dataframe(self, table, libref):
        return self.dados.copy()


@pytest.fixture
def cache_limpo():
    cache.esquecer(SERVIDOR)
    yield
    cache.esquecer(SERVIDOR)


# ============================================================
# DEFESA
# ============================================================

@pytest.mark.parametrize(
    "nome",
    ["CAR'; drop table x --", "CAR ORG", "", "1TABELA", "a" * 129],
)
def test_nome_invalido_nao_chega_ao_banco(nome):
    """O nome vai para dentro de um literal SQL; recusar e a unica defesa."""
    with pytest.raises(ora.ConsultaOracleInvalida):
        ora.sql_colunas("ORASIG", nome)


def test_erro_no_log_vira_excecao(cache_limpo):
    sas = _SasFalso(log="ERROR: ORA-00942: table or view does not exist")

    with pytest.raises(ora.ConsultaOracleInvalida, match="ORA-00942"):
        ora.listar_colunas(sas, "ORASIG", "CAR_ORG_EXNO")


# ============================================================
# SQL
# ============================================================

def test_usa_connect_using_e_nao_repete_credencial():
    """A senha vive na LIBNAME, digitada na tela - nunca no SQL gerado."""
    sql = ora.sql_colunas("ORASIG", "CAR_ORG_EXNO")

    assert "connect using ORASIG" in sql
    assert "password" not in sql.lower()


def test_schema_assume_o_nome_do_libref_quando_nao_informado():
    assert "c.OWNER = 'ORASIG'" in ora.sql_colunas("ORASIG", "CAR_ORG_EXNO")


def test_schema_explicito_prevalece():
    sql = ora.sql_colunas("ORASIG", "CAR_ORG_EXNO", schema="OUTRO")

    assert "c.OWNER = 'OUTRO'" in sql


def test_comentario_entra_por_left_join():
    """Coluna sem comentario e o caso comum e nao pode sumir do resultado."""
    assert "left join ALL_COL_COMMENTS" in ora.sql_colunas("ORASIG", "T")


# ============================================================
# O QUE O SAS NAO TRAZ
# ============================================================

def test_coluna_de_tipo_de_objeto_e_marcada(cache_limpo):
    dados = ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO")
    og = dados[dados["name"] == "OG_CAR"].iloc[0]

    # bool do numpy nao e o bool do Python; o que importa e o valor
    assert not og["no_sas"]
    assert og["tipo"] == "MDSYS.SDO_GEOMETRY"


def test_colunas_comuns_nao_sao_marcadas(cache_limpo):
    dados = ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO")

    assert dados[dados["name"] != "OG_CAR"]["no_sas"].all()


def test_ocultas_isola_o_que_falta(cache_limpo):
    dados = ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO")

    assert list(ora.ocultas(dados)["name"]) == ["OG_CAR"]


def test_geometria_vem_com_a_conversao_pronta(cache_limpo):
    """
    Marcar sem oferecer saida seria so uma noticia ruim. A expressao e a
    mesma que o modelo consulta_car usa.
    """
    dados = ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO")
    og = dados[dados["name"] == "OG_CAR"].iloc[0]

    assert "SDO_UTIL.TO_WKTGEOMETRY(OG_CAR)" in og["conversao"]
    assert "AS OG_CAR_WKT" in og["conversao"]


def test_coluna_comum_nao_sugere_conversao(cache_limpo):
    dados = ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO")

    assert (dados[dados["name"] == "CD_CAR"]["conversao"] == "").all()


# ============================================================
# TIPO COMO O DBEAVER MOSTRA
# ============================================================

@pytest.mark.parametrize(
    "linha,esperado",
    [
        ({"DATA_TYPE": "NUMBER", "DATA_PRECISION": 18, "DATA_SCALE": 0}, "NUMBER(18,0)"),
        ({"DATA_TYPE": "NUMBER", "DATA_PRECISION": 14, "DATA_SCALE": 4}, "NUMBER(14,4)"),
        ({"DATA_TYPE": "VARCHAR2", "DATA_LENGTH": 60}, "VARCHAR2(60)"),
        ({"DATA_TYPE": "DATE"}, "DATE"),
        ({"DATA_TYPE": "SDO_GEOMETRY", "DATA_TYPE_OWNER": "MDSYS"}, "MDSYS.SDO_GEOMETRY"),
    ],
)
def test_tipo_e_descrito_como_no_banco(linha, esperado):
    completo = {
        "DATA_TYPE": "", "DATA_TYPE_OWNER": None, "DATA_LENGTH": None,
        "DATA_PRECISION": None, "DATA_SCALE": None,
    }
    completo.update(linha)

    assert ora.descrever_tipo(pd.Series(completo)) == esperado


def test_number_sem_precisao_nao_inventa_restricao():
    """NUMBER e NUMBER(0,0) sao coisas diferentes."""
    linha = pd.Series(
        {"DATA_TYPE": "NUMBER", "DATA_TYPE_OWNER": None, "DATA_LENGTH": 22,
         "DATA_PRECISION": None, "DATA_SCALE": None}
    )

    assert ora.descrever_tipo(linha) == "NUMBER"


# ============================================================
# CACHE
# ============================================================

def test_segunda_leitura_vem_do_cache(cache_limpo):
    sas = _SasFalso()
    ora.listar_colunas(sas, "ORASIG", "CAR_ORG_EXNO", servidor=SERVIDOR)

    outro = _SasFalso()
    ora.listar_colunas(outro, "ORASIG", "CAR_ORG_EXNO", servidor=SERVIDOR)

    assert outro.submetido == ""


def test_forcar_ignora_o_cache(cache_limpo):
    ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO", servidor=SERVIDOR)

    outro = _SasFalso()
    ora.listar_colunas(outro, "ORASIG", "CAR_ORG_EXNO", servidor=SERVIDOR, forcar=True)

    assert outro.submetido != ""


def test_catalogo_do_oracle_nao_disputa_chave_com_o_do_sas(cache_limpo):
    """
    As duas listas sao verdadeiras sobre coisas diferentes: uma diz o que
    existe na tabela, a outra o que chega ate o SAS. Guardar as duas na
    mesma chave faria uma apagar a outra.
    """
    cache.gravar(SERVIDOR, "colunas", "ORASIG.CAR_ORG_EXNO", pd.DataFrame({"name": ["X"]}))
    ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO", servidor=SERVIDOR)

    do_sas = cache.ler(SERVIDOR, "colunas", "ORASIG.CAR_ORG_EXNO")

    assert list(do_sas.dados["name"]) == ["X"]


# ============================================================
# A VOLTA PELO CACHE
# ============================================================

def test_marcacao_sobrevive_a_ida_e_volta_pelo_cache(cache_limpo):
    """
    O cache grava tudo como texto, e o booleano volta como a palavra
    "False" - que em Python e verdadeira. Sem normalizar na leitura, uma
    coluna que o SAS nao traz passaria a parecer que traz, e o aviso
    sumiria justamente na segunda visita a tabela.
    """
    ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO", servidor=SERVIDOR)
    doCache = ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO", servidor=SERVIDOR)

    assert doCache["no_sas"].dtype == bool
    assert list(ora.ocultas(doCache)["name"]) == ["OG_CAR"]


def test_ocultas_aceita_quadro_com_booleano_em_texto():
    """
    O erro do primeiro uso real: ~ sobre texto levanta TypeError e derruba
    a aba inteira, em vez de mostrar a tabela.
    """
    texto = pd.DataFrame(
        {"name": ["A", "OG_CAR"], "no_sas": ["True", "False"]}
    )

    assert list(ora.ocultas(texto)["name"]) == ["OG_CAR"]


def test_ocultas_nao_quebra_com_quadro_sem_a_coluna():
    """Cache de uma versao anterior nao pode derrubar a tela."""
    ora.ocultas(pd.DataFrame({"name": ["A"]}))


# ============================================================
# CONSULTA POR PASS-THROUGH
# ============================================================

@pytest.fixture
def catalogo(cache_limpo):
    return ora.listar_colunas(_SasFalso(), "ORASIG", "CAR_ORG_EXNO")


def test_geometria_sai_convertida_no_select(catalogo):
    """
    O ponto da funcionalidade: a geometria vira WKT dentro do Oracle,
    antes de atravessar. Pedir OG_CAR cru faria o SAS recusar o resultado
    inteiro - e derrubaria junto as colunas que funcionariam.
    """
    sql = ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, ["CD_CAR", "OG_CAR"])

    assert "SDO_UTIL.TO_WKTGEOMETRY(OG_CAR)" in sql
    assert "CD_CAR" in sql


def test_coluna_comum_vai_pelo_nome(catalogo):
    sql = ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, ["CD_CAR"])

    assert "TO_WKTGEOMETRY" not in sql


def test_sem_coluna_escolhida_e_recusado(catalogo):
    with pytest.raises(ora.ConsultaOracleInvalida, match="nenhuma coluna"):
        ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, [])


def test_limite_e_aplicado_no_oracle(catalogo):
    """
    ROWNUM faz o banco parar de produzir. outobs faria o SAS parar de
    gravar depois de ja ter recebido tudo - o custo estaria pago.
    """
    sql = ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, ["CD_CAR"], limite=50)

    assert "ROWNUM <= 50" in sql


def test_sem_limite_nao_ha_rownum(catalogo):
    sql = ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, ["CD_CAR"], limite=None)

    assert "ROWNUM" not in sql


def test_condicao_entra_no_where(catalogo):
    sql = ora.montar_consulta(
        "ORASIG", "CAR_ORG_EXNO", catalogo, ["CD_CAR"],
        condicoes=[ora.condicao("CD_CAR", "igual a", "AL-2702009")],
    )

    assert "where CD_CAR = 'AL-2702009'" in sql


# ---- conversao de valor ----

def test_aspa_no_valor_e_dobrada_e_nao_quebra_o_sql():
    """
    O escape do Oracle. Sem ele, um apostrofo em nome proprio viraria erro
    de sintaxe - ou coisa pior, porque o valor vem de formulario.
    """
    assert ora.literal("D'Angelo", "texto") == "'D''Angelo'"


def test_tentativa_de_injecao_vira_texto_literal():
    saida = ora.literal("x'; drop table y --", "texto")

    assert saida == "'x''; drop table y --'"


def test_numero_nao_vai_entre_aspas():
    assert ora.literal("1234,56", "numero") == "1234.56"


def test_numero_invalido_e_recusado():
    with pytest.raises(ora.ConsultaOracleInvalida):
        ora.literal("1; drop", "numero")


def test_data_vira_to_date():
    assert ora.literal("2026-01-31", "data") == "TO_DATE('2026-01-31', 'YYYY-MM-DD')"


def test_data_fora_do_formato_e_recusada():
    with pytest.raises(ora.ConsultaOracleInvalida):
        ora.literal("31/01/2026", "data")


def test_coluna_invalida_na_condicao_e_recusada():
    with pytest.raises(ora.ConsultaOracleInvalida):
        ora.condicao("CD_CAR; drop", "igual a", "x")


def test_lista_vira_in_com_cada_item_convertido():
    saida = ora.condicao("CD_CAR", "esta na lista", "A, B", tipo="texto")

    assert saida == "CD_CAR in ('A', 'B')"


def test_lista_vazia_e_recusada():
    with pytest.raises(ora.ConsultaOracleInvalida, match="lista vazia"):
        ora.condicao("CD_CAR", "esta na lista", "  ")


def test_contem_vira_like_com_percentuais():
    assert ora.condicao("CD_CAR", "contem", "270") == "CD_CAR like '%270%'"


def test_operador_sem_valor_nao_pede_valor():
    assert ora.condicao("CD_CAR", "esta vazio", None) == "CD_CAR is null"


# ============================================================
# FATIAMENTO: O LIMITE DE 4.000 DO VARCHAR2
# ============================================================

def test_geometria_vem_em_oito_fatias(catalogo):
    """
    O SQL do Oracle nao devolve VARCHAR2 maior que 4.000 bytes. Pedir
    32.767 de uma vez nao traz o WKT inteiro - falha, ou volta cortado.

    Foi o programa Baixar Glebas, que ja rodava em producao, que mostrou
    isso: ele fatia em oito pedacos de 4.000 e junta no SAS.
    """
    sql = ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, ["OG_CAR"])

    for i in range(1, 9):
        assert f"AS OG_CAR_WKT_{i}" in sql

    assert "32767" not in sql.split("data work.")[0]


def test_as_fatias_sao_contiguas(catalogo):
    """Comecos em 1, 4001, 8001... sem buraco e sem sobreposicao."""
    sql = ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, ["OG_CAR"])

    for i in range(ora.FATIAS):
        assert f"DBMS_LOB.SUBSTR(OG_CAR_WKT_CLOB, 4000, {1 + i * 4000})" in sql


def test_a_conversao_acontece_uma_vez_so(catalogo):
    """
    A conversao fica na subconsulta e as fatias leem o resultado pronto.
    Converter dentro de cada fatia faria o Oracle refazer oito vezes a
    parte mais cara da consulta.
    """
    sql = ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, ["OG_CAR"])

    assert sql.count("SDO_UTIL.TO_WKTGEOMETRY") == 1


def test_o_sas_junta_as_fatias(catalogo):
    """
    Sem o DATA step, quem recebe a tabela ve OG_CAR_WKT_1 ate _8 e nao a
    coluna que pediu.
    """
    sql = ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, ["OG_CAR"])

    assert "length OG_CAR_WKT $32767;" in sql
    assert "OG_CAR_WKT = cats(OG_CAR_WKT_1, OG_CAR_WKT_2" in sql
    assert "drop OG_CAR_WKT_1 OG_CAR_WKT_2" in sql


def test_consulta_sem_geometria_nao_ganha_data_step(catalogo):
    """Coluna comum nao paga o custo de um passo que nao precisa."""
    sql = ora.montar_consulta("ORASIG", "CAR_ORG_EXNO", catalogo, ["CD_CAR"])

    assert "cats(" not in sql
    assert "data work." not in sql


def test_o_nome_final_e_o_que_o_usuario_ve(catalogo):
    """As fatias sao transporte; o nome que interessa e OG_CAR_WKT."""
    escolha = ora.selecao(catalogo, ["CD_CAR", "OG_CAR"])

    assert escolha.nomes == ["CD_CAR", "OG_CAR_WKT"]
    assert escolha.juntar == ["OG_CAR_WKT"]


def test_filtro_fica_na_subconsulta(catalogo):
    """
    O filtro cita a coluna original, que so existe no nivel de dentro -
    no de fora ela ja virou fatia.
    """
    sql = ora.montar_consulta(
        "ORASIG", "CAR_ORG_EXNO", catalogo, ["OG_CAR"],
        condicoes=[ora.condicao("CD_CAR", "igual a", "AL-27")],
    )
    dentro = sql[sql.index("from ("):]

    assert "where CD_CAR = 'AL-27'" in dentro
