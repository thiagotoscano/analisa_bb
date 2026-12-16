"""Historico de consultas: o que entra, o que nao entra, e rodar de novo."""

from __future__ import annotations

import pandas as pd
import pytest

from datetime import date

from nucleo import cache, configuracoes, historico, rascunho
from nucleo import modelo as mod
from testes.test_app_conectado import SERVIDOR, _botoes, _SasFalso
from testes.test_app_conectado import _rodar as _rodar_conectado
from testes.test_app_conectado import catalogo_falso  # noqa: F401


class _Sas(_SasFalso):
    def __init__(self, erro=""):
        self.erro, self.submetidos, self.lidos = erro, [], []

    def submit(self, codigo, results="TEXT"):
        self.submetidos.append(codigo)
        return {"LOG": self.erro, "LST": ""}

    def sasdata2dataframe(self, table, libref, dsopts=None):
        self.lidos.append((libref, table, dsopts))
        return pd.DataFrame({"NRO_PROP": [98765, 2]})


def _nova(**k):
    return historico.Consulta(**{"origem": "SAS", "alvo": "A.B", **k})


def test_a_mais_recente_vem_primeiro_e_o_excesso_sai(monkeypatch):
    monkeypatch.setattr(historico, "MAXIMO", 3)

    for n in range(5):
        historico.registrar(_nova(alvo=f"A.T{n}"))

    assert [c.alvo for c in historico.listar()] == ["A.T4", "A.T3", "A.T2"]


def test_linha_estragada_nao_leva_as_outras():
    historico.registrar(_nova(alvo="A.UM"))
    with historico.arquivo().open("a", encoding="utf-8") as f:
        f.write('{"origem": "SAS", "al\n[]\n{}\n')
    historico.registrar(_nova(alvo="A.DOIS"))

    assert [c.alvo for c in historico.listar()] == ["A.DOIS", "A.UM"]


def test_apagar_um_e_apagar_tudo():
    um, dois = _nova(), _nova()
    historico.registrar(um)
    historico.registrar(dois)
    historico.apagar(um.id)
    assert [c.id for c in historico.listar()] == [dois.id]

    historico.apagar_tudo()
    assert historico.listar() == []


def test_parametros_de_modelo_vao_e_voltam():
    modelo = mod.Modelo(
        "m", "M", "1", "ANL08", "", mod.RAIZ,
        parametros=(
            mod.Parametro("d", "D", "data"),
            mod.Parametro("l", "L", "lista_inteiros"),
            mod.Parametro("t", "T", "texto"),
        ),
    )
    guardado = historico.valores_para_registro(
        modelo, {"d": date(2026, 1, 2), "l": "1\n2", "t": "x"}
    )
    assert guardado == {"d": "2026-01-02", "l": ["1", "2"], "t": "x"}
    assert historico.valores_do_registro(modelo, guardado)["d"] == date(2026, 1, 2)


def test_repetir_oracle_hive_e_amostra():
    sas = _Sas()
    historico.repetir(sas, _nova(origem="Oracle", sql="sql-ora"))
    historico.repetir(sas, _nova(origem="Hive", sql="sql-hive"))
    assert sas.submetidos == ["sql-ora", "sql-hive"]
    assert [l[1] for l in sas.lidos] == ["resultado_oracle", "resultado_hive"]

    r = rascunho.Rascunho()
    r.acrescentar("DB2COP", "TCOP142", ["NRO_PROP"])
    historico.repetir(
        sas, _nova(origem="Amostra", limite=7, repetir={"consulta": r.para_dicionario()})
    )
    assert "TCOP142" in sas.submetidos[-1]


def _app(sas):
    app = _rodar_conectado()
    app.session_state["sas"] = sas
    return app


def test_extrair_registra_sem_os_dados_e_roda_de_novo(catalogo_falso):  # noqa: F811
    sas = _Sas()
    app = _app(sas)
    _botoes(app, "Extrair")[0].click().run()
    assert not app.exception, [str(e) for e in app.exception]

    (feita,) = historico.listar()
    assert (feita.origem, feita.alvo, feita.linhas) == ("SAS", "DB2COP.TCOP142", 2)
    assert (feita.situacao, feita.limite, feita.usuario) == ("ok", 100, "teste")
    assert "98765" not in historico.arquivo().read_text(encoding="utf-8")

    _botoes(app, "Rodar de novo")[0].click().run()
    assert not app.exception, [str(e) for e in app.exception]
    assert sas.lidos[0] == sas.lidos[1]
    assert len(historico.listar()) == 2
    assert app.session_state["hist_escolhida"] == feita.id

    _botoes(app, "Apagar este registro")[0].click().run()
    assert not app.exception, [str(e) for e in app.exception]
    assert feita.id not in [c.id for c in historico.listar()]


def test_consulta_que_falha_tambem_entra(catalogo_falso):  # noqa: F811
    app = _rodar_conectado(libref="ORASIG", tabela="CAR_ORG_EXNO")
    app.session_state["sas"] = _Sas("ERROR: ORACLE fora do ar")
    _botoes(app, "Consultar no Oracle")[0].click().run()

    (feita,) = historico.listar()
    assert (feita.origem, feita.situacao) == ("Oracle", "erro")
    assert "fora do ar" in feita.detalhe
    assert "connect using ORASIG" in feita.sql


def test_consulta_hive_entra(catalogo_falso):  # noqa: F811
    from testes.test_app_conectado import _rodar_hive

    cache.gravar(SERVIDOR, "hive", "HIVEM4E_db2acc", pd.DataFrame({"t": ["tab"]}))
    cache.gravar(
        SERVIDOR, "hive", "HIVEM4E_db2acc_tab",
        pd.DataFrame({"name": ["a"], "tipo": ["int"], "comentario": [""]}),
    )
    app = _rodar_hive(com_databases=True)
    app.session_state["sas"] = _Sas()
    _botoes(app, "Consultar no Hive")[0].click().run()

    assert not app.exception, [str(e) for e in app.exception]
    assert [c.alvo for c in historico.listar()] == ["db2acc.tab"]


def test_modelo_entra_e_roda_de_novo(catalogo_falso, monkeypatch):  # noqa: F811
    from nucleo import executor, parametros

    rodadas = []

    def falso(sas, modelo, preparado, usuario="", progresso=None):
        rodadas.append((modelo.id, preparado.macros))
        from datetime import datetime
        e = executor.Execucao(modelo.id, modelo.versao, usuario, datetime.now(), "")
        e.situacao, e.saidas = "ok", {"Saída": pd.DataFrame({"a": [1]})}
        return e

    monkeypatch.setattr(executor, "executar", falso)
    # parametros obrigatorios variam por modelo; aqui interessa o caminho
    monkeypatch.setattr(
        parametros, "validar",
        lambda m, v: parametros.Materializacao({"x": "1"}, {}),
    )

    app = _app(_Sas())
    _botoes(app, "Executar modelo")[0].click().run()
    assert not app.exception, [str(e) for e in app.exception]
    _botoes(app, "Rodar de novo")[0].click().run()
    assert not app.exception, [str(e) for e in app.exception]

    assert len(rodadas) == 2 and rodadas[0] == rodadas[1]
    assert [c.origem for c in historico.listar()] == ["Modelo", "Modelo"]


def test_falha_ao_gravar_nao_perde_o_resultado(catalogo_falso, monkeypatch):  # noqa: F811
    def cheio(_):
        raise OSError("disco cheio")

    monkeypatch.setattr(historico, "registrar", cheio)
    app = _app(_Sas())
    _botoes(app, "Extrair")[0].click().run()

    assert not app.exception
    assert any("2 registros" in s.value for s in app.success)


def test_fica_junto_das_configuracoes():
    assert historico.arquivo().parent == configuracoes.arquivo().parent
