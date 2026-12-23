from datetime import datetime
from types import SimpleNamespace

import pandas as pd

from nucleo import relatorio_execucao as rel
from nucleo.executor import Execucao, ResultadoEtapa

UNICO = "20250000000001626"
CAR = "BA-2903904-0123456789ABCDEF0123456789AB73EB"


def _modelo():
    return SimpleNamespace(
        nome="Captura Audit",
        saidas=[
            SimpleNamespace(rotulo="Itens", dataset="audit_itens"),
            SimpleNamespace(rotulo="Controle", dataset="audit_glebas_controle"),
        ],
        referencia={"audit_itens": 24, "audit_glebas_controle": 19},
    )


def _execucao():
    ex = Execucao("audit_captura", "2.0.0", "u", datetime(2026, 12, 23, 10, 5), "16 operações")
    ex.etapas = [
        ResultadoEtapa("base", "ok", 3.2, 16),
        ResultadoEtapa("glebas_oracle", "ok", 9.9, 19),
    ]
    ex.situacao = "ok"
    ex.saidas = {
        "Itens": pd.DataFrame({"NR_UNCO_OPR": [UNICO] * 19, "CD_REG_CAR": [CAR] * 19,
                               "NM_CLI": ["FULANO DE TAL"] * 19}),
        "Controle": pd.DataFrame({"NR_UTZO_GER": ["123456789"] * 19,
                                  "SITUACAO": ["ENCONTRADA"] * 18 + ["NAO_ENCONTRADA"]}),
    }
    return ex


def test_texto_traz_etapas_saidas_e_referencia():
    texto = rel.texto(_execucao(), _modelo(), "1.8.6")
    assert "EXECUÇÃO DO MODELO audit_captura 2.0.0" in texto
    assert "ANALISA 1.8.6" in texto
    assert "situação ok, 2 etapas, 13.1 s" in texto
    assert "  glebas_oracle · ok · 9.9 s · 19 linhas" in texto
    assert "  Itens: 19 linhas (referência 24, difere)" in texto
    assert "  Controle: 19 linhas (referência 19, confere)" in texto
    assert "    SITUACAO: ENCONTRADA 18, NAO_ENCONTRADA 1" in texto


def test_texto_nao_leva_dado_de_cliente():
    texto = rel.texto(_execucao(), _modelo())
    assert UNICO not in texto
    assert "73EB" not in texto
    assert "FULANO" not in texto
    assert "123456789" not in texto


def test_coluna_de_situacao_com_texto_livre_fica_de_fora():
    ex = _execucao()
    ex.saidas = {"Itens": pd.DataFrame({"SITUACAO": ["Fulano de Tal", "ENCONTRADA"]})}
    assert "Fulano" not in rel.texto(ex, _modelo())


def test_detalhe_longo_e_cortado():
    ex = _execucao()
    ex.etapas[0].detalhe = "x" * 500
    linha = [l for l in rel.texto(ex, _modelo()).splitlines() if l.startswith("  base")][0]
    assert len(linha) < 220
