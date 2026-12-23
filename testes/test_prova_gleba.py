"""
Testes da prova da etapa 0. Todos os numeros sao inventados.

O que importa: o relatorio nao pode vazar numero completo, nao pode dizer
BATE sem bater, e um caminho que falhou nao pode esconder o outro.
"""

from __future__ import annotations

import re

import pandas as pd
import pytest

from diagnostico import prova_gleba as pg
from nucleo import modelo as mod
from nucleo import parametros
from nucleo.executor import verificar_programa

OPERACAO = "20990000000000017"
CAR = "GO-1234567-" + "AB12" * 8


def _caso(**outros):
    caso = dict.fromkeys(pg.CAMPOS, "")
    caso.update(
        NR_UNCO_OPR=OPERACAO, PROPOSTA="100.200.300", CONTRATO="0040/00999-9",
        REF_BACEN="20990000001", DATA="02/2025",
        GLEBA_UTILIZADA="11112222", GLEBA_INFORMADA="33334444", CAR=CAR,
    )
    caso.update(outros)
    return caso


def _quadros():
    versoes = pd.DataFrame({
        "CD_CAR": [CAR, CAR],
        "DT_INC_VGC": pd.to_datetime(["2020-01-01", "2025-08-01"]),
        "DT_FIM_VGC": pd.to_datetime(["2025-08-01", None]),
        "TX_EST_CAR": ["AT", "CA"],
    })
    return {
        "prova_base": pd.DataFrame({
            "NR_UNCO_OPR": [OPERACAO], "NRO_PROP": [100200300.0],
            "NRO_OPER": ["004000999"], "NR_REF_RCR": [20990000001.0],
            "DTA_PARA_FORM": pd.to_datetime(["2025-02-18"]),
        }),
        "prova_cop": pd.DataFrame({
            "NR_UNCO_OPR": [OPERACAO], "ORIGEM": ["UNICO_OBJ"],
            "UTZO_TXT": ["0000011112222"], "GLBA_TXT": ["0000033334444"],
        }),
        "prova_rco": pd.DataFrame({
            "OPR_TXT": [OPERACAO], "UTZO_TXT": ["0000011112222"],
            "INFD_TXT": ["0000033334444"],
        }),
        "prova_cdl": pd.DataFrame({
            "OPR_TXT": [OPERACAO], "CDL_TXT": ["77"], "REF_BC_TXT": ["020990000001"],
            "DT_EMS": pd.to_datetime(["2025-02-17"]),
        }),
        "prova_opr_bc": pd.DataFrame({
            "OPR_TXT": [OPERACAO], "REF_BC_TXT": ["0209900000019"],
            "DT_FRMZ_OPR": pd.to_datetime(["2025-02-18"]),
        }),
        "prova_dscl": pd.DataFrame({
            "CDL_TXT": ["0077"], "DT_DSCL_OPR": pd.to_datetime(["2026-05-25"]),
            "CD_MTV_DSCL_OPR": ["999"], "CD_TIP_DSCL_OPR": [1], "CD_EST_DSCL_OPR": [4],
        }),
        "prova_utzo": pd.DataFrame({
            "NR_UTZO_GER": ["11112222"], "CD_OBJ_ESPA": ["33334444"],
            "TEM_GEOMETRIA": [1.0],
        }),
        "prova_car": versoes,
        "prova_sobrep": versoes.assign(
            CD_OBJ_ESPA_GLBA="33334444", AREA_GLEBA_HA=10.0,
            AREA_DENTRO_HA=[10.0, 0.0],
        ),
    }


def test_caso_completo():
    texto = "\n".join(pg.comparar(_caso(), _quadros()))

    assert "Proposta: BATE" in texto
    assert "Ref. Bacen no TCOP183: BATE" in texto
    assert "Ref. Bacen na cédula: BATE" in texto
    assert "Ref. Bacen na operação: NÃO BATE" in texto
    assert "12 dígitos, esperado 11; contém o esperado" in texto
    assert "Formalização (Bacen): BATE, 18/02/2025" in texto
    assert "Desclassificação: 25/05/2026, motivo 999" in texto
    assert "Caminho A (COP), gleba utilizada: BATE" in texto
    assert "Caminho A (COP), gleba informada: BATE" in texto
    assert "Caminho B (RCO), gleba informada: BATE" in texto
    assert "Caminho B (RCO), gleba utilizada: BATE" in texto
    assert "UNICO_OBJ (1)" in texto
    assert "Situação do CAR na contratação: AT" in texto
    assert "Situação do CAR hoje: CA" in texto
    assert "É a gleba por trás da utilizada" in texto
    assert "2 versões, 1 vigente(s)" in texto
    assert "na contratação: 100.00%" in texto
    assert "hoje: 0.00%" in texto


def test_um_caminho_que_falha_nao_esconde_o_outro():
    quadros = _quadros()
    del quadros["prova_cop"]
    texto = "\n".join(pg.comparar(_caso(), quadros))

    assert "Caminho A (COP), gleba utilizada: NÃO VEIO" in texto
    assert "Caminho B (RCO), gleba utilizada: BATE" in texto


def test_sem_nenhum_dado_nada_bate():
    texto = "\n".join(pg.comparar(_caso(), {}))

    assert "BATE" not in texto
    assert "NÃO VEIO" in texto


def test_gleba_errada_nao_bate():
    quadros = _quadros()
    quadros["prova_rco"]["UTZO_TXT"] = ["99998888"]
    texto = "\n".join(pg.comparar(_caso(), quadros))

    assert "Caminho B (RCO), gleba utilizada: NÃO BATE" in texto


def test_relatorio_nao_traz_numero_completo():
    etapas = [("rota_rco", "FALHOU", "", f"valor {OPERACAO} recusado para {CAR}")]
    texto = pg.montar_relatorio(
        [_caso(GLEBA_UTILIZADA="55556666")], _quadros(), etapas, []
    )

    for segredo in (OPERACAO, CAR, "11112222", "33334444", "55556666", "100200300"):
        assert segredo not in texto

    assert "CASO 1 (final 0017)" in texto


def test_mascara_cpf_e_cnpj_formatados():
    texto = pg.mascarar("CPF/CNPJ : 123.456.789-01 - Tit. e 12.345.678/0001-90; data 13/02/1988")
    assert texto == "CPF/CNPJ : CPF *** - Tit. e CNPJ ***; data 13/02/1988"


@pytest.mark.parametrize("escrito", [CAR, CAR.replace("-", ""), CAR.lower()])
def test_car_com_e_sem_hifen(escrito):
    assert pg.normalizar_car(escrito) == CAR


def test_car_incompleto_e_recusado():
    assert pg.normalizar_car(CAR[:-1]) == ""


def test_troca_de_versao_no_mesmo_dia_fica_com_uma_so():
    versoes = _quadros()["prova_car"]
    vigentes = pg.versao_vigente(versoes, pd.Timestamp("2025-08-01"))

    assert len(vigentes) == 1
    assert vigentes.iloc[0]["DT_INC_VGC"] == pd.Timestamp("2025-08-01")


def test_gabarito_cortado_pelo_excel_e_recusado(tmp_path):
    arquivo = tmp_path / "g.csv"
    arquivo.write_text("NR_UNCO_OPR;CAR\n2,0E+16;\n", encoding="utf-8")

    with pytest.raises(ValueError, match="17 dígitos"):
        pg.ler_gabarito(arquivo)


def test_gabarito_so_com_a_operacao(tmp_path):
    arquivo = tmp_path / "g.csv"
    arquivo.write_text(f"NR_UNCO_OPR\n{OPERACAO}\n", encoding="utf-8")

    (caso,) = pg.ler_gabarito(arquivo)
    assert caso["NR_UNCO_OPR"] == OPERACAO and caso["CAR"] == ""


def test_modelo_passa_no_contrato_e_na_verificacao():
    modelo = mod.carregar(pg.MODELO)

    for etapa in modelo.etapas:
        codigo = modelo.sas_da_etapa(etapa)
        verificar_programa(codigo, etapa.id)
        # nome e MCI do cliente nao entram na prova
        assert "NM_CLI" not in codigo and "CD_CLI" not in codigo

    preparado = parametros.validar(modelo, {"operacoes": [OPERACAO], "cars": [CAR]})
    assert list(preparado.datasets["p_operacoes"].columns) == ["NR_UNCO_OPR"]
    assert list(preparado.datasets["p_cars"].columns) == ["CD_CAR"]


class SasFalso:
    """Falha so no caminho A, e anota o que foi submetido."""

    def __init__(self):
        self.rodou = []

    def submit(self, codigo, results="TEXT"):
        if "ANALISA_LINHAS" in codigo:
            return {"LOG": "ANALISA_LINHAS=."}
        self.rodou.append(codigo)
        falha = "connect using DB2COP" in codigo
        return {"LOG": "ERROR: sem acesso" if falha else "NOTE: ok"}


def test_etapas_seguem_depois_de_um_erro():
    modelo = mod.carregar(pg.MODELO)
    sas = SasFalso()
    etapas, quadros = pg.rodar_etapas(sas, modelo)

    assert len(sas.rodou) == len(modelo.etapas)
    assert [e[0] for e in etapas if e[1] == "FALHOU"] == ["rota_cop", "desclassificacao", "campos_car", "identificacao", "proposta"]
    assert quadros == {}


def test_qr_divide_sem_perder_texto():
    from diagnostico import qr

    texto = "".join(f"linha {i} " + "x" * 50 + "\n" for i in range(60)) + "y" * 2000
    blocos = qr.pedacos(texto, 500)

    assert "".join(blocos) == texto
    assert all(len(b) <= 500 for b in blocos)


def test_qr_sai_mascarado():
    pytest.importorskip("segno")
    from diagnostico import qr

    conteudo = qr.pagina(f"operacao {OPERACAO} no {CAR}\n", "teste")

    assert OPERACAO not in conteudo and CAR not in conteudo
    assert "<svg" in conteudo


def test_utilizacao_so_no_historico():
    quadros = _quadros()
    quadros["prova_utzo_hst"] = quadros.pop("prova_utzo").drop(columns="TEM_GEOMETRIA")
    texto = "\n".join(pg.comparar(_caso(), quadros))

    assert "só no HISTÓRICO" in texto
    assert "na contratação: 100.00%" in texto


def test_qr_declara_utf8():
    """Sem isso o celular le os acentos como japones."""
    segno = pytest.importorskip("segno")
    from diagnostico import qr

    chamadas = []
    original = segno.make

    def espiao(*args, **opcoes):
        chamadas.append(opcoes.get("encoding"))
        return original(*args, **opcoes)

    segno.make = espiao
    try:
        qr.pagina("OPERAÇÃO não\n", "teste")
    finally:
        segno.make = original

    assert chamadas == ["utf-8"]


def test_qr_compactado_volta_igual_em_qualquer_ordem():
    from diagnostico import qr

    texto = "".join(f"CASO {i}: Gleba dentro do CAR hoje: 0.00% — não\n" for i in range(3000))
    blocos = qr.compactar(texto, 500)
    assert len(blocos) > 2
    assert all(re.fullmatch(r"AQR\.\d+\.\d+\.[A-Z2-7]+", b) for b in blocos)

    colado = "lixo antes\n" + "\n\n".join(reversed(blocos)) + "\nlixo depois"
    assert qr.descompactar(colado) == texto


def test_qr_compactado_avisa_bloco_faltando():
    from diagnostico import qr

    blocos = qr.compactar("x" * 50000 + "".join(map(str, range(9000))), 300)
    with pytest.raises(ValueError, match="faltam os blocos \\[2\\]"):
        qr.descompactar(" ".join(blocos[:1] + blocos[2:]))


def test_qr_texto_longo_vai_compactado_e_mascarado():
    segno = pytest.importorskip("segno")
    from diagnostico import qr

    texto = "".join(f"linha {i} da operacao {OPERACAO}\n" for i in range(400))
    pagina = qr.pagina(texto, "teste")

    assert "Compactado" in pagina and OPERACAO not in pagina


def test_muitas_utilizacoes_viram_uma_linha():
    quadros = _quadros()
    muitas = [str(50000000 + i) for i in range(40)]
    quadros["prova_rco"] = pd.DataFrame({
        "OPR_TXT": [OPERACAO] * 41, "UTZO_TXT": muitas + ["11112222"],
        "INFD_TXT": ["33334444"] * 41,
    })
    quadros["prova_utzo"] = pd.DataFrame({
        "NR_UTZO_GER": muitas + ["11112222"], "CD_OBJ_ESPA": ["33334444"] * 41,
        "TEM_GEOMETRIA": [1.0] * 41,
    })
    linhas = [l for l in pg.comparar(_caso(), quadros) if l.startswith("Oracle")]

    assert linhas == ["Oracle, 41 utilizações (inclui a do gabarito): existe, com geometria"]


def test_acha_a_coluna_com_a_data_do_parecer():
    quadros = _quadros()
    quadros["prova_ctr"] = pd.DataFrame({
        "OPR_TXT": ["0" + OPERACAO],
        "DT_ABTR": pd.to_datetime(["2025-01-10"]),
        "DT_FRMZ": pd.to_datetime(["2025-02-18"]),
    })
    caso = _caso(DATA="18/02/2025")
    linha = next(l for l in pg.comparar(caso, quadros) if l.startswith("Data do parecer"))

    assert "CTR_OPR.DT_FRMZ" in linha
    assert "CDL_RRL.DT_EMS" not in linha  # 17/02
    assert "DT_ABTR" not in linha


NOVO = "GO-1234567-" + "CD34" * 8


def _quadros_com_novo():
    quadros = _quadros()
    novo = pd.DataFrame({
        "CD_CAR": [NOVO], "DT_INC_VGC": pd.to_datetime(["2026-03-01"]),
        "DT_FIM_VGC": pd.to_datetime([None]), "TX_EST_CAR": ["AT"],
    })
    quadros["prova_car"] = pd.concat([quadros["prova_car"], novo], ignore_index=True)
    quadros["prova_sobrep"] = pd.concat([
        quadros["prova_sobrep"],
        novo.assign(CD_OBJ_ESPA_GLBA="33334444", AREA_GLEBA_HA=10.0, AREA_DENTRO_HA=9.7),
    ], ignore_index=True)
    antigo = quadros["prova_car"].iloc[:2]
    quadros["prova_car_novo"] = antigo.assign(
        CD_ANTIGO=CAR, CD_NOVO=NOVO, AREA_ANTIGO_HA=[100.0, 80.0],
        AREA_COMUM_HA=[98.81, 80.0],
    )
    return quadros


def test_car_novo_da_defesa():
    texto = "\n".join(pg.comparar(_caso(CAR_NOVO=NOVO), _quadros_com_novo()))

    assert "CAR novo (defesa): 1 versões, situação hoje: AT" in texto
    assert "Gleba dentro do CAR novo hoje: 97.00% da gleba" in texto
    assert "CAR informado na contratação dentro do CAR novo: 98.81% do antigo" in texto
    assert "CAR informado na última versão dentro do CAR novo: 100.00% do antigo" in texto


def test_car_novo_conta_so_a_versao_vigente_do_novo():
    # O Oracle deixa versoes antigas do novo sem fim de vigencia; o passo 9
    # cruza com todas. Fica so a vigente hoje, a da conta da gleba.
    quadros = _quadros_com_novo()
    atual = quadros["prova_car_novo"].assign(NOVO_INC_VGC=pd.Timestamp("2026-03-01"))
    velha = atual.assign(NOVO_INC_VGC=pd.Timestamp("2025-01-01"), AREA_COMUM_HA=[45.0, 0.0])
    quadros["prova_car_novo"] = pd.concat([velha, atual], ignore_index=True)

    linhas = [
        l for l in pg.comparar(_caso(CAR_NOVO=NOVO), quadros) if "dentro do CAR novo:" in l
    ]
    assert linhas == [
        "CAR informado na contratação dentro do CAR novo: 98.81% do antigo (98.81 de 100.00 ha)",
        "CAR informado na última versão dentro do CAR novo: 100.00% do antigo (80.00 de 80.00 ha)",
    ]


def _quadros_com_mensagens(prt_com_cd_msg=True):
    # O caso 6: a inclusao com o CAR antigo; uma alteracao COR0005 depois
    # da defesa troca o CAR pelo novo e a gleba utilizada.
    quadros = _quadros()
    inclusao, alteracao = "20250218101500000001", "20260818151600000002"
    quadros["prova_msg"] = pd.DataFrame({
        "OPR_TXT": [OPERACAO] * 2,
        "CD_MSG": [alteracao, inclusao],
        "CD_TIP_MSG": ["COR0005", "COR0001"],
        "CD_EST_MSG": [3.0, 3.0],
        "IN_MSG_INCL": ["N", "S"],
    })
    prt = pd.DataFrame({
        "OPR_TXT": [OPERACAO] * 2,
        "NR_CAR": [CAR.replace("-", ""), NOVO],
    })
    if prt_com_cd_msg:
        prt["CD_MSG"] = [inclusao, alteracao]
    quadros["prova_prt_msg"] = prt
    quadros["prova_rco"] = pd.DataFrame({
        "OPR_TXT": [OPERACAO] * 2,
        "UTZO_TXT": ["0000011112222", "0000099990000"],
        "INFD_TXT": ["0000033334444"] * 2,
        "CD_MSG": [inclusao, alteracao],
    })
    return quadros


def test_mensagens_do_rco_em_ordem_com_car_e_gleba():
    linhas = pg.mensagens_rco(_caso(CAR_NOVO=NOVO), _quadros_com_mensagens())

    assert linhas == [
        "Mensagens do RCO: 2, da mais antiga para a mais nova",
        f"  Mensagem 20250218101500000001 (18/02/2025 10:15), inclusão, COR0001, "
        f"estado 3 (RESPONDIDA - PENDENTE DE TRATAMENTO), "
        f"CAR {CAR} (é o informado), gleba utilizada 11112222",
        f"  Mensagem 20260818151600000002 (18/08/2026 15:16), COR0005, "
        f"estado 3 (RESPONDIDA - PENDENTE DE TRATAMENTO), "
        f"CAR {NOVO} (É O CAR NOVO do parecer), gleba utilizada 99990000",
        f"CAR na inclusão: {CAR} (é o informado)",
        f"CAR na última mensagem: {NOVO} (É O CAR NOVO do parecer)",
    ]


def test_mensagens_sem_cd_msg_no_proprietario_listam_os_cars():
    linhas = pg.mensagens_rco(_caso(CAR_NOVO=NOVO), _quadros_com_mensagens(False))
    assert linhas[-1] == (
        "CAR por mensagem: nenhuma coluna do proprietário casa com o número "
        f"da mensagem; CARs dela: {CAR} (é o informado); {NOVO} (É O CAR NOVO do parecer)"
    )


def test_coluna_da_mensagem_e_descoberta_pelo_valor():
    # 0.5.1: a chave pode ter outro nome; vale a coluna cujos valores sao
    # numeros de mensagem.
    quadros = _quadros_com_mensagens(False)
    inclusao, alteracao = "20250218101500000001", "20260818151600000002"
    quadros["prova_prt_msg"]["NR_MSG_SICOR"] = [inclusao, alteracao]

    linhas = pg.mensagens_rco(_caso(CAR_NOVO=NOVO), quadros)

    assert f"CAR na inclusão: {CAR} (é o informado)" in linhas
    assert f"CAR na última mensagem: {NOVO} (É O CAR NOVO do parecer)" in linhas


def test_proprietario_achado_pelo_car_sem_a_operacao():
    # Pelo CAR, a linha vem sem OPR_TXT: entra no caso pelo CAR e pela
    # mensagem; a de outro CAR e outra mensagem fica de fora.
    quadros = _quadros_com_mensagens(False)
    inclusao = "20250218101500000001"
    del quadros["prova_prt_msg"]
    outro = "GO-7654321-" + "EF56" * 8
    quadros["prova_prt_car"] = pd.DataFrame({
        "CD_MSG": [inclusao, "20240101000000000009"],
        "NR_CAR": [CAR, outro],
    })

    prt = pg.proprietario_do_caso(_caso(CAR_NOVO=NOVO), quadros)

    assert prt["NR_CAR"].tolist() == [CAR]
    linhas = pg.mensagens_rco(_caso(CAR_NOVO=NOVO), quadros)
    assert f"CAR na inclusão: {CAR} (é o informado)" in linhas


def test_coluna_da_mensagem_vazia_quando_nada_casa():
    prt = pd.DataFrame({"NR_CAR": [CAR], "OUTRA": ["123"]})
    assert pg.coluna_da_mensagem(prt, ["20250218101500000001"]) == ""
    assert pg.coluna_da_mensagem(pd.DataFrame(), ["1"]) == ""


def test_diagnostico_do_proprietario_no_relatorio():
    quadros = _quadros_com_mensagens(False)
    quadros["prova_msg_cat"] = pd.DataFrame({
        "TBNAME": ["PRT_BEM_RLCD_MSG"] * 3 + ["MSG"] * 2,
        "COLNO": [1, 2, 3, 1, 2],
        "NAME": ["NR_CAD_CDL_RRL", "NR_SEQL_MSG", "NR_CAR", "NR_CAD_CDL_RRL", "CD_MSG"],
        "COLTYPE": ["DECIMAL", "DECIMAL", "CHAR", "DECIMAL", "CHAR"],
        "LENGTH": [11, 5, 45, 11, 20],
        "CARDF": [0.0] * 3 + [9_000_000.0] * 2,
    })
    quadros["prova_prt_tam"] = pd.DataFrame({
        "Tabela": ["PRT_BEM_RLCD_MSG", "PRT_BEM"],
        "linhas": [0, 1_234_567],
        "MENOR_CDL": ["", "000010"],
        "MAIOR_CDL": ["", "000900"],
    })

    texto = pg.montar_relatorio([_caso(CAR_NOVO=NOVO)], quadros, [], [])

    assert "PROPRIETÁRIO POR MENSAGEM (DB2RCO.PRT_BEM_RLCD_MSG)" in texto
    assert "PRT_BEM_RLCD_MSG: 3 colunas, 0 linhas pelo catálogo" in texto
    assert "colunas: NR_CAD_CDL_RRL, NR_SEQL_MSG, NR_CAR" in texto
    assert "colunas em comum com MSG: NR_CAD_CDL_RRL" in texto
    assert "PRT_BEM: 1.234.567 linhas contadas, cédulas da prova dentro da faixa: 1 de 1" in texto
    assert "busca pela cédula: 2 linhas, nenhuma coluna casa com o número da mensagem" in texto
    assert "busca pelo número da mensagem: 0 linhas" in texto


def test_mensagens_saem_mascaradas_no_relatorio():
    texto = pg.montar_relatorio([_caso(CAR_NOVO=NOVO)], _quadros_com_mensagens(), [], [])
    assert "20260818151600000002" not in texto and NOVO not in texto
    assert "Mensagem ...0002 (18/08/2026 15:16)" in texto


def test_sem_mensagens_o_relatorio_nao_muda():
    assert pg.mensagens_rco(_caso(), _quadros()) == []


def test_sem_car_novo_o_relatorio_nao_muda():
    texto = "\n".join(pg.comparar(_caso(), _quadros_com_novo()))
    assert "CAR novo" not in texto


def test_car_novo_sem_a_conta_avisa():
    quadros = _quadros_com_novo()
    del quadros["prova_car_novo"]
    texto = "\n".join(pg.comparar(_caso(CAR_NOVO=NOVO), quadros))
    assert "CAR informado dentro do CAR novo: NÃO CALCULADO" in texto


def test_car_novo_sai_mascarado():
    texto = pg.montar_relatorio([_caso(CAR_NOVO=NOVO)], _quadros_com_novo(), [], [])
    assert NOVO not in texto and CAR not in texto


def test_gabarito_com_car_novo(tmp_path):
    arquivo = tmp_path / "g.csv"
    arquivo.write_text(
        f"NR_UNCO_OPR;CAR;CAR_NOVO\n{OPERACAO};{CAR};{NOVO.replace('-', '')}\n",
        encoding="utf-8",
    )
    (caso,) = pg.ler_gabarito(arquivo)
    assert caso["CAR_NOVO"] == NOVO


def test_car_novo_sem_o_informado_e_recusado(tmp_path):
    arquivo = tmp_path / "g.csv"
    arquivo.write_text(f"NR_UNCO_OPR;CAR_NOVO\n{OPERACAO};{NOVO}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="CAR_NOVO sem o CAR"):
        pg.ler_gabarito(arquivo)


def test_par_de_car_vira_parametro():
    modelo = mod.carregar(pg.MODELO)
    preparado = parametros.validar(modelo, {
        "operacoes": [OPERACAO], "cars": [CAR, NOVO], "pares_car": [f"{CAR}>{NOVO}"],
    })
    assert preparado.datasets["p_pares_car"]["PAR_CAR"].tolist() == [f"{CAR}>{NOVO}"]


def _catalogo_car():
    return pd.DataFrame({
        "TBCREATOR": ["DB2RCO", "DB2RCO", "DB2COP", "DB2GST", "DB2OPR"],
        "TBNAME": ["CDL_CAR", "CDL_CAR", "OBJ", "FCH", "CTR"],
        "NAME": ["CD_CAR", "IN_CAR", "CD_CART", "CD_CAR_NOVO", "CD_CAR"],
        "COLTYPE": ["VARCHAR", "CHAR", "CHAR", "CHAR", "CHAR"],
        "LENGTH": [60, 1, 60, 60, 60],
        "CHAVE": ["NR_CAD_CDL_RRL", "NR_CAD_CDL_RRL", "NR_UNCO_OPR", "NR_UNCO_OPR", None],
    })


def test_colunas_de_car_so_com_codigo_e_chave():
    ligadas = pg.colunas_de_car(_catalogo_car())
    assert ligadas == {
        ("DB2RCO", "CDL_CAR", "NR_CAD_CDL_RRL"): ["CD_CAR"],
        ("DB2GST", "FCH", "NR_UNCO_OPR"): ["CD_CAR_NOVO"],
    }


class SasDoCar:
    def __init__(self):
        self.codigos = []

    def submit(self, codigo, results="TEXT"):
        self.codigos.append(codigo)
        return {"LOG": "ERROR: tabela sumiu" if "DB2GST" in codigo else "NOTE: ok"}

    def sasdata2dataframe(self, table, libref):
        return pd.DataFrame({"CHAVE_TXT": ["0000077"], "CD_CAR": [NOVO.replace("-", "")]})


def test_le_o_car_gravado_pela_cedula_e_compara():
    quadros = _quadros()
    quadros["prova_cat_car"] = _catalogo_car()
    sas = SasDoCar()
    gravados, falhas = pg.ler_car_na_base(sas, quadros, [_caso(CAR_NOVO=NOVO)])

    assert "NR_CAD_CDL_RRL in (77)" in sas.codigos[0]
    assert [f[1] for f in falhas] == ["FALHOU"]
    assert gravados.values.tolist() == [[OPERACAO, "DB2RCO.CDL_CAR.CD_CAR", NOVO.replace("-", "")]]

    quadros["prova_car_base"] = gravados
    linhas = pg.car_gravado(_caso(CAR_NOVO=NOVO), quadros)
    assert linhas == [f"CAR na base, DB2RCO.CDL_CAR.CD_CAR: {NOVO} (É O CAR NOVO do parecer)"]

    texto = pg.montar_relatorio([_caso(CAR_NOVO=NOVO)], quadros, falhas, [])
    assert "DB2RCO.CDL_CAR: CD_CAR (pela NR_CAD_CDL_RRL)" in texto
    assert NOVO not in texto
    # A do DB2OPR nao tem chave da operacao: nao e lida, mas aparece.
    assert "sem a chave da operação ou da cédula (não lidas):\n    DB2OPR.CTR: CD_CAR" in texto


def test_colunas_de_car_sem_chave_aparecem_a_parte():
    assert pg.colunas_de_car_sem_chave(_catalogo_car()) == {("DB2OPR", "CTR"): ["CD_CAR"]}


def test_car_gravado_que_e_o_informado():
    quadros = {"prova_car_base": pd.DataFrame(
        {"OPR": [OPERACAO], "ORIGEM": ["DB2COP.X.CD_CAR"], "VALOR": [CAR]}
    )}
    assert pg.car_gravado(_caso(), quadros) == [f"CAR na base, DB2COP.X.CD_CAR: {CAR} (é o informado)"]


def test_sem_catalogo_nao_le_nada():
    gravados, falhas = pg.ler_car_na_base(SasDoCar(), {}, [_caso()])
    assert gravados.empty and falhas == []


def test_estado_da_mensagem_com_texto_e_dominio_no_relatorio():
    quadros = _quadros_com_mensagens()
    quadros["prova_tip_est"] = pd.DataFrame({"CD_TIP_EST_MSG": [3], "TX_EST_MSG": ["Confirmada"]})

    linhas = pg.mensagens_rco(_caso(CAR_NOVO=NOVO), quadros)
    assert "estado 3 (Confirmada)" in linhas[1]

    texto = pg.montar_relatorio([_caso(CAR_NOVO=NOVO)], quadros, [], [])
    assert "ESTADOS DA MENSAGEM (DB2RCO.TIP_EST_MSG)" in texto
    assert "  3: Confirmada\n" in texto and "  5: RESPONDIDA - COM INFORMACAO DE ERRO\n" in texto


# ---- etapa 12: geometria ----

def test_relatorio_confere_a_geometria_sem_mostrar_coordenada():
    import testes.test_envio as te
    quadros = te._com_geometria(te._quadros())
    quadros["prova_geo_col"] = pd.DataFrame({
        "DATA_TYPE": ["VARCHAR2"], "DATA_LENGTH": [8], "CHAR_LENGTH": [8], "CHAR_USED": ["B"],
    })
    quadros["prova_geo_cat"] = pd.DataFrame({
        "TBNAME": ["LCZC_EPRD_DTNC_MSG"], "NAME": ["TX_WKT_GLBA"], "COLTYPE": ["CLOB"], "LENGTH": [1048576],
    })
    caso = _caso(NR_UNCO_OPR=te.OPERACAO, CAR=te.ANTIGO)

    texto = pg.montar_relatorio([caso], quadros, [], [])

    assert "GEOMETRIA (etapa 12)" in texto
    assert "2 fatias, 2 geometrias: 1 glebas, 1 versões de CAR" in texto
    assert "Gleba ...4444: 55 caracteres, SRID ?, completa, 1 polígono(s), 4 vértices" in texto
    assert "TX_EST_CAR no Oracle: VARCHAR2(8 bytes, 8 bytes)" in texto
    assert "LCZC_EPRD_DTNC_MSG.TX_WKT_GLBA (CLOB" in texto
    assert "Caso 1, Na contratação: 2 camada(s); Distância da gleba ...2222" in texto
    # nenhuma coordenada sai pelo QR
    assert "-47.99" not in texto and "-48" not in texto


def test_relatorio_sem_etapa_12_nao_tem_secao():
    texto = pg.montar_relatorio([_caso()], _quadros(), [], [])
    assert "GEOMETRIA" not in texto


# ---- 0.6.1: tempo e CAR da operação pela etapa 11 ----

@pytest.mark.parametrize("segundos, texto", [
    (0.4, "0 s"), (59, "59 s"), (65, "1 min 05 s"), (1200, "20 min 00 s"), (3725, "1 h 02 min"),
])
def test_duracao(segundos, texto):
    assert pg.duracao(segundos) == texto


def test_car_na_base_sem_a_leitura_lenta_vem_da_prt_bem():
    quadros = {"prova_prt_bem": pd.DataFrame({"OPR_TXT": [OPERACAO], "NR_CAR": [CAR]})}
    assert pg.car_gravado(_caso(), quadros) == [f"CAR na base, DB2RCO.PRT_BEM.NR_CAR: {CAR} (é o informado)"]


# ---- identificação (0.6.4) ----

def test_relatorio_mostra_a_identificacao_sem_dado_de_cliente():
    from testes.test_envio import _quadros as quadros_do_envio
    quadros = quadros_do_envio()
    quadros["prova_cat_ident"] = pd.DataFrame({
        "TBCREATOR": ["DB2RCO", "DB2RCO", "DB2COP", "DB2COP", "DB2MST", "DB2MST"],
        "TBNAME": ["CDL_RRL", "CDL_RRL", "DSCL_OPR", "DSCL_OPR", "TAB_DEPE_CFMD_BCRO", "TAB_DEPE_CFMD_BCRO"],
        "NAME": ["NR_UNCO_OPR", "CD_PRF_ATU_CDU", "CD_EST_DSCL_OPR", "VL_DSCL", "CD_PRF_DEPE", "NM_DEPE"],
    })
    texto = pg.montar_relatorio([_caso()], quadros, [], [])
    assert "IDENTIFICAÇÃO (etapa 13)" in texto
    assert "DB2RCO.CDL_RRL (2 colunas): NR_UNCO_OPR, CD_PRF_ATU_CDU" in texto
    assert "DB2COP.DSCL_OPR (2 colunas): CD_EST_DSCL_OPR, VL_DSCL" in texto
    assert "DB2MST.TAB_DEPE_CFMD_BCRO (2 colunas): CD_PRF_DEPE, NM_DEPE" in texto
    assert "DB2MST.PTAT: não está no catálogo" in texto
    assert "caso 1: sistema condutor COP" in texto
    assert "prefixos na cédula: CD_PRF_OGNL_CDU 2209, CD_PRF_ATU_CDU 2209, CD_PRF_OUTRO 9999" in texto
    assert "    2209: Correntina" in texto
    assert "no caso, operacao: COP ...9257 (DSCL_OPR.NR_OPR" in texto
    assert "no caso, dependencia: 2209 – Correntina (CDL_RRL.CD_PRF_ATU_CDU" in texto
    assert "4 – Desclassificação acatada" in texto
    assert "200909257" not in texto


def test_relatorio_mostra_a_uf_da_dependencia():
    from testes.test_envio import _quadros as quadros_do_envio
    quadros = quadros_do_envio()
    quadros["prova_depe"] = pd.DataFrame({
        "PRF": ["2209"], "NM_DEPE": ["CORRENTINA"], "UF": ["BA"],
        "ORIGEM": ["DB2MCI.TAB_DEPENDENCIA.NOM_DEPENDENCIA"],
    })
    texto = pg.montar_relatorio([_caso()], quadros, [], [])
    assert "    2209: Correntina – BA" in texto
    assert "no caso, dependencia: 2209 – Correntina – BA (CDL_RRL.CD_PRF_ATU_CDU" in texto


def test_relatorio_lista_as_copias_da_tabela_de_dependencias():
    from testes.test_envio import _quadros as quadros_do_envio
    quadros = quadros_do_envio()
    largas = [f"COL_{i}" for i in range(50)] + ["CD_PRF_DEPE", "NM_DEPE", "NOM_RDZ_DEPE"]
    quadros["prova_cat_ident"] = pd.DataFrame({
        "TBCREATOR": ["DB2RCO"] * 3 + ["DB2COP"] * len(largas),
        "TBNAME": ["DEPE"] * 3 + ["TB_DEPENDENCIA"] * len(largas),
        "NAME": ["CD_PRF_DEPE", "NM_DEPE", "SG_UF"] + largas,
    })
    texto = pg.montar_relatorio([_caso()], quadros, [], [])
    assert "DB2RCO.DEPE (3 colunas): CD_PRF_DEPE, NM_DEPE, SG_UF" in texto
    assert "DB2COP.TB_DEPENDENCIA (53 colunas): CD_PRF_DEPE, NM_DEPE, NOM_RDZ_DEPE" in texto
    assert "DB2MCI.DEPENDENCIA: não está no catálogo" in texto


def test_etapa_13_tenta_as_cinco_tabelas_e_nao_le_o_mst():
    codigo = (pg.MODELO / "13_identificacao.sas").read_text(encoding="utf-8")
    chamadas = re.findall(r"^\s*%prova_depe_de\((\w+), (\w+)[,)]", codigo, re.M)
    # a do MCI primeiro, so com o nome vigente
    assert "%prova_depe_de(DB2MCI, TAB_DEPENDENCIA, fim=DTA_ENCERRAMENTO, uf=END_SIGL_UF);" in codigo
    assert chamadas == [("DB2MCI", "TAB_DEPENDENCIA"), ("DB2COP", "TB_DEPENDENCIA"), ("DB2MCO", "TB_DEPENDENCIA___B"),
                        ("DB2MCI", "DEPENDENCIA"), ("DB2RCO", "DEPE")]
    verificar_programa(codigo, "identificacao")


# ---- proposta e operação (0.6.9) ----

def test_relatorio_mapeia_proposta_e_operacao_sem_dado_de_cliente():
    from testes.test_envio import _quadros as quadros_do_envio
    quadros = quadros_do_envio()
    unico = pg.digitos(_caso()["NR_UNCO_OPR"])
    operacao = pg.digitos(quadros["prova_dscl"].iloc[0]["NR_OPR"])
    quadros["prova_cat_prop"] = pd.DataFrame({
        "TBCREATOR": ["DB2COP"] * 4, "TBNAME": ["TCOP183", "TCOP183", "TCOP100", "TCOP100"],
        "NAME": ["NRO_PROP", "NR_UNCO_OPR", "NRO_OPER", "COD_SITU_OPER"],
    })
    quadros["prova_opr_100"] = pd.DataFrame({
        "ACHADA_POR": ["OPERACAO"], "CHAVE_COL": ["NRO_OPER"],
        "NRO_OPER": [float(operacao)], "NR_UNCO_OPR": [unico], "COD_SITU_OPER": [3.0],
    })
    quadros["prova_prop_sem_unico"] = pd.DataFrame({
        "TOTAL": [1234567.0], "SEM_UNICO": [890.0],
        "ULTIMA_PROP": [pd.Timestamp("2026-12-22")], "ULTIMA_SEM_UNICO": [24461.0],
    })
    texto = pg.montar_relatorio([_caso()], quadros, [], [])
    assert "PROPOSTA E OPERAÇÃO (etapa 14)" in texto
    assert "DB2COP.TCOP183 (2 colunas): NRO_PROP, NR_UNCO_OPR" in texto
    assert "DB2COP.TCOP406P: não está no catálogo" in texto
    assert "1.234.567 linhas, 890 sem número único; última proposta 22/12/2026" in texto
    assert "última sem número único 21/12/2026" in texto
    assert "TCOP183: nada achado" in texto
    assert "TCOP100 pela NRO_OPER (operacao): 1 linha(s); unico em NR_UNCO_OPR" in texto
    assert "COD_SITU_OPER=3" in texto
    assert unico not in texto and operacao not in texto


def test_etapa_14_poe_espaco_no_apelido_da_coluna_longa():
    """0.6.9: cats() colou o "as" no nome e o DB2 devolveu ASNRO_UNIC_OPR."""
    codigo = (pg.MODELO / "14_proposta.sas").read_text(encoding="utf-8")
    assert 'catx(" ", cats("DIGITS(T.", NAME, ")"), "as", NAME)' in codigo
    assert 'cats("DIGITS(T.", NAME, ") as ", NAME)' not in codigo
