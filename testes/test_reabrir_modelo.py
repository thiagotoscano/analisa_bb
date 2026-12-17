"""
Reabrir um modelo criado na tela, e comecar outro depois de salvar.

O risco aqui nao e so a excecao: e a tela ficar com um pedaco do modelo
anterior por cima do atual, e alguem publicar uma consulta que nao e nem
uma nem outra.
"""

from __future__ import annotations

import pandas as pd
import pytest

from nucleo import juncao, rascunho
from nucleo import modelo as mod
from nucleo.consulta import Filtro
from testes.test_app_conectado import _botoes
from testes.test_app_conectado import _rodar, catalogo_falso  # noqa: F401


def _publicar(pasta, id_, coluna, valor, ligado=False, tipo="texto"):
    r = rascunho.Rascunho()
    r.acrescentar("DB2COP", "TCOP142", [coluna])

    if ligado:
        r.acrescentar("ORASIG", "CAR_ORG_EXNO", ["CD_CAR"])
        r.ligacoes = [
            juncao.Ligacao("t1", "t2", [("COD_BEM", "CD_CAR")], "todas da esquerda")
        ]

    r.filtros = [Filtro(coluna, tipo, "igual a", valor, alias="t1")]
    return mod.carregar(
        rascunho.publicar(r, id_, f"Nome {id_}", f"Desc {id_}", diretorio=pasta)
    )


@pytest.fixture
def modelos(tmp_path, monkeypatch, catalogo_falso):  # noqa: F811
    lista = [
        _publicar(tmp_path, "modelo_um", "COD_BEM", "AAA", ligado=True),
        _publicar(tmp_path, "modelo_dois", "NRO_PROP", "222", tipo="numero"),
    ]
    monkeypatch.setattr(mod, "listar", lambda *_: lista)
    return lista


def _reabrir(app, id_):
    next(b for b in app.button if b.key == f"abrir_{id_}").click().run()
    assert not app.exception, [str(e.value) for e in app.exception]
    return app


def _consulta(app):
    r = app.session_state["rascunho"]
    return r.para_dicionario()


def test_reabrir_com_um_clique_traz_o_modelo_inteiro(modelos):
    app = _reabrir(_rodar(), "modelo_um")

    assert _consulta(app) == modelos[0].consulta
    assert app.session_state["novo_id"] == "modelo_um"
    assert app.session_state["novo_nome"] == "Nome modelo_um"
    assert app.session_state["nova_desc"] == "Desc modelo_um"


def test_reabrir_outro_nao_herda_nada_do_anterior(modelos):
    app = _reabrir(_rodar(), "modelo_um")
    app.session_state["res_amostra"] = {
        "dados": pd.DataFrame({"a": [1]}), "ignorados": [], "tempo": "1 s",
    }
    app = _reabrir(app, "modelo_dois")

    assert _consulta(app) == modelos[1].consulta
    assert app.session_state["novo_id"] == "modelo_dois"
    assert "res_amostra" not in app.session_state

    assert _consulta(_reabrir(app, "modelo_um")) == modelos[0].consulta


def test_autorizar_substituir_um_nao_autoriza_outro(modelos):
    app = _reabrir(_rodar(), "modelo_um")

    def caixa():
        return next(c for c in app.checkbox if "Substituir" in c.label)

    caixa().check().run()
    assert caixa().value
    app = _reabrir(app, "modelo_dois")
    assert not caixa().value


def test_ligacao_sobrevive_sem_as_colunas_em_cache(modelos):
    """Modelo vindo de outra maquina: aqui ninguem leu as tabelas ainda."""
    from nucleo import cache
    from testes.test_app_conectado import SERVIDOR

    cache.esquecer(SERVIDOR, "colunas", "ORASIG.CAR_ORG_EXNO")
    cache.esquecer(SERVIDOR, "colunas", "DB2COP.TCOP142")
    app = _reabrir(_rodar(), "modelo_um")
    app.run()

    assert _consulta(app) == modelos[0].consulta


def test_modelo_novo_depois_de_salvar_comeca_sem_os_filtros_antigos(
    modelos, monkeypatch, tmp_path
):
    monkeypatch.setattr(rascunho, "publicar", lambda *a, **k: tmp_path)
    app = _reabrir(_rodar(), "modelo_dois")
    _botoes(app, "Salvar modelo")[0].click().run()
    assert not app.exception

    _botoes(app, "Acrescentar ao modelo")[0].click().run()
    assert not app.exception, [str(e.value) for e in app.exception]
    assert len(_consulta(app)["fontes"]) == 1
    assert _consulta(app)["filtros"] == []
