"""
Testes da extracao da aba Consultar dados.

O SAS falso imita o real no ponto que causou o erro: na leitura, o keep
vem antes do where. Coluna usada so no filtro, fora do keep, faz a leitura
falhar, e o saspy devolve None com a causa no log.
"""

from __future__ import annotations

import re

import pandas as pd
import pytest

from nucleo import catalogo

TABELA = pd.DataFrame(
    {
        "NR_PRPT": [200920360, 111],
        "DT_DSCL_OPR": ["2026-05-26", "2026-01-01"],
        "CD_MTV": [999, 1],
    }
)


class _Sas:
    def __init__(self, log_extra: str = ""):
        self.log, self.log_extra, self.opcoes = "", log_extra, None

    def lastlog(self):
        return self.log

    def sasdata2dataframe(self, table, libref, dsopts=None):
        self.opcoes = dsopts or {}
        dados = TABELA.copy()

        if "keep" in self.opcoes:
            dados = dados[self.opcoes["keep"].split()]

        if "where" in self.opcoes:
            coluna, valor = re.fullmatch(r"(\w+) = (\d+)", self.opcoes["where"]).groups()
            if coluna not in dados.columns:
                self.log = f"NOTE: x\nERROR: Variable {coluna} is not on file {libref}.{table}.\n"
                return None
            dados = dados[dados[coluna] == int(valor)]

        return dados


def test_coluna_so_do_filtro_e_lida_e_sai_do_resultado():
    sas = _Sas()
    dados = catalogo.extrair(
        sas, "DB2COP", "DSCL_OPR", colunas=["DT_DSCL_OPR"],
        onde="NR_PRPT = 200920360", colunas_filtro=["NR_PRPT"],
    )

    assert sas.opcoes["keep"] == "DT_DSCL_OPR NR_PRPT"
    assert list(dados.columns) == ["DT_DSCL_OPR"]
    assert dados["DT_DSCL_OPR"].tolist() == ["2026-05-26"]


def test_coluna_do_filtro_ja_pedida_continua_no_resultado():
    sas = _Sas()
    dados = catalogo.extrair(
        sas, "DB2COP", "DSCL_OPR", colunas=["nr_prpt", "DT_DSCL_OPR"],
        onde="NR_PRPT = 111", colunas_filtro=["NR_PRPT"],
    )

    assert sas.opcoes["keep"] == "NR_PRPT DT_DSCL_OPR"
    assert list(dados.columns) == ["NR_PRPT", "DT_DSCL_OPR"]


def test_sem_colunas_escolhidas_nao_ha_keep():
    sas = _Sas()
    dados = catalogo.extrair(
        sas, "DB2COP", "DSCL_OPR", onde="NR_PRPT = 111", colunas_filtro=["NR_PRPT"],
    )

    assert "keep" not in sas.opcoes
    assert len(dados) == 1 and len(dados.columns) == 3


def test_leitura_que_falha_mostra_a_linha_do_sas():
    with pytest.raises(RuntimeError, match="NR_PRPT is not on file"):
        catalogo.extrair(
            _Sas(), "DB2COP", "DSCL_OPR", colunas=["DT_DSCL_OPR"], onde="NR_PRPT = 1",
        )


def test_leitura_que_falha_sem_log_ainda_explica():
    class _Mudo(_Sas):
        def lastlog(self):
            raise AttributeError("sem log")

    with pytest.raises(RuntimeError, match="DB2COP.DSCL_OPR"):
        catalogo.extrair(
            _Mudo(), "DB2COP", "DSCL_OPR", colunas=["DT_DSCL_OPR"], onde="NR_PRPT = 1",
        )


def test_coluna_do_filtro_e_validada():
    with pytest.raises(catalogo.NomeInvalido):
        catalogo.extrair(
            _Sas(), "DB2COP", "DSCL_OPR", colunas=["DT_DSCL_OPR"],
            onde="NR_PRPT = 1", colunas_filtro=["NR_PRPT; drop"],
        )


def test_sql_equivalente_aceita_o_mesmo_pedido():
    pedido = {
        "libref": "DB2COP", "tabela": "DSCL_OPR", "colunas": ["DT_DSCL_OPR"],
        "onde": "NR_PRPT = 1", "limite": None, "colunas_filtro": ["NR_PRPT"],
    }
    sql = catalogo.sql_equivalente(**pedido)

    assert "select DT_DSCL_OPR" in sql and "where NR_PRPT = 1" in sql
