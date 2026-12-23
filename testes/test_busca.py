"""
1.8.9: a captura pela proposta ou pela operação, com o SAS falso da captura.
"""

from __future__ import annotations

import pandas as pd
import pytest

from portal import busca
from portal.servico import EntradaInvalida
from testes.test_captura import SasFalso, _capturas, servico  # noqa: F401 (fixture)
from testes.test_envio import OPERACAO, _quadros


def _tipos(coltype="DECIMAL"):
    linhas = [(t, c) for t, cs in busca.CHAVES.items() for c in cs]
    return pd.DataFrame({"TBNAME": [t for t, _ in linhas], "NAME": [c for _, c in linhas],
                         "COLTYPE": [coltype] * len(linhas)})


def _sas(coltype="DECIMAL", r183=None, r100=None, vrc=None):
    quadros = _quadros()
    quadros["busca_tipos"] = _tipos(coltype)
    quadros["busca_183"] = r183 if r183 is not None else pd.DataFrame(
        {"UNICO": [None], "NRO_PROP": [123456.0], "NRO_OPER": [200909257.0],
         "SISTEMA": ["COP"], "PRF_DEPE": [2009.0], "SITUACAO": [5.0]})
    quadros["busca_100"] = r100 if r100 is not None else pd.DataFrame(
        {"UNICO": ["0" + OPERACAO], "NRO_PROP": [123456.0], "NRO_OPER": [200909257.0],
         "SISTEMA": ["COP"], "PRF_DEPE": [2009.0]})
    if vrc is not None:
        quadros["busca_vrc"] = vrc
    return SasFalso(quadros)


def _sql(sas, tabela):
    return [c for c in sas.submetidos if f"create table work.{tabela} as" in c]


def test_pela_proposta_acha_o_unico_do_cop_e_abre_a_analise(servico):
    sas = _sas()
    cap = _capturas(servico, sas).iniciar("123.456", "c1234567", "senha", tipo="proposta")

    assert cap["situacao"] == "pronta", cap
    assert cap["numero_unico"] == OPERACAO
    assert cap["busca"] == "Proposta 123456"
    assert "operação COP 200909257" in cap["achado"] and "agência 2009" in cap["achado"]
    ids = [p["id"] for p in cap["passos"]]
    assert ids[:4] == ["sessao", "libraries", "busca", "base"]
    busca_passo = next(p for p in cap["passos"] if p["id"] == "busca")
    assert busca_passo["situacao"] == "ok" and OPERACAO in busca_passo["detalhe"]
    assert "NRO_PROP = 123456" in _sql(sas, "busca_183")[0]
    assert "NRO_PROP = 123456" in _sql(sas, "busca_100")[0]
    assert servico.estado(cap["analise_id"])["operacao"] == OPERACAO
    # o número achado é o que sobe como parâmetro da captura
    assert OPERACAO in sas.parametros["p_operacoes"].iloc[:, 0].tolist()


def test_chave_de_texto_vai_com_aspas(servico):
    sas = _sas(coltype="CHAR")
    _capturas(servico, sas).iniciar("123456", "c1234567", "senha", tipo="proposta")
    assert "NRO_PROP = '123456'" in _sql(sas, "busca_183")[0]


def test_pela_operacao_cop_vai_da_tcop100_a_proposta(servico):
    sas = _sas()
    cap = _capturas(servico, sas).iniciar("200909257", "c1234567", "senha", tipo="cop")
    assert cap["situacao"] == "pronta", cap
    assert "NRO_OPER = 200909257" in _sql(sas, "busca_100")[0]
    assert "NRO_PROP in (123456)" in _sql(sas, "busca_183")[0]


def test_pela_operacao_xer_com_a_agencia(servico):
    r183 = pd.DataFrame({"UNICO": [OPERACAO], "NRO_PROP": [98765.0], "NRO_OPER": [1230394.0],
                         "SISTEMA": ["XER"], "PRF_DEPE": [2121.0], "SITUACAO": [5.0]})
    sas = _sas(r183=r183, vrc=pd.DataFrame({"NRO_PROP": [98765.0, 98765.0]}))
    cap = _capturas(servico, sas).iniciar("1230394", "c1234567", "senha", tipo="xer", agencia="02121")

    assert cap["situacao"] == "pronta", cap
    assert cap["busca"] == "Operação XER 1230394, agência 2121"
    vrc = _sql(sas, "busca_vrc")[0]
    assert "CD_PRF_DEPE_VRC = 2121" in vrc and "NR_OPR_CRD = 1230394" in vrc
    assert "NRO_PROP in (98765)" in _sql(sas, "busca_183")[0]
    assert not _sql(sas, "busca_100")


def test_xer_sem_item_proposto_tenta_a_tcop183_pela_operacao(servico):
    r183 = pd.DataFrame({"UNICO": [OPERACAO], "NRO_PROP": [98765.0], "NRO_OPER": [1230394.0],
                         "SISTEMA": ["XER"], "PRF_DEPE": [2121.0], "SITUACAO": [5.0]})
    sas = _sas(r183=r183, vrc=pd.DataFrame())
    cap = _capturas(servico, sas).iniciar("1230394", "c1234567", "senha", tipo="xer", agencia="2121")
    assert cap["situacao"] == "pronta", cap
    sql = _sql(sas, "busca_183")[0]
    assert "NRO_OPER = 1230394" in sql and "PRF_DEPE = 2121" in sql and "'XER'" in sql


def test_proposta_sem_numero_unico_para_com_o_motivo(servico):
    r100 = pd.DataFrame()
    r183 = pd.DataFrame({"UNICO": [None], "NRO_PROP": [123456.0], "NRO_OPER": [None],
                         "SISTEMA": ["COP"], "PRF_DEPE": [2009.0], "SITUACAO": [1.0]})
    sas = _sas(r183=r183, r100=r100)
    cap = _capturas(servico, sas).iniciar("123456", "c1234567", "senha", tipo="proposta")

    assert cap["situacao"] == "falhou"
    assert "ainda sem número único" in cap["erro"] and "situação da proposta 1" in cap["erro"]
    situacoes = {p["id"]: p["situacao"] for p in cap["passos"]}
    assert situacoes["busca"] == "falhou" and situacoes["base"] == "pulado"
    assert sas.encerrada
    assert not cap["analise_id"]


def test_nao_encontrada(servico):
    sas = _sas(r183=pd.DataFrame(), r100=pd.DataFrame())
    cap = _capturas(servico, sas).iniciar("999", "c1234567", "senha", tipo="proposta")
    assert cap["situacao"] == "falhou" and "não encontrada no COP" in cap["erro"]


def test_dois_numeros_unicos_pedem_o_numero_unico(servico):
    outro = OPERACAO[:-1] + str((int(OPERACAO[-1]) + 1) % 10)
    r100 = pd.DataFrame({"UNICO": [OPERACAO, outro], "NRO_PROP": [1.0, 1.0],
                         "NRO_OPER": [5.0, 6.0], "SISTEMA": ["COP", "COP"], "PRF_DEPE": [1.0, 1.0]})
    sas = _sas(r100=r100)
    cap = _capturas(servico, sas).iniciar("123456", "c1234567", "senha", tipo="proposta")
    assert cap["situacao"] == "falhou" and "2 números únicos" in cap["erro"]


@pytest.mark.parametrize("tipo, numero, agencia, motivo", [
    ("xer", "1230394", "", "agência"),
    ("proposta", "1" * 13, "", "no máximo"),
    ("proposta", "000", "", "informe"),
    ("cpf", "123", "", "busque por"),
    ("unico", "123", "", "17 dígitos"),
])
def test_entradas_recusadas(tipo, numero, agencia, motivo):
    with pytest.raises(EntradaInvalida, match=motivo):
        busca.validar(tipo, numero, agencia)


def test_so_digitos_chegam_ao_sql():
    pedido = busca.validar("proposta", "12'; drop table x; --34")
    assert pedido.numero == "1234"
    with pytest.raises(ValueError):
        busca._valor({}, "TCOP183", "NRO_PROP", "1 or 1=1")
