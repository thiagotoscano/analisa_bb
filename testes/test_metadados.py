"""
Testes do dicionario de dados.

O acervo e alimentado a mao e e parcial de proposito, entao o que precisa
ser garantido nao e cobertura - e que a falta nunca vire erro, e que um
verbete incerto nunca seja apresentado como certo.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from nucleo import metadados as md


CSV = (
    "Modelo;Tabela;Entidade;Descrição;Tipo Visão;Propriedades Adicionais\n"
    '"COP";"TCOP142";"ENDERECO DO ITEM";"Endereco do item financiavel.";"Lógico e Físico";""\n'
    '"ANC";"BASE_CPF";"BASE DE CPF";"Espelho de DB2MCI.CPF_BASE.";"Somente Lógico";""\n'
    '"MCO";"TCOP142";"OUTRA COISA";"Homonimo em outro modelo.";"Lógico e Físico";""\n'
)


@pytest.fixture
def acervo(tmp_path: Path) -> pd.DataFrame:
    (tmp_path / "teste.csv").write_text(CSV, encoding="utf-8-sig")
    return md.carregar(tmp_path)


def test_pasta_ausente_nao_e_erro(tmp_path):
    """A plataforma funciona sem dicionario nenhum."""
    vazio = md.carregar(tmp_path / "nao_existe")

    assert vazio.empty
    assert list(vazio.columns) == md.COLUNAS


def test_arquivo_ilegivel_nao_derruba_os_outros(tmp_path):
    (tmp_path / "bom.csv").write_text(CSV, encoding="utf-8-sig")
    (tmp_path / "ruim.csv").write_bytes(b"\xff\xfe isto nao e um csv \x00\x01")

    assert len(md.carregar(tmp_path)) == 3


def test_modelo_db2_vira_libref(acervo):
    assert set(acervo["libref"]) == {"DB2COP", "DB2ANC", "DB2MCO"}


def test_modelo_oracle_usa_a_excecao_declarada():
    assert md._libref_do_modelo("SIG - Oracle") == "ORASIG"


def test_modelo_composto_fica_sem_libref():
    """Sem libref conhecido, o verbete continua pesquisavel - so nao casa."""
    assert md._libref_do_modelo("RTA - Oracle - BB Valor de Bens Rurais") == ""


def test_nome_fisico_e_extraido_da_descricao(acervo):
    linha = acervo[acervo["tabela"] == "BASE_CPF"].iloc[0]

    assert linha["fisica"] == "DB2MCI.CPF_BASE"


def test_tabela_sem_verbete_devolve_vazio(acervo):
    assert md.da_tabela(acervo, "DB2COP", "NAO_EXISTE").empty


def test_acerto_exato_vem_primeiro_e_marcado(acervo):
    achados = md.da_tabela(acervo, "DB2COP", "TCOP142")

    assert achados.iloc[0]["entidade"] == "ENDERECO DO ITEM"
    assert achados.iloc[0]["confianca"] == "exato"


def test_homonimo_de_outro_modelo_nao_se_passa_por_exato(acervo):
    """
    O caso que mais engana: o nome bate, o schema nao. Apresentar isso como
    descricao da tabela aberta seria pior do que nao mostrar nada, entao a
    origem tem de vir junto.
    """
    achados = md.da_tabela(acervo, "DB2COP", "TCOP142")
    outro = achados[achados["modelo"] == "MCO"].iloc[0]

    assert outro["confianca"] == "mesmo nome, outro modelo"


def test_nome_fisico_citado_encontra_a_tabela(acervo):
    """
    DB2MCI.CPF_BASE nao tem verbete proprio, mas o verbete BASE_CPF do ANC
    aponta para ela. Sem isso, uma tabela descrita ficaria sem descricao.
    """
    achados = md.da_tabela(acervo, "DB2MCI", "CPF_BASE")

    assert achados.iloc[0]["confianca"] == "citada na descricao"


def test_busca_alcanca_a_descricao(acervo):
    """Procurar por assunto e o ponto do dicionario."""
    assert len(md.buscar(acervo, "financiavel")) == 1


def test_busca_ignora_termo_curto_demais(acervo):
    """Uma letra casaria com quase tudo e nao ajudaria ninguem."""
    assert md.buscar(acervo, "a").empty


def test_busca_trata_termo_como_texto_e_nao_como_regex(acervo):
    """Um parentese digitado na busca nao pode virar erro de expressao."""
    assert md.buscar(acervo, "((").empty


def test_acervo_real_carrega_se_existir():
    """Nao afirma cobertura: o acervo cresce, e o teste nao pode envelhecer."""
    acervo = md.carregar()

    if acervo.empty:
        pytest.skip("METADADOS/ nao esta neste checkout")

    assert list(acervo.columns) == md.COLUNAS
    assert (acervo["tabela"] == acervo["tabela"].str.upper()).all()
