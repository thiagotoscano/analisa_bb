"""
Testes do contrato do caso. Todos os numeros sao inventados.

O que importa: um arquivo fora do contrato e recusado com a lista de
problemas, o que entra sai igual, e o esquema em disco acompanha o codigo.
"""

from __future__ import annotations

import json

import pytest

from contrato import caso as ct
from contrato import gerar_esquema

CAR = "GO-1234567-" + "AB12" * 8


def _caso() -> ct.Caso:
    return ct.Caso(
        versao_contrato=ct.VERSAO,
        modelo_analise="reversao_gleba_fora_car",
        captura=ct.Captura("prova_gleba", "0.5.1", "2026-12-21T10:00:00", "ANL08"),
        campos={
            "numero_unico": ct.Campo("20990000000000017", ct.Fonte("DB2RCO", "CDL_RRL", "NR_UNCO_OPR")),
            "ref_bacen": ct.Campo(None, ct.Fonte("DB2RCO", "CDL_RRL", "CD_REF_BC"), "nao_veio"),
            "car_novo": ct.Campo(None, ct.Fonte("analista"), "manual"),
            "car_contratacao": ct.Campo(CAR, ct.Fonte("DB2RCO", "PRT_BEM_RLCD_MSG", "NR_CAR")),
        },
        mensagens=[ct.Mensagem("202502181015000001", "2025-02-18T10:15", "COR0001", 4, True, [CAR], ["11112222"])],
        glebas=[ct.Gleba("11112222", "33334444", 10.0, dentro_car_contratacao=ct.Medida(10.0, 10.0))],
        cars=[ct.Car(CAR, "contratacao", [ct.VersaoCar("2020-01-01", "", "AT", 50.0)])],
    )


def test_ida_e_volta_sem_perda():
    caso = _caso()
    lido = ct.de_json(ct.para_json(caso))
    assert lido == caso
    assert lido.glebas[0].dentro_car_contratacao.percentual == 100.0


def test_pendencias_sao_o_que_nao_veio_e_o_manual_vazio():
    assert _caso().pendencias() == ["ref_bacen", "car_novo"]


def test_arquivo_fora_do_contrato_lista_todos_os_problemas():
    dados = ct.para_dict(_caso())
    dados["campos"]["numero_unico"]["valor"] = ["lista"]
    dados["glebas"][0]["area_ha"] = "dez"
    dados["extra"] = 1
    del dados["captura"]["modelo"]

    with pytest.raises(ct.ContratoInvalido) as erro:
        ct.de_dict(dados)

    problemas = erro.value.problemas
    assert "caso.extra: campo desconhecido" in problemas
    assert "caso.captura.modelo: obrigatório" in problemas
    assert any(p.startswith("caso.campos.numero_unico.valor: esperava") for p in problemas)
    assert any(p.startswith("caso.glebas[0].area_ha: esperava") for p in problemas)


def test_corrigir_exige_motivo_e_original():
    caso = _caso()
    caso.campos["ref_bacen"] = ct.Campo("20990000001", ct.Fonte("DB2RCO"), "corrigido")

    with pytest.raises(ct.ContratoInvalido) as erro:
        ct.para_json(caso)

    assert "campos.ref_bacen: corrigido sem motivo" in erro.value.problemas
    assert "campos.ref_bacen: corrigido sem o valor original" in erro.value.problemas


def test_nao_veio_com_valor_e_situacao_inventada_sao_recusados():
    dados = ct.para_dict(_caso())
    dados["campos"]["ref_bacen"]["valor"] = "123"
    dados["campos"]["car_novo"]["situacao"] = "talvez"

    with pytest.raises(ct.ContratoInvalido) as erro:
        ct.de_dict(dados)

    assert "campos.ref_bacen: não veio, mas tem valor" in erro.value.problemas
    assert any(p.startswith("campos.car_novo.situacao: 'talvez'") for p in erro.value.problemas)


def test_percentual_sem_denominador_valido_e_recusado():
    caso = _caso()
    caso.glebas[0].dentro_car_hoje = ct.Medida(12.0, 10.0)
    with pytest.raises(ct.ContratoInvalido, match="dentro maior que o total"):
        ct.para_json(caso)


def test_versao_de_outro_contrato_e_recusada():
    dados = ct.para_dict(_caso())
    dados["versao_contrato"] = "2.0"
    with pytest.raises(ct.ContratoInvalido, match="este programa le a"):
        ct.de_dict(dados)


def test_json_invalido():
    with pytest.raises(ct.ContratoInvalido, match="JSON inválido"):
        ct.de_json("{")


def test_esquema_em_disco_acompanha_o_codigo():
    em_disco = gerar_esquema.DESTINO.read_text(encoding="utf-8")
    assert em_disco == gerar_esquema.texto(), "rode python contrato/gerar_esquema.py"


def test_esquema_descreve_o_caso():
    esquema = ct.esquema()
    campo = esquema["$defs"]["Campo"]
    assert campo["properties"]["situacao"]["enum"] == list(ct.SITUACOES)
    assert set(esquema["$defs"]["Caso"]["required"]) == {"versao_contrato", "modelo_analise", "captura"}
    json.dumps(esquema)  # serializavel
