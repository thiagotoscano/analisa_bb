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
            "NR_OPR": [200909257.0],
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
        "prova_base": pd.DataFrame({
            "NR_UNCO_OPR": [OPERACAO], "NRO_OPER": [4000999.0], "SG_SIS_OGM": ["PNG"],
            "NRO_PROP": [100200300.0], "NR_REF_RCR": ["20990000001"], "DTA_PARA_FORM": pd.to_datetime(["2025-02-18"]),
        }),
        "prova_cdl_tudo": pd.DataFrame({
            "OPR_TXT": [OPERACAO], "SG_SIS_CDU_CDL": ["COP"],
            "CD_PRF_OGNL_CDU": [2209.0], "CD_PRF_ATU_CDU": [2209.0], "CD_PRF_OUTRO": [9999.0],
        }),
        "prova_depe": pd.DataFrame({
            "PRF": [2209.0], "NM_DEPE": ["CORRENTINA"], "ORIGEM": ["DB2MST.DEPE.NM_DEPE"],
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
    assert campos["desclassificacao_motivo"] == "999 – Outros"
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


def test_operacao_e_dependencia():
    caso = _montar()
    assert caso.campos["operacao"].valor == "COP 200909257"
    assert caso.campos["dependencia"].valor == "2209 – Correntina"
    assert caso.campos["dependencia"].fonte.coluna == "CD_PRF_ATU_CDU"
    assert (caso.campos["operacao"].fonte.tabela, caso.campos["operacao"].fonte.coluna) == ("DSCL_OPR", "NR_OPR")
    assert "DB2MST.DEPE" in caso.campos["dependencia"].fonte.observacao


def test_xer_pede_o_prefixo():
    quadros = _quadros()
    quadros["prova_cdl_tudo"]["SG_SIS_CDU_CDL"] = ["XER"]
    assert _montar(quadros).campos["operacao"].valor == "XER 200909257, agência 2209"
    quadros["prova_cdl_tudo"] = quadros["prova_cdl_tudo"].drop(columns=["CD_PRF_OGNL_CDU", "CD_PRF_ATU_CDU", "CD_PRF_OUTRO"])
    caso = _montar(quadros)
    assert caso.campos["operacao"].valor == "XER 200909257"
    assert "prefixo" in caso.campos["operacao"].fonte.observacao
    assert caso.campos["dependencia"].situacao == "nao_veio"


def test_sem_nr_opr_na_desclassificacao_vale_o_tcop183():
    quadros = _quadros()
    quadros["prova_dscl"] = quadros["prova_dscl"].drop(columns=["NR_OPR"])
    campo = _montar(quadros).campos["operacao"]
    assert (campo.valor, campo.fonte.tabela) == ("COP 4000999", "TCOP183_TXT")


def test_dependencia_mudou_desde_a_contratacao():
    quadros = _quadros()
    quadros["prova_cdl_tudo"]["CD_PRF_ATU_CDU"] = [2009.0]
    quadros["prova_depe"] = pd.DataFrame({
        "PRF": [2209.0, 2009.0, 2009.0], "NM_DEPE": ["CORRENTINA", "PA CENTRO", "SANTA MARIA DA VITORIA"],
        "ORIGEM": ["DB2MST.TAB_DEPE_CFMD_BCRO.NM_DEPE", "DB2MST.PTAT.NM_RDZ_PTAT", "DB2MST.TAB_DEPE_CFMD_BCRO.NM_DEPE"],
    })
    campo = _montar(quadros).campos["dependencia"]
    assert campo.valor == "2009 – Santa Maria da Vitoria"
    assert "na contratação: 2209 – Correntina" in campo.fonte.observacao


def test_nome_da_dependencia_de_uma_copia_com_prefixo_em_texto():
    """0.6.6: o prefixo vem em texto das copias da tabela de dependencias."""
    quadros = _quadros()
    quadros["prova_depe"] = pd.DataFrame({
        "PRF": ["2209", "2209"], "NM_DEPE": ["PA CORRENTINA", "CORRENTINA"],
        "ORIGEM": ["DB2MST.PTAT.NM_RDZ_PTAT", "DB2RCO.DEPE.NM_DEPE"],
    })
    campo = _montar(quadros).campos["dependencia"]
    assert campo.valor == "2209 – Correntina"
    assert "DB2RCO.DEPE.NM_DEPE" in campo.fonte.observacao


def test_nome_da_dependencia_deixa_o_saa_se_houver_outro():
    """0.6.7: TAB_DEPENDENCIA traz o nome e o SAA-<nome> no mesmo prefixo."""
    origem = "DB2MCI.TAB_DEPENDENCIA.NOM_DEPENDENCIA"
    quadros = _quadros()
    quadros["prova_depe"] = pd.DataFrame({
        "PRF": ["2209", "2209"], "NM_DEPE": ["SAA-CORRENTINA", "CORRENTINA"],
        "ORIGEM": [origem, origem],
    })
    assert _montar(quadros).campos["dependencia"].valor == "2209 – Correntina"


def test_nome_da_dependencia_com_a_uf():
    """0.6.8: END_SIGL_UF da TAB_DEPENDENCIA vai junto do nome."""
    quadros = _quadros()
    quadros["prova_depe"] = pd.DataFrame({
        "PRF": ["2009", "2009"], "NM_DEPE": ["SAA-CORRENTINA", "CORRENTINA"], "UF": ["ba", "BA"],
        "ORIGEM": ["DB2MCI.TAB_DEPENDENCIA.NOM_DEPENDENCIA"] * 2,
    })
    quadros["prova_cdl_tudo"]["CD_PRF_ATU_CDU"] = 2009
    assert _montar(quadros).campos["dependencia"].valor == "2009 – Correntina – BA"


def test_nome_da_dependencia_so_com_saa_usa_o_saa():
    quadros = _quadros()
    quadros["prova_depe"] = pd.DataFrame({
        "PRF": ["2209"], "NM_DEPE": ["SAA-CORRENTINA"],
        "ORIGEM": ["DB2MCI.TAB_DEPENDENCIA.NOM_DEPENDENCIA"],
    })
    assert _montar(quadros).campos["dependencia"].valor == "2209 – Saa-correntina"


def test_desclassificacao_com_o_texto_do_dominio():
    campos = _montar().campos
    assert campos["desclassificacao_tipo"].valor == "1 – Desclassificação total"
    assert campos["desclassificacao_estado"].valor == "4 – Desclassificação acatada"
    assert "EST_DSCL" in campos["desclassificacao_estado"].fonte.observacao


def test_nome_proprio():
    assert envio.nome_proprio("SAO JOSE DO RIO PRETO") == "Sao Jose do Rio Preto"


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
    # Casos 3 e 4: COR0005 respondida com erro (estado 5) com outro CAR, e
    # a operacao (PRT_BEM) segue com o informado.
    quadros = _quadros()
    quadros["prova_msg"].loc[0, "CD_EST_MSG"] = 5.0
    quadros["prova_prt_bem"] = pd.DataFrame({"OPR_TXT": [OPERACAO], "NR_CAR": [ANTIGO]})

    caso = _montar(quadros)

    assert caso.campos["car_atual"].valor == ANTIGO
    assert caso.campos["car_atual"].fonte.tabela == "PRT_BEM"
    assert any(
        "18/08/2026 (COR0005, estado 5 (RESPONDIDA - COM INFORMACAO DE ERRO)) propõe o CAR" in a
        and "respondeu com erro, e a alteração não entrou" in a
        for a in caso.avisos
    )


def test_alteracao_sem_erro_que_nao_ficou_pode_ter_sido_recusada():
    quadros = _quadros()
    quadros["prova_msg"].loc[0, "CD_EST_MSG"] = 4.0
    quadros["prova_prt_bem"] = pd.DataFrame({"OPR_TXT": [OPERACAO], "NR_CAR": [ANTIGO]})
    caso = _montar(quadros)
    assert any("pode ter sido recusada" in a for a in caso.avisos)


def test_alteracao_que_valeu_nao_gera_aviso():
    # Caso 6: o CAR novo ficou na operacao.
    quadros = _quadros()
    quadros["prova_prt_bem"] = pd.DataFrame({"OPR_TXT": [OPERACAO], "NR_CAR": [NOVO]})
    caso = _montar(quadros)
    assert caso.campos["car_atual"].valor == NOVO
    assert not any("propõe o CAR" in a for a in caso.avisos)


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
    assert (estados[1], estados[5], estados[4]) == ("A", "B", "RESPONDIDA")
    # sem a tabela, vale a reserva tirada da TIP_EST_MSG (0.5.3)
    assert envio.estados_da_mensagem({})[5] == "RESPONDIDA - COM INFORMACAO DE ERRO"


# ---- etapa 12: geometria e CAR novo ----

GLEBA_WKT = "POLYGON ((-48 -15, -47.99 -15, -47.99 -14.99, -48 -15))"
CAR_WKT = "POLYGON ((-48.01 -15.01, -47.98 -15.01, -47.98 -14.98, -48.01 -14.98, -48.01 -15.01))"


def _com_geometria(quadros, tamanho_car=None):
    quadros["prova_car"] = quadros["prova_car"].assign(CD_IDFR_CAR=["101", "102"])
    linhas = [("GLEBA", "33334444", None, GLEBA_WKT, len(GLEBA_WKT))]
    linhas += [("CAR", ANTIGO, 101.0, CAR_WKT, tamanho_car or len(CAR_WKT))]
    quadros["prova_geo"] = pd.DataFrame(
        [{"TIPO": t, "ID": i, "VERSAO": v, "TAM_WKT": n, "PARTE": 1, "WKT_PARTE": w}
         for t, i, v, w, n in linhas]
    )
    return quadros


def test_caso_leva_o_wkt_da_gleba_e_da_versao_do_car():
    caso = _montar(_com_geometria(_quadros()))
    assert caso.glebas[0].geometria_wkt == GLEBA_WKT
    (car,) = [c for c in caso.cars if c.papel == "contratacao"]
    assert [v.id for v in car.versoes] == ["101", "102"]
    assert [bool(v.geometria_wkt) for v in car.versoes] == [True, False]
    # e o caso continua valido pelo contrato
    assert ct.de_json(ct.para_json(caso)).cars[0].versoes[0].geometria_wkt == CAR_WKT


def test_geometria_incompleta_fica_fora_com_aviso():
    caso = _montar(_com_geometria(_quadros(), tamanho_car=len(CAR_WKT) + 4000))
    assert caso.cars[0].versoes[0].geometria_wkt == ""
    assert any("veio incompleta" in a for a in caso.avisos)


def test_car_novo_apontado_vira_dado_do_analista_com_versoes():
    quadros = _quadros()
    novo = pd.DataFrame({
        "CD_CAR": [NOVO], "DT_INC_VGC": pd.to_datetime(["2026-06-01"]), "DT_FIM_VGC": [pd.NaT],
        "TX_EST_CAR": ["Ativo"], "AREA_CAR_HA": [130.0],
    })
    quadros["prova_car"] = pd.concat([quadros["prova_car"], novo], ignore_index=True)
    quadros["prova_sobrep"] = pd.concat([
        quadros["prova_sobrep"],
        novo.assign(CD_OBJ_ESPA_GLBA="33334444", AREA_GLEBA_HA=10.0, AREA_DENTRO_HA=9.9),
    ], ignore_index=True)

    assert envio.cars_da_captura(quadros) == sorted({ANTIGO, NOVO})
    caso = envio.montar_caso(
        OPERACAO, quadros, modelo="prova_gleba", versao="0.6.0",
        executada_em=AGORA, agora=AGORA, car_novo=NOVO,
    )
    campo = caso.campos["car_novo"]
    assert (campo.valor, campo.situacao, campo.fonte.sistema) == (NOVO, "manual", "analista")
    # no caso 6 o CAR novo ja e o atual da operacao: entra uma vez so
    assert [c.codigo for c in caso.cars].count(NOVO) == 1
    assert caso.glebas[0].dentro_car_novo.percentual == pytest.approx(99.0)


# ---- prova 0.6.0: buraco entre versões e situação cortada ----

def test_data_num_buraco_entre_versoes_usa_a_anterior_com_aviso():
    quadros = _quadros()
    fim = pd.to_datetime(["2025-01-10", None])
    quadros["prova_car"] = quadros["prova_car"].assign(DT_FIM_VGC=fim)
    quadros["prova_sobrep"] = quadros["prova_sobrep"].assign(DT_FIM_VGC=fim)

    caso = _montar(quadros)

    campo = caso.campos["situacao_car_contratacao"]
    assert campo.valor == "Pendente" and "anterior mais próxima, de 01/01/2020 a 10/01/2025" in campo.fonte.observacao
    assert caso.glebas[0].dentro_car_contratacao.percentual == pytest.approx(100.0)
    assert any("intervalo sem versão do CAR" in a for a in caso.avisos)


def test_situacao_cortada_pelo_oracle_volta_inteira():
    quadros = _quadros()
    quadros["prova_car"] = quadros["prova_car"].assign(TX_EST_CAR=["Pendente", "Cancelad"])
    caso = _montar(quadros)
    campo = caso.campos["situacao_car_hoje"]
    assert campo.valor == "Cancelado" and "veio cortado" in campo.fonte.observacao
    assert caso.cars[0].versoes[1].situacao == "Cancelado"
