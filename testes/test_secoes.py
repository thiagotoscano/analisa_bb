"""As tres secoes: navegacao, conexao e o que fica salvo."""

from __future__ import annotations

import re
import sys

import pandas as pd
import pytest
import saspy

from nucleo import acervo_sql, configuracoes, versao
from nucleo import modelo as mod
from testes.test_app_conectado import _rodar as _rodar_conectado
from testes.test_app_conectado import catalogo_falso  # noqa: F401

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


class _Sas:
    def submit(self, codigo, results="TEXT"):
        marcas = re.findall(r"%put (\w+)=(\w+) RC=", codigo)
        return {"LOG": "\n".join(f"{m}={l} RC=0" for m, l in marcas), "LST": ""}

    def sasdata2dataframe(self, table, libref, dsopts=None):
        return pd.DataFrame({"LIBNAME": ["X"], "ENGINE": ["V9"], "PATH": ["/"]})

    def endsas(self):
        pass


def _rodar():
    app = AppTest.from_file(str(mod.RAIZ / "app.py"), default_timeout=120)
    return app.run()


def _campo(app, inicio):
    return next(i for i in app.text_input if (i.key or "").startswith(inicio))


def _entrar(app, usuario="F0000000", senha="sisbb"):
    next(i for i in app.text_input if i.placeholder == "Chave F").input(usuario)
    next(i for i in app.text_input if i.placeholder == "Senha Sisbb").input(senha)
    next(b for b in app.button if b.label == "Conectar").click()
    return app.run()


def test_o_menu_tem_as_tres_secoes_na_ordem():
    app = _rodar()

    assert [b.label for b in app.sidebar.button] == [
        "Configurações", "Conecta Banco de Dados", "Explorador de Dados",
    ]
    assert app.session_state["secao"] == "conecta"


def test_conectar_usa_e_salva_o_que_esta_na_tela(monkeypatch):
    pedidos = []
    monkeypatch.setattr(saspy, "SASsession", lambda **k: pedidos.append(k) or _Sas())

    app = _rodar()
    _campo(app, "cfg_silo_password").input("segredo-silo")
    app = _entrar(app)

    assert not app.exception, [str(e) for e in app.exception]
    assert (pedidos[0]["omruser"], pedidos[0]["omrpw"]) == ("F0000000", "sisbb")
    assert app.session_state["secao"] == "explorador"
    assert "SILO" in set(app.session_state["relatorio"]["libref"])
    assert "EXPORTA" not in set(app.session_state["relatorio"]["libref"])
    assert "sisbb" not in configuracoes.arquivo().read_text(encoding="utf-8")

    if sys.platform == "win32":
        assert configuracoes.carregar().conexoes["silo_password"] == "segredo-silo"


def test_login_que_falha_nao_salva_e_mostra_o_erro(monkeypatch):
    def recusa(**_):
        raise RuntimeError("credencial recusada")

    monkeypatch.setattr(saspy, "SASsession", recusa)
    app = _entrar(_rodar())

    assert any("credencial recusada" in e.value for e in app.error)
    assert not configuracoes.arquivo().exists()


def test_sem_senha_nao_tenta_conectar(monkeypatch):
    monkeypatch.setattr(saspy, "SASsession", lambda **_: pytest.fail("conectou"))
    app = _entrar(_rodar(), senha="")

    assert any("Informe usuário e senha" in e.value for e in app.error)


@pytest.mark.skipif(sys.platform != "win32", reason="DPAPI")
def test_senha_salva_nao_volta_para_a_tela_mas_continua_valendo():
    app = _rodar()
    _campo(app, "cfg_silo_password").input("segredo-silo")
    next(b for b in app.button if b.key == "cfg_salvar").click()
    app.run()

    campo = _campo(app, "cfg_silo_password")
    assert not campo.value
    assert "salva" in campo.placeholder

    # salvar outra coisa, com o campo em branco, preserva a senha
    _campo(app, "cfg_area").input("/dados/minha")
    next(b for b in app.button if b.key == "cfg_salvar").click()
    app.run()
    salvo = configuracoes.carregar()
    assert (salvo.area, salvo.conexoes["silo_password"]) == ("/dados/minha", "segredo-silo")

    next(b for b in app.button if b.key == "cfg_esq_silo_password").click()
    app.run()
    assert not app.exception
    assert not configuracoes.carregar().conexoes.get("silo_password")


def test_trocar_de_secao_preserva_o_explorador(catalogo_falso):  # noqa: F811
    """O Streamlit apaga o estado de campo que deixa de ser desenhado."""
    app = _rodar_conectado()
    next(i for i in app.text_input if i.placeholder == "Filtrar").input("DB2").run()

    for secao in ("configuracoes", "explorador"):
        next(b for b in app.button if b.key == f"nav_{secao}").click().run()

    assert next(i for i in app.text_input if i.placeholder == "Filtrar").value == "DB2"
    assert app.session_state["tabela"] == "TCOP142"


@pytest.mark.parametrize(
    "grupo", ["Conexão ao servidor", "Consultas do Explorador", "Modelos"]
)
def test_o_sql_aparece_sem_conexao(grupo):
    app = _rodar()
    next(r for r in app.radio if r.key == "sql_grupo").set_value(grupo).run()

    assert not app.exception, [str(e) for e in app.exception]
    assert app.code and all(c.value.strip() for c in app.code)


def test_o_acervo_nao_preenche_senha():
    modelo = next(p for p in acervo_sql.conexao() if "opcionais" in p.titulo)

    assert "$oracle_password" in modelo.codigo
    assert all(p.codigo.strip() for p in acervo_sql.conexao() + acervo_sql.consultas())


def test_a_versao_tem_entrada_no_changelog():
    texto = (mod.RAIZ / "CHANGELOG.md").read_text(encoding="utf-8")

    assert re.search(r"^## (\S+)", texto, re.M).group(1) == versao.VERSAO
