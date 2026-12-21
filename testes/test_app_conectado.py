"""
Teste de fumaca das abas, com uma sessao SAS falsa.

POR QUE ISSO EXISTE

O outro teste de fumaca para no pedido de conexao, porque as abas so
nascem depois do st.stop(). Isso deixava passar uma classe inteira de
defeito: nome usado numa aba e definido mais abaixo no arquivo. O modulo
importa, o pyflakes nao reclama - o nome existe, so que ainda nao existe
NAQUELE momento - e o erro aparece no primeiro clique de quem estava
conectado.

Aconteceu tres vezes. _decorrido definido depois de "with aba_dados:" foi
a ultima.

Aqui a sessao e falsa e o catalogo vem de um cache montado no teste, mas
o script do app roda inteiro, com todas as abas desenhadas - que e o que
faltava.
"""

from __future__ import annotations

import pandas as pd
import pytest

from nucleo import cache
from nucleo import modelo as mod

AppTest = pytest.importorskip(
    "streamlit.testing.v1", reason="streamlit sem AppTest nesta versao"
).AppTest


SERVIDOR = "TESTE_APP"


class _SasFalso:
    """
    Nao faz nada: desenhar a tela nao deve falar com o SAS.

    Se algum caminho de renderizacao chamar submit, o teste quebra aqui -
    e isso e uma descoberta, nao um defeito do teste. Consulta so deve
    sair quando alguem clica.
    """

    def submit(self, codigo, results="TEXT"):
        raise AssertionError(
            "a tela submeteu SAS so para desenhar; deveria esperar um clique"
        )

    def sasdata2dataframe(self, table, libref):
        raise AssertionError("a tela leu dataset so para desenhar")

    def endsas(self):
        pass


@pytest.fixture
def catalogo_falso():
    """Uma library DB2 e uma Oracle, com tabela e colunas em cache."""
    cache.esquecer(SERVIDOR)

    cache.gravar(
        SERVIDOR, "tabelas", "DB2COP",
        pd.DataFrame({"memname": ["TCOP142"], "memtype": ["DATA"]}),
    )
    cache.gravar(
        SERVIDOR, "colunas", "DB2COP.TCOP142",
        pd.DataFrame({
            "varnum": [1, 2], "name": ["NRO_PROP", "COD_BEM"],
            "type": ["num", "char"], "length": [8, 20],
            "format": ["", ""], "label": ["", ""],
        }),
    )
    cache.gravar(
        SERVIDOR, "tabelas", "ORASIG",
        pd.DataFrame({"memname": ["CAR_ORG_EXNO"], "memtype": ["DATA"]}),
    )
    cache.gravar(
        SERVIDOR, "colunas", "ORASIG.CAR_ORG_EXNO",
        pd.DataFrame({
            "varnum": [1], "name": ["CD_CAR"], "type": ["char"],
            "length": [60], "format": ["", ], "label": [""],
        }),
    )
    cache.gravar(
        SERVIDOR, "colunas_oracle", "ORASIG.CAR_ORG_EXNO",
        pd.DataFrame({
            "ordem": [1, 2],
            "name": ["CD_CAR", "OG_CAR"],
            "tipo": ["VARCHAR2(60)", "MDSYS.SDO_GEOMETRY"],
            "nulo": [False, False],
            "no_sas": [True, False],
            "conversao": [
                "",
                "DBMS_LOB.SUBSTR(SDO_UTIL.TO_WKTGEOMETRY(OG_CAR), 32767, 1) AS OG_CAR_WKT",
            ],
            "comentario": ["Codigo do CAR", "Geometria"],
        }),
    )

    yield

    cache.esquecer(SERVIDOR)


def _rodar(libref: str = "DB2COP", tabela: str = "TCOP142"):
    app = AppTest.from_file(str(mod.RAIZ / "app.py"), default_timeout=120)

    app.session_state["sas"] = _SasFalso()
    app.session_state["usuario"] = "teste"
    app.session_state["servidor"] = SERVIDOR
    app.session_state["conjunto"] = "teste"
    app.session_state["relatorio"] = pd.DataFrame(
        [
            {"libref": "DB2COP", "engine": "db2", "situacao": "atribuida", "detalhe": ""},
            {"libref": "ORASIG", "engine": "oracle", "situacao": "atribuida", "detalhe": ""},
        ]
    )
    app.session_state["libref"] = libref
    app.session_state["tabela"] = tabela

    app.run()
    return app


def test_as_abas_desenham_sem_excecao(catalogo_falso):
    app = _rodar()

    assert not app.exception, [str(e) for e in app.exception]


def test_todas_as_abas_esperadas_existem(catalogo_falso):
    rotulos = [t.label for t in _rodar().tabs]

    for esperado in ("Libraries", "Consultar dados", "Criar modelo",
                     "Executar modelo", "Arquivos", "Executar SAS", "Log"):
        assert esperado in rotulos


def test_tabela_oracle_desenha_sem_excecao(catalogo_falso):
    """
    O caminho do pass-through tem tela propria - colunas do catalogo do
    Oracle, consulta, aviso do que nao atravessa - e foi onde apareceu o
    ultimo NameError.
    """
    app = _rodar(libref="ORASIG", tabela="CAR_ORG_EXNO")

    assert not app.exception, [str(e) for e in app.exception]


def test_a_aba_de_criar_modelo_desenha_sem_excecao(catalogo_falso):
    app = _rodar()

    assert not app.exception, [str(e) for e in app.exception]
    assert any("Acrescentar tabela" in str(m.value) for m in app.markdown)


# ============================================================
# FILTROS: ACRESCENTAR E REMOVER
# ============================================================

def _botoes(app, rotulo: str):
    return [b for b in app.button if getattr(b, "label", "") == rotulo]


def test_acrescentar_filtro_cria_uma_linha(catalogo_falso):
    """
    A lista de filtros e a mesma nas tres telas agora, e so uma delas
    sabia remover. Este teste exercita o mecanismo comum pela consulta.
    """
    app = _rodar()
    _botoes(app, "Adicionar filtro")[0].click().run()

    assert not app.exception, [str(e) for e in app.exception]
    assert app.session_state["linhas_fsas_DB2COP_TCOP142"] == ["L1"]


def test_remover_filtro_tira_a_linha(catalogo_falso):
    app = _rodar()
    _botoes(app, "Adicionar filtro")[0].click().run()
    _botoes(app, "Remover")[0].click().run()

    assert not app.exception, [str(e) for e in app.exception]
    assert app.session_state["linhas_fsas_DB2COP_TCOP142"] == []


def test_remover_o_filtro_do_meio_nao_mexe_nos_outros(catalogo_falso):
    """
    O defeito que a chave estavel existe para evitar: com chave posicional,
    remover o do meio faria o de baixo herdar o preenchimento do removido.
    """
    app = _rodar()

    for _ in range(3):
        _botoes(app, "Adicionar filtro")[0].click().run()

    assert app.session_state["linhas_fsas_DB2COP_TCOP142"] == ["L1", "L2", "L3"]

    _botoes(app, "Remover")[1].click().run()

    assert not app.exception, [str(e) for e in app.exception]
    assert app.session_state["linhas_fsas_DB2COP_TCOP142"] == ["L1", "L3"]


# ============================================================
# LIBRARY VAZIA
# ============================================================

def test_library_sem_tabelas_nao_derruba_a_aba(catalogo_falso):
    """
    O KeyError: 'memname' do primeiro uso real. Uma lista de registros
    vazia nao carrega esquema, entao a library sem tabelas voltava do
    cache como um quadro sem colunas - e a aba inteira caia.
    """
    cache.gravar(
        SERVIDOR, "tabelas", "DB2COP",
        pd.DataFrame({"memname": [], "memtype": []}),
    )

    app = _rodar()

    assert not app.exception, [str(e) for e in app.exception]


def test_cache_antigo_sem_esquema_nao_derruba_a_aba(catalogo_falso):
    """
    Cache gravado antes da correcao nao tem a lista de colunas, e nao ha
    como recupera-la. A tela precisa sobreviver a isso tambem - senao a
    correcao so vale para quem apagar o cache a mao.
    """
    import json

    caminho = cache._arquivo(SERVIDOR, "tabelas", "DB2COP")
    caminho.write_text(
        json.dumps({"quando": "2026-09-01T10:00:00", "dados": []}),
        encoding="utf-8",
    )

    app = _rodar()

    assert not app.exception, [str(e) for e in app.exception]


# ============================================================
# HIVE
# ============================================================

def _rodar_hive(com_databases: bool = False):
    app = AppTest.from_file(str(mod.RAIZ / "app.py"), default_timeout=120)

    app.session_state["sas"] = _SasFalso()
    app.session_state["usuario"] = "teste"
    app.session_state["servidor"] = SERVIDOR
    app.session_state["conjunto"] = "teste"
    app.session_state["relatorio"] = pd.DataFrame(
        [{"libref": "HIVEM4E", "engine": "hadoop", "situacao": "atribuida", "detalhe": ""}]
    )
    app.session_state["libref"] = "HIVEM4E"

    if com_databases:
        cache.gravar(
            SERVIDOR, "hive", "HIVEM4E_databases",
            pd.DataFrame({"database_name": ["db2acc", "db2anc", "hive_m4e"]}),
        )

    app.run()
    return app


def test_library_hive_desenha_sem_excecao(catalogo_falso):
    """
    Hive nao cabe no modelo library -> tabela: sao centenas de schemas
    dentro de uma libref so, e o schema que o LIBNAME aponta esta vazio.
    O painel proprio assume a aba.
    """
    app = _rodar_hive()

    assert not app.exception, [str(e) for e in app.exception]


def test_com_schemas_lidos_a_navegacao_aparece(catalogo_falso):
    app = _rodar_hive(com_databases=True)

    assert not app.exception, [str(e) for e in app.exception]

    # o filtro de schema so existe depois dos databases lidos, e a ajuda
    # dele diz quantos sao - e o sinal de que a navegacao foi montada
    assert any("3 schemas" in str(i.help) for i in app.text_input)
    assert any(s.label.startswith("Schema") for s in app.selectbox)


# ============================================================
# TABELA SEM COLUNAS
# ============================================================

def test_colunas_de_cache_antigo_vazio_contam_como_nao_lidas(catalogo_falso):
    """O KeyError: 'name' visto numa tabela da PEC, em outra maquina."""
    import json

    cache._arquivo(SERVIDOR, "colunas", "DB2COP.TCOP142").write_text(
        json.dumps({"quando": "2026-09-01T10:00:00", "dados": []}), encoding="utf-8"
    )
    app = _rodar()

    assert not app.exception, [str(e) for e in app.exception]
    assert _botoes(app, "Ler colunas")


@pytest.mark.parametrize("libref, tabela", [
    ("DB2COP", "TCOP142"), ("ORASIG", "CAR_ORG_EXNO"),
])
def test_tabela_sem_coluna_nenhuma_explica(catalogo_falso, libref, tabela):
    vazio = cache.ler(SERVIDOR, "colunas", f"{libref}.{tabela}").dados.iloc[0:0]
    cache.gravar(SERVIDOR, "colunas", f"{libref}.{tabela}", vazio)
    app = _rodar(libref, tabela)

    assert not app.exception, [str(e) for e in app.exception]
    assert any("nenhuma coluna" in i.value for i in app.info)

    # o SAS falso recusa a leitura: tem de virar mensagem, e nao excecao
    _botoes(app, "Reler colunas")[0].click().run()
    assert not app.exception, [str(e) for e in app.exception]
    assert app.error


def test_execucao_da_prova_oferece_o_caso(catalogo_falso):
    """Etapa 1.1: depois da captura, a tela oferece o arquivo do caso."""
    from datetime import datetime

    from nucleo.executor import Execucao
    from testes.test_envio import OPERACAO, _quadros

    prova = next(m for m in mod.listar() if m.id == "prova_gleba")
    rotulo_de = {s.dataset: s.rotulo for s in prova.saidas}

    app = _rodar()
    seletor = next(s for s in app.selectbox if s.label == "Modelo")
    seletor.set_value(prova)
    app.session_state["execucao"] = Execucao(
        modelo_id=prova.id, modelo_versao=prova.versao, usuario="teste",
        inicio=datetime(2026, 12, 21, 10, 0), parametros="",
        saidas={rotulo_de[n]: d for n, d in _quadros().items()},
        situacao="ok",
    )
    app.run()

    assert not app.exception, [str(e) for e in app.exception]
    assert "Caso para o parecer" in [s.value for s in app.subheader]
    operacao = next(s for s in app.selectbox if s.label == "Operação")
    assert operacao.value == OPERACAO
    assert any("desclassificacao_supervisao" in i.value for i in app.info)
