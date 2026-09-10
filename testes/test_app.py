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
    Desconectado, o app chega ate o pedido de conexao e para.

    E ate onde este teste alcanca, e vale dizer o que fica de fora: as
    abas so sao criadas depois do st.stop(), entao NADA dentro delas roda
    aqui. Um NameError dentro da aba Criar modelo passaria por este teste
    e apareceria no primeiro clique de quem estiver conectado.

    Cobrir isso de verdade exigiria uma sessao SAS falsa, que e trabalho
    maior do que o defeito que evitaria; a logica que da para isolar ja
    esta em testes/test_rascunho.py, sem tela.
    """
    app = _rodar()

    assert any("Conecte-se" in i.value for i in app.info)
    assert app.tabs == []


def test_todo_modelo_publicado_carrega():
    """
    A aba de modelos chama mod.listar(), que valida cada contrato. Um
    modelo quebrado derruba a aba inteira para todos os modelos, entao
    vale conferir separadamente, com a mensagem apontando o culpado.
    """
    for pasta in sorted(mod.DIRETORIO_MODELOS.iterdir()):
        if pasta.is_dir() and (pasta / "modelo.yaml").exists():
            mod.carregar(pasta)
