"""
Testes dos formatos de download.

O que motivou: o app baixava tudo com virgula como separador e ponto
decimal. No Excel em portugues isso abre com todas as colunas espremidas
em uma so, e o numero vira texto.
"""

from __future__ import annotations

import pandas as pd
import pytest

from nucleo import exportacao as exp


@pytest.fixture
def dados() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "CD_CAR": ["AL-2702009"],
            "AREA": [1234.56],
            "NOM": ["Fazenda São João"],
        }
    )


def test_brasileiro_usa_ponto_e_virgula_e_virgula_decimal(dados):
    texto = exp.converter(dados, exp.BRASILEIRO).decode("utf-8-sig")

    assert "CD_CAR;AREA;NOM" in texto
    assert "1234,56" in texto


def test_internacional_mantem_o_padrao_de_ferramenta(dados):
    """pandas, R e a maioria das ferramentas esperam virgula e ponto."""
    texto = exp.converter(dados, exp.INTERNACIONAL).decode("utf-8-sig")

    assert "CD_CAR,AREA,NOM" in texto
    assert "1234.56" in texto


def test_os_dois_gravam_o_bom(dados):
    """
    Sem o BOM o Excel le UTF-8 como ANSI e todo acento vira caractere
    estranho - e a saida deste projeto e cheia de nome acentuado.
    """
    for formato in exp.FORMATOS:
        assert exp.converter(dados, formato).startswith(b"\xef\xbb\xbf")


def test_acento_sobrevive_a_ida_e_volta(dados):
    for formato in exp.FORMATOS:
        texto = exp.converter(dados, formato).decode("utf-8-sig")

        assert "São João" in texto


def test_texto_com_o_separador_dentro_e_citado():
    """
    Ponto e virgula dentro do dado nao pode virar coluna nova. E comum:
    descricao de metadados usa ponto e virgula o tempo todo.
    """
    dados = pd.DataFrame({"TX": ["um; dois", "tres"]})
    texto = exp.converter(dados, exp.BRASILEIRO).decode("utf-8-sig")

    assert '"um; dois"' in texto


def test_indice_nao_vai_para_o_arquivo(dados):
    texto = exp.converter(dados, exp.BRASILEIRO).decode("utf-8-sig")

    assert not texto.startswith(";")


def test_o_padrao_e_o_brasileiro():
    """Quem usa o app abre no Excel em portugues."""
    assert exp.PADRAO is exp.BRASILEIRO


def test_por_id_desconhecido_cai_no_padrao():
    assert exp.por_id("inexistente") is exp.PADRAO


@pytest.mark.parametrize(
    "base,esperado",
    [
        ("DB2COP_TCOP142", "DB2COP_TCOP142.csv"),
        ("CAR org/exno", "CAR_org_exno.csv"),
        ("", "dados.csv"),
    ],
)
def test_nome_de_arquivo_e_limpo(base, esperado):
    assert exp.nome_arquivo(base, exp.BRASILEIRO) == esperado
