"""
Testes da montagem do caso a partir da captura. Numeros inventados.

O caso modelo e o 6 da etapa 0: a inclusao traz o CAR antigo e a gleba
da contratacao; uma alteracao depois da defesa traz o CAR novo.
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import pytest

from contrato import caso as ct
from nucleo import envio

OPERACAO = "20990000000000017"
ANTIGO = "GO-1234567-" + "AB12" * 8
NOVO = "GO-1234567-" + "CD34" * 8
INCLUSAO, ALTERACAO = "20250218101500000001", "20260818151600000002"
AGORA = datetime(2026, 12, 21, 10, 0)


def _quadros():
    versoes = pd.DataFrame({
        "CD_CAR": [ANTIGO, ANTIGO],
        "DT_INC_VGC": pd.to_datetime(["2020-01-01", "2025-08-01"]),
        "DT_FIM_VGC": pd.to_datetime(["2025-08-01", None]),
        "TX_EST_CAR": ["Pendente", "Cancelado"],
        "AREA_CAR_HA": [120.0, 118.0],
    })
    return {
        "prova_cdl": pd.DataFrame({
            "OPR_TXT": [OPERACAO], "CDL_TXT": ["77"], "REF_BC_TXT": ["020990000001"],
            "DT_EMS": pd.to_datetime(["2025-02-18"]),
        }),
        "prova_dscl": pd.DataFrame({
            "CDL_TXT": ["0077"], "DT_DSCL_OPR": pd.to_datetime(["2026-05-25"]),
            "CD_MTV_DSCL_OPR": ["999"], "CD_TIP_DSCL_OPR": [1.0], "CD_EST_DSCL_OPR": [4.0],
        }),
        "prova_msg": pd.DataFrame({
            "OPR_TXT": [OPERACAO] * 2,
            "CD_MSG": [ALTERACAO, INCLUSAO],
            "CD_TIP_MSG": ["COR0005", "COR0001"],
            "CD_EST_MSG": [4.0, 4.0],
            "IN_MSG_INCL": ["N", "S"],
        }),
        "prova_prt_cod": pd.DataFrame({
            "cd_msg": [INCLUSAO, ALTERACAO], "NR_CAR": [ANTIGO.replace("-", ""), NOVO],
        }),
        "prova_rco": pd.DataFrame({
            "OPR_TXT": [OPERACAO] * 2,
            "UTZO_TXT": ["0000011112222", "0000099990000"],
            "INFD_TXT": ["0000033334444"] * 2,
            "CD_MSG": [INCLUSAO, ALTERACAO],
        }),
        "prova_utzo": pd.DataFrame({
            "NR_UTZO_GER": ["11112222"], "CD_OBJ_ESPA": ["33334444"], "TEM_GEOMETRIA": [1.0],
        }),
        "prova_car": versoes,
        "prova_sobrep": versoes.assign(
            CD_OBJ_ESPA_GLBA="33334444", AREA_GLEBA_HA=10.0, AREA_DENTRO_HA=[10.0, 0.0],
        ),
    }


def _montar(quadros=None):
    return envio.montar_caso(
        OPERACAO, quadros or _quadros(), modelo="prova_gleba", versao="0.5.1",
        executada_em=AGORA, servidor="ANL08", agora=AGORA,
    )


def test_caso_6_completo():
    caso = _montar()
    campos = {k: v.valor for k, v in caso.campos.items()}

    assert campos["numero_unico"] == OPERACAO
    assert campos["ref_bacen"] == "20990000001"
    assert campos["data_emissao"] == "2025-02-18"
    assert campos["desclassificacao_data"] == "2026-05-25"
    assert campos["desclassificacao_motivo"] == "999"
    assert campos["car_contratacao"] == ANTIGO
    assert campos["car_atual"] == NOVO
    assert campos["gleba_utilizada"] == "11112222"
    assert campos["gleba_informada"] == "33334444"
    assert campos["situacao_car_contratacao"] == "Pendente"
    assert campos["situacao_car_hoje"] == "Cancelado"
    assert caso.campos["car_contratacao"].fonte == ct.Fonte(
        "DB2RCO", "PRT_BEM_RLCD_MSG", "NR_CAR", "CAR da mensagem de inclusão"
    )


def test_mensagens_em_ordem_com_car_e_gleba():
    inclusao, alteracao = _montar().mensagens
    assert (inclusao.codigo, inclusao.inclusao, inclusao.cars) == (INCLUSAO, True, [ANTIGO])
    assert inclusao.data_hora == "2025-02-18T10:15"
    assert (alteracao.tipo, alteracao.cars, alteracao.glebas_utilizadas) == ("COR0005", [NOVO], ["99990000"])


def test_gleba_com_denominador_na_contratacao_e_hoje():
    gleba, trocada = _montar().glebas
    assert (gleba.utilizacao, gleba.gleba, gleba.vigente) == ("11112222", "33334444", True)
    assert gleba.dentro_car_contratacao == ct.Medida(10.0, 10.0)
    assert gleba.dentro_car_hoje == ct.Medida(0.0, 10.0)
    assert trocada.vigente is False and trocada.gleba == ""


def test_pendencias_e_avisos():
    caso = _montar()
    assert caso.pendencias() == ["desclassificacao_supervisao", "car_novo"]
    assert "utilização 99990000 não encontrada no Oracle" in caso.avisos


def test_o_que_falta_vira_pendencia_nao_erro():
    quadros = _quadros()
    for nome in ("prova_dscl", "prova_prt_cod", "prova_car", "prova_sobrep"):
        del quadros[nome]

    caso = _montar(quadros)

    assert {"desclassificacao_data", "car_contratacao", "car_atual",
            "situacao_car_contratacao"} <= set(caso.pendencias())
    assert caso.glebas[0].dentro_car_contratacao is None


def test_car_atual_vem_da_operacao_e_alteracao_que_nao_valeu_gera_aviso():
    # Casos 3 e 4: COR0005 respondida (estado 5) com outro CAR, mas a
    # operacao (PRT_BEM) segue com o informado.
    quadros = _quadros()
    quadros["prova_msg"].loc[0, "CD_EST_MSG"] = 5.0
    quadros["prova_prt_bem"] = pd.DataFrame({"OPR_TXT": [OPERACAO], "NR_CAR": [ANTIGO]})

    caso = _montar(quadros)

    assert caso.campos["car_atual"].valor == ANTIGO
    assert caso.campos["car_atual"].fonte.tabela == "PRT_BEM"
    assert any(
        "18/08/2026 (COR0005, estado 5 (Respondida)) propõe o CAR" in a and "recusada" in a
        for a in caso.avisos
    )


def test_alteracao_que_valeu_nao_gera_aviso():
    # Caso 6: o CAR novo ficou na operacao.
    quadros = _quadros()
    quadros["prova_prt_bem"] = pd.DataFrame({"OPR_TXT": [OPERACAO], "NR_CAR": [NOVO]})
    caso = _montar(quadros)
    assert caso.campos["car_atual"].valor == NOVO
    assert not any("recusada" in a for a in caso.avisos)


def test_sem_prt_bem_o_car_atual_vem_da_ultima_mensagem_com_aviso():
    caso = _montar()
    assert caso.campos["car_atual"].valor == NOVO
    assert caso.campos["car_atual"].fonte.tabela == "PRT_BEM_RLCD_MSG"
    assert any("sem PRT_BEM" in a for a in caso.avisos)


def test_operacao_fora_da_captura():
    with pytest.raises(envio.SemDados):
        envio.montar_caso("20990000000000099", _quadros(), modelo="m", versao="1",
                          executada_em=AGORA)


def test_o_caso_montado_segue_o_contrato():
    caso = _montar()
    assert ct.de_json(ct.para_json(caso)) == caso
    assert envio.nome_do_arquivo(caso) == f"caso_{OPERACAO}.json"


def test_operacoes_e_pode_montar():
    assert envio.operacoes_da_captura(_quadros()) == [OPERACAO]
    assert envio.pode_montar(_quadros())
    assert not envio.pode_montar({"prova_cdl": _quadros()["prova_cdl"]})


def test_texto_do_estado_vem_do_dominio():
    quadros = _quadros()
    quadros["prova_msg"].loc[0, "CD_EST_MSG"] = 5.0
    quadros["prova_tip_est"] = pd.DataFrame({
        "CD_TIP_EST_MSG": [4.0, 5.0], "TX_EST_MSG": ["Processada ", "Rejeitada"],
    })

    caso = _montar(quadros)

    assert [m.estado_texto for m in caso.mensagens] == ["Processada", "Rejeitada"]


def test_dominio_com_nomes_desconhecidos_e_achado_pelo_conteudo():
    quadros = {"prova_tip_est": pd.DataFrame({"COD": [1, 5], "DESCRICAO_LONGA": ["A", "B"]})}
    estados = envio.estados_da_mensagem(quadros)
    assert (estados[1], estados[5], estados[4]) == ("A", "B", "Enviada")
    # sem a tabela, vale o dicionario do RCO
    assert envio.estados_da_mensagem({})[5] == "Respondida"
