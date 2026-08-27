"""
Testes do construtor de filtros e da validacao de identificadores.

Estes testes existem por um motivo especifico: a clausula WHERE do SAS nao
tem parametro ligado, entao a seguranca depende inteiramente da conversao
de tipo feita aqui. Uma regressao neste modulo e uma injecao de codigo no
servidor SAS, nao um bug de formatacao.
"""

from __future__ import annotations

from datetime import date

import pytest

from nucleo.catalogo import NomeInvalido, validar_nome
from nucleo.consulta import Filtro, FiltroInvalido, montar_where, tipo_da_coluna


# ============================================================
# IDENTIFICADORES
# ============================================================

@pytest.mark.parametrize("nome", ["CD_MCI", "_temp", "DB2RTA", "a", "X" * 32])
def test_nome_valido_e_aceito(nome):
    assert validar_nome(nome) == nome.upper()


@pytest.mark.parametrize(
    "nome",
    [
        "a; drop table x",
        "tabela com espaco",
        "",
        "X" * 33,
        "1_comeca_com_digito",
        "aspa'simples",
        "ponto.no.meio",
    ],
)
def test_nome_invalido_e_recusado(nome):
    with pytest.raises(NomeInvalido):
        validar_nome(nome)


# ============================================================
# CONVERSAO POR TIPO
# ============================================================

def test_numero_valido_vira_literal():
    assert Filtro("X", "numero", "igual a", "3550308").para_sas() == "X = 3550308"


def test_numero_aceita_virgula_decimal():
    assert Filtro("X", "numero", "igual a", "1,5").para_sas() == "X = 1.5"


@pytest.mark.parametrize(
    "ataque",
    [
        "1; quit; %put GOTCHA;",
        "1 or 1=1",
        "'; drop table x; --",
        "&senha",
        "%let x=1;",
    ],
)
def test_campo_numerico_recusa_qualquer_texto(ataque):
    """A conversao para numero e a defesa: o que nao converte nao chega ao SAS."""
    with pytest.raises(FiltroInvalido):
        Filtro("X", "numero", "igual a", ataque).para_sas()


def test_texto_dobra_aspa_simples():
    assert Filtro("X", "texto", "igual a", "O'BRIEN").para_sas() == "X = 'O''BRIEN'"


def test_texto_com_injecao_permanece_dentro_do_literal():
    saida = Filtro("X", "texto", "igual a", "a'; quit; %put GOTCHA; '").para_sas()

    # toda aspa simples interna esta dobrada, entao o literal nunca fecha cedo
    corpo = saida[len("X = '"):-1]
    assert corpo.count("'") % 2 == 0
    assert "''" in corpo


def test_data_so_aceita_objeto_date():
    assert Filtro("X", "data", "igual a", date(2026, 1, 15)).para_sas() == "X = '15JAN2026'd"


@pytest.mark.parametrize("ataque", ["01/01/2026", "2026-01-01", "hoje", ""])
def test_data_recusa_texto(ataque):
    with pytest.raises(FiltroInvalido):
        Filtro("X", "data", "igual a", ataque).para_sas()


# ============================================================
# OPERADORES
# ============================================================

def test_lista_de_numeros():
    assert Filtro("X", "numero", "esta na lista", "1, 2, 5").para_sas() == "X in (1, 2, 5)"


def test_lista_aceita_quebra_de_linha():
    assert Filtro("X", "numero", "esta na lista", "1\n2\n3").para_sas() == "X in (1, 2, 3)"


def test_lista_vazia_e_recusada():
    """Evita gerar IN (), que o SAS rejeita."""
    with pytest.raises(FiltroInvalido):
        Filtro("X", "numero", "esta na lista", " , , ").para_sas()


def test_lista_grande_e_recusada_com_orientacao():
    grande = ",".join(str(i) for i in range(600))

    with pytest.raises(FiltroInvalido, match="dataset de parametro"):
        Filtro("X", "numero", "esta na lista", grande).para_sas()


def test_entre_com_datas():
    filtro = Filtro("X", "data", "entre", date(2026, 1, 1), date(2026, 6, 30))
    assert filtro.para_sas() == "X between '01JAN2026'd and '30JUN2026'd"


def test_nulo_dispensa_valor():
    assert Filtro("X", "texto", "esta vazio").para_sas() == "X is null"


def test_operador_invalido_para_o_tipo():
    """'contem' nao existe para numero."""
    with pytest.raises(FiltroInvalido):
        Filtro("X", "numero", "contem", "1").para_sas()


# ============================================================
# MONTAGEM DO WHERE
# ============================================================

def test_filtros_em_branco_sao_omitidos():
    onde = montar_where([
        Filtro("A", "numero", "igual a", "1"),
        Filtro("B", "texto", "igual a", ""),
        Filtro("C", "texto", "igual a", None),
        Filtro("D", "texto", "igual a", "N"),
    ])

    assert onde == "A = 1 and D = 'N'"


def test_where_vazio_quando_nada_preenchido():
    assert montar_where([Filtro("A", "texto", "igual a", "")]) == ""


def test_nulo_nao_e_omitido_mesmo_sem_valor():
    assert montar_where([Filtro("A", "texto", "esta vazio")]) == "A is null"


# ============================================================
# TIPO A PARTIR DO DICIONARIO DO SAS
# ============================================================

@pytest.mark.parametrize(
    "tipo_sas, formato, esperado",
    [
        ("num", "DATE9.", "data"),
        ("num", "DDMMYY10.", "data"),
        ("num", "YYMMDDN8.", "data"),
        ("num", "BEST12.", "numero"),
        ("num", "", "numero"),
        ("char", "$20.", "texto"),
        ("char", "", "texto"),
    ],
)
def test_tipo_da_coluna(tipo_sas, formato, esperado):
    """No SAS data e numero; o que distingue e o formato aplicado."""
    assert tipo_da_coluna(tipo_sas, formato) == esperado
