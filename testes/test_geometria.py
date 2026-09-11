"""
Testes da conferencia de geometria.

O caso que importa e o truncamento: DBMS_LOB.SUBSTR corta o WKT em 32.767
caracteres, e o que sobra e texto plausivel que nenhuma ferramenta aceita
como geometria. Nao ha erro em lugar nenhum - so a feicao que nao carrega
no QGIS, dias depois.
"""

from __future__ import annotations

import pandas as pd
import pytest

from nucleo import geometria as geo


QUADRADO = "POLYGON ((-47.9 -15.8, -47.8 -15.8, -47.8 -15.9, -47.9 -15.9, -47.9 -15.8))"
PONTO = "POINT (-47.9 -15.8)"


# ============================================================
# TRUNCAMENTO
# ============================================================

def test_parenteses_desbalanceados_denunciam_truncamento():
    cortado = QUADRADO[:40]

    achado = geo.diagnosticar(cortado)

    assert not achado.ok
    assert "truncado" in achado.resumo


def test_tamanho_exato_do_corte_e_suspeito():
    """
    Um poligono terminar exatamente no caractere 32.767 e coincidencia
    remota. O texto pode ate estar balanceado por acaso - dai ser
    suspeita, e nao afirmacao.
    """
    enorme = "MULTIPOLYGON (((" + "-47.9 -15.8, " * 3000
    enorme = enorme[: geo.CORTE - 3] + ")))"

    achado = geo.diagnosticar(enorme)

    assert not achado.ok
    assert "truncamento" in achado.resumo


def test_geometria_inteira_passa():
    assert geo.diagnosticar(QUADRADO).ok


# ============================================================
# CONTEUDO
# ============================================================

def test_vazio_e_apontado():
    assert "vazio" in geo.diagnosticar("").resumo
    assert "vazio" in geo.diagnosticar(None).resumo


def test_texto_que_nao_e_wkt_e_apontado():
    achado = geo.diagnosticar("AL-2702009-0F595FBAA")

    assert "não parece WKT" in achado.resumo


def test_tipo_e_reconhecido():
    assert geo.diagnosticar(QUADRADO).tipo == "POLYGON"
    assert geo.diagnosticar(PONTO).tipo == "POINT"
    assert geo.tipo_de("MULTIPOLYGON (((0 0)))") == "MULTIPOLYGON"


def test_vertices_sao_contados():
    assert geo.diagnosticar(QUADRADO).vertices == 5


def test_anel_aberto_e_apontado():
    """
    O ultimo ponto tem de repetir o primeiro. Anel aberto e recusado por
    ferramenta de SIG, e o sintoma la e so "geometria invalida".
    """
    aberto = "POLYGON ((-47.9 -15.8, -47.8 -15.8, -47.8 -15.9, -47.9 -15.9))"

    assert "anel não fecha" in geo.diagnosticar(aberto).resumo


def test_multipoligono_com_um_anel_ruim_e_apontado():
    """O primeiro anel perfeito nao diz nada sobre o terceiro."""
    bom = "(-47.9 -15.8, -47.8 -15.8, -47.8 -15.9, -47.9 -15.8)"
    ruim = "(-47.9 -15.8, -47.8 -15.8, -47.8 -15.9, -47.7 -15.7)"
    multi = f"MULTIPOLYGON (({bom}), ({ruim}))"

    assert not geo.diagnosticar(multi).ok


# ============================================================
# COORDENADAS
# ============================================================

def test_eixo_trocado_e_apontado():
    """
    Latitude no lugar da longitude poe o poligono no oceano Indico. O
    numero e valido, o WKT e valido, e o mapa fica vazio.
    """
    trocado = "POLYGON ((-15.8 -47.9, -15.8 -47.8, -15.9 -47.8, -15.8 -47.9))"

    assert "fora do Brasil" in geo.diagnosticar(trocado).resumo


def test_coordenada_projetada_e_apontada():
    """UTM onde se esperava grau: numero na casa dos milhoes."""
    utm = "POINT (7395678.2 512345.8)"

    assert "fora do Brasil" in geo.diagnosticar(utm).resumo


def test_coordenada_no_brasil_passa():
    assert geo.diagnosticar(PONTO).ok


# ============================================================
# DETECCAO DA COLUNA
# ============================================================

def test_coluna_de_geometria_e_achada_pelo_conteudo():
    """
    Pelo conteudo, e nao pelo nome: a conversao gera _WKT por convencao,
    mas uma coluna renomeada a mao continua sendo geometria.
    """
    dados = pd.DataFrame({"CD_CAR": ["AL-27"], "forma": [QUADRADO]})

    assert geo.colunas_wkt(dados) == ["forma"]


def test_tabela_sem_geometria_nao_tem_falso_positivo():
    dados = pd.DataFrame({"CD_CAR": ["AL-27"], "AREA": [12.5]})

    assert geo.colunas_wkt(dados) == []


# ============================================================
# CONFERENCIA EM LOTE
# ============================================================

@pytest.fixture
def lote() -> pd.DataFrame:
    return pd.DataFrame(
        {"WKT": [QUADRADO, QUADRADO[:40], "", PONTO]}
    )


def test_conferencia_devolve_uma_linha_por_geometria(lote):
    assert len(geo.conferir(lote, "WKT")) == 4


def test_resumo_conta_o_que_a_tela_precisa_dizer(lote):
    contagens = geo.resumir(geo.conferir(lote, "WKT"))

    assert contagens["total"] == 4
    assert contagens["ok"] == 2
    assert contagens["problemas"] == 2
    assert contagens["truncadas"] == 1


def test_resumo_de_lote_vazio_nao_quebra():
    assert geo.resumir(pd.DataFrame())["total"] == 0
