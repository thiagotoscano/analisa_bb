"""
Testes do catalogo e da consulta do Hive.

O que se descobriu no servidor, e que este modulo existe para resolver:
o LIBNAME do Hadoop fixa um schema, `show databases` devolve centenas, e
o schema fixado - hive_m4e - esta vazio. O SAS conecta, le a versao do
Hive e nao acha membro nenhum.
"""

from __future__ import annotations

import pandas as pd
import pytest

from nucleo import cache
from nucleo import hive


SERVIDOR = "TESTE_HIVE"


class _SasFalso:
    def __init__(self, dados=None, log="NOTE: ok"):
        self.dados = dados if dados is not None else pd.DataFrame()
        self.log = log
        self.submetido = []

    def submit(self, codigo, results="TEXT"):
        self.submetido.append(codigo)
        return {"LOG": self.log}

    def sasdata2dataframe(self, table, libref):
        return self.dados.copy()


@pytest.fixture
def cache_limpo():
    cache.esquecer(SERVIDOR)
    yield
    cache.esquecer(SERVIDOR)


# Recorte do que o servidor devolveu de verdade.
DATABASES = pd.DataFrame(
    {"database_name": ["aseg_teste1", "big_inventario", "db2acc", "db2anc", "hive_m4e"]}
)

# DESCRIBE devolve as colunas e, depois, o metadado de particao na mesma
# tabela - separados por uma linha em branco.
DESCRIBE = pd.DataFrame(
    {
        "col_name": ["nr_utzo_ger", "nm_glba", "", "# Partition Information", "# col_name", "dt_ref"],
        "data_type": ["string", "string", "", "data_type", "data_type", "string"],
        "comment": ["", "nome da gleba", "", "comment", "comment", ""],
    }
)


# ============================================================
# DEFESA
# ============================================================

@pytest.mark.parametrize(
    "nome", ["db2acc; drop database x", "db2 acc", "", "1db", "a" * 130]
)
def test_identificador_invalido_e_recusado(nome):
    with pytest.raises(hive.ConsultaHiveInvalida):
        hive.sql_tabelas("HIVEM4E", nome)


def test_erro_no_log_vira_excecao(cache_limpo):
    sas = _SasFalso(log="ERROR: Table not found 'db2acc.inexistente'")

    with pytest.raises(hive.ConsultaHiveInvalida, match="Table not found"):
        hive.listar_tabelas(sas, "HIVEM4E", "db2acc")


# ============================================================
# SQL
# ============================================================

def test_usa_a_conexao_ja_atribuida():
    """A senha e o ticket vivem na LIBNAME; o SQL nao repete nada."""
    sql = hive.sql_databases("HIVEM4E")

    assert "connect using HIVEM4E" in sql
    assert "password" not in sql.lower()


def test_tabelas_perguntam_pelo_schema_pedido():
    """
    O schema vem do pedido, e nao do LIBNAME: e o ponto do modulo. O
    LIBNAME aponta para hive_m4e, que esta vazio, e as tabelas estao nos
    outros trezentos schemas.
    """
    assert "show tables in db2acc" in hive.sql_tabelas("HIVEM4E", "db2acc")


def test_colunas_usam_describe_qualificado():
    assert "describe db2acc.tcop142" in hive.sql_colunas("HIVEM4E", "db2acc", "TCOP142")


def test_consulta_limita_com_limit():
    """
    LIMIT, e nao ROWNUM nem outobs: e o Hive que precisa parar de
    produzir. outobs so pararia de gravar depois de tudo atravessar.
    """
    sql = hive.sql_consulta("HIVEM4E", "db2acc", "tcop142", limite=50)

    assert "limit 50" in sql
    assert "ROWNUM" not in sql


def test_sem_limite_nao_ha_limit():
    assert "limit" not in hive.sql_consulta("HIVEM4E", "db2acc", "t", limite=None)


def test_colunas_escolhidas_entram_no_select():
    sql = hive.sql_consulta("HIVEM4E", "db2acc", "t", colunas=["NR_UTZO_GER", "NM_GLBA"])

    assert "select nr_utzo_ger, nm_glba" in sql


def test_sem_colunas_traz_todas():
    assert "select *" in hive.sql_consulta("HIVEM4E", "db2acc", "t")


def test_coluna_invalida_na_consulta_e_recusada():
    with pytest.raises(hive.ConsultaHiveInvalida):
        hive.sql_consulta("HIVEM4E", "db2acc", "t", colunas=["x; drop"])


# ============================================================
# DESCRIBE
# ============================================================

def test_metadado_de_particao_nao_vira_coluna():
    """
    Depois das colunas, o Hive continua a mesma tabela com o metadado de
    particao. Quem nao parar na linha em branco leva "# Partition
    Information" para a lista como se fosse uma coluna.
    """
    colunas = hive.separar_colunas(DESCRIBE)

    assert list(colunas["name"]) == ["nr_utzo_ger", "nm_glba"]


def test_tipo_e_comentario_sobrevivem():
    colunas = hive.separar_colunas(DESCRIBE)

    assert colunas.iloc[1]["tipo"] == "string"
    assert colunas.iloc[1]["comentario"] == "nome da gleba"


def test_describe_vazio_nao_quebra():
    vazio = hive.separar_colunas(pd.DataFrame())

    assert vazio.empty
    assert list(vazio.columns) == ["name", "tipo", "comentario"]


# ============================================================
# LISTAS
# ============================================================

def test_databases_saem_da_primeira_coluna(cache_limpo):
    assert hive.listar_databases(_SasFalso(DATABASES), "HIVEM4E") == [
        "aseg_teste1", "big_inventario", "db2acc", "db2anc", "hive_m4e",
    ]


def test_segunda_leitura_vem_do_cache(cache_limpo):
    """Sao centenas de nomes; reler a cada interacao seria desperdicio."""
    hive.listar_databases(_SasFalso(DATABASES), "HIVEM4E", servidor=SERVIDOR)

    outro = _SasFalso(DATABASES)
    hive.listar_databases(outro, "HIVEM4E", servidor=SERVIDOR)

    assert outro.submetido == []


def test_procurar_filtra_a_lista():
    """Um selectbox com trezentos nomes nao e navegacao."""
    assert hive.procurar(list(DATABASES["database_name"]), "db2") == ["db2acc", "db2anc"]


def test_procurar_sem_termo_devolve_o_comeco():
    achados = hive.procurar(list(DATABASES["database_name"]), "", limite=2)

    assert achados == ["aseg_teste1", "big_inventario"]


def test_schema_vazio_devolve_lista_vazia(cache_limpo):
    """
    E o caso do hive_m4e no servidor: existe, responde, e nao tem tabela.
    Lista vazia nao e erro.
    """
    assert hive.listar_tabelas(_SasFalso(pd.DataFrame()), "HIVEM4E", "hive_m4e") == []
