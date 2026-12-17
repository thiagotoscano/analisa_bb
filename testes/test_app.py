"""
Teste de fumaca da interface.

Nao valida aparencia. Valida que o script inteiro roda sem excecao no
estado em que o app comeca - desconectado, sem library, sem rascunho.
E o estado que todo mundo ve primeiro, e o unico que nao depende de VPN,
credencial ou sessao SAS, entao e o unico que da para testar aqui.

Existe porque um NameError numa aba nova so aparece quando alguem clica
nela, e a aba pode ser a sexta.
"""

from __future__ import annotations

import pytest

from nucleo import modelo as mod

AppTest = pytest.importorskip(
    "streamlit.testing.v1", reason="streamlit sem AppTest nesta versao"
).AppTest


def _rodar():
    # caminho absoluto: o AppTest resolve caminho relativo contra o arquivo
    # que o chama, que aqui e testes/, nao a raiz
    app = AppTest.from_file(str(mod.RAIZ / "app.py"), default_timeout=60)
    app.run()
    return app


def test_o_app_sobe_sem_excecao():
    app = _rodar()

    assert not app.exception, [str(e) for e in app.exception]


def test_o_app_para_pedindo_conexao():
    """
    Desconectado, o Explorador para no pedido de conexao.

    As abas dele so sao criadas depois do st.stop(), entao nada dentro
    delas roda aqui; quem cobre isso e test_app_conectado.py, com uma
    sessao falsa.
    """
    app = _rodar()

    assert any("Conecte-se" in i.value for i in app.info)
    rotulos = [t.label for t in app.tabs]
    assert rotulos == ["Conexão", "SQL e modelos"]


def test_todo_modelo_publicado_carrega():
    """
    A aba de modelos chama mod.listar(), que valida cada contrato. Um
    modelo quebrado derruba a aba inteira para todos os modelos, entao
    vale conferir separadamente, com a mensagem apontando o culpado.
    """
    for pasta in sorted(mod.DIRETORIO_MODELOS.iterdir()):
        if pasta.is_dir() and (pasta / "modelo.yaml").exists():
            mod.carregar(pasta)


def test_atualizacao_com_o_app_aberto_pede_para_reabrir(monkeypatch):
    from nucleo import versao

    assert not versao.atualizado_com_o_app_aberto()

    monkeypatch.setattr(versao, "_AO_ABRIR", ())
    app = _rodar()

    assert not app.exception
    assert any("Feche a janela preta" in a.value for a in app.warning)
    assert not app.button


def test_o_aviso_vem_antes_de_importar_o_resto_do_nucleo():
    """Com versoes misturadas, sao os outros imports que quebram primeiro."""
    texto = (mod.RAIZ / "app.py").read_text(encoding="utf-8")

    assert texto.index("if atualizado_com_o_app_aberto()") < texto.index("from nucleo import")
