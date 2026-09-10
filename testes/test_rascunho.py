"""
Testes da criacao de modelo pela tela.

O que precisa ser garantido aqui nao e que a tela funcione - e que o
modelo GERADO seja indistinguivel de um escrito a mao para quem vai
executa-lo. Se a volta completa (montar, publicar, carregar, validar
parametros) nao fechar, o modelo criado na tela vira uma pasta que so a
tela entende, e o executor recusa na hora errada: depois que alguem
esperou a sessao SAS subir.
"""

from __future__ import annotations

from datetime import date
import pytest

from nucleo import modelo as mod
from nucleo import parametros as par
from nucleo import rascunho as rsc
from nucleo.consulta import Filtro
from nucleo.juncao import Ligacao


@pytest.fixture
def simples() -> rsc.Rascunho:
    """Uma tabela, um filtro fixo."""
    r = rsc.Rascunho()
    alias = r.acrescentar("DB2COP", "TCOP142", ["NRO_PROP", "COD_BEM"])
    r.filtros = [Filtro("COD_BEM", "texto", "igual a", "X", alias=alias)]
    return r


@pytest.fixture
def com_parametro() -> rsc.Rascunho:
    """Uma lista promovida a parametro - o caso que torna o modelo util."""
    r = rsc.Rascunho()
    alias = r.acrescentar("DB2COP", "TCOP142", ["NRO_PROP"])
    r.filtros = [
        Filtro("NRO_PROP", "numero", "esta na lista", None, alias=alias, parametro="propostas")
    ]
    return r


# ============================================================
# MONTAGEM
# ============================================================

def test_alias_nao_se_repete_apos_remocao():
    """
    t2 removido nao pode fazer a proxima tabela virar t2 de novo.

    Se virasse, um filtro que ainda referenciasse t2 - de outra remocao
    parcial, de um YAML antigo - passaria a apontar para a tabela errada,
    e a consulta rodaria dando resultado errado sem erro nenhum.
    """
    r = rsc.Rascunho()
    r.acrescentar("DB2COP", "A")
    b = r.acrescentar("DB2COP", "B")
    r.remover(b)

    assert r.acrescentar("DB2COP", "C") == "t3"


def test_remover_tabela_leva_ligacoes_e_filtros_dela():
    r = rsc.Rascunho()
    a = r.acrescentar("DB2COP", "A", ["K"])
    b = r.acrescentar("DB2MCI", "B", ["K"])
    r.ligacoes = [Ligacao(a, b, [("K", "K")])]
    r.filtros = [Filtro("K", "texto", "igual a", "x", alias=b)]

    r.remover(b)

    assert r.ligacoes == []
    assert r.filtros == []


def test_libref_invalido_e_recusado_na_entrada():
    """A defesa contra injecao vale na porta, nao so na hora de montar."""
    with pytest.raises(Exception):
        rsc.Rascunho().acrescentar("DB2COP; drop", "A")


# ============================================================
# GERACAO
# ============================================================

def test_filtro_fixo_entra_no_sql(simples):
    assert "T1.COD_BEM = 'X'" in simples.sql()


def test_filtro_parametrizado_vira_subconsulta(com_parametro):
    """
    Lista promovida nao vira IN com os itens no codigo: vira subconsulta
    contra o dataset que parametros.py cria. E o que permite 5000 itens.
    """
    sql = com_parametro.sql()

    assert "in (select NRO_PROP from WORK.p_propostas)" in sql
    assert "5000" not in sql


def test_filtro_parametrizado_sem_valor_nao_e_descartado():
    """
    O defeito mais facil de cometer aqui: montar_where descarta filtro sem
    valor, e um filtro promovido nao tem valor no momento da publicacao.
    Descartado, o modelo sairia sem a condicao, e sem aviso.
    """
    r = rsc.Rascunho()
    alias = r.acrescentar("DB2COP", "A", ["UF"])
    r.filtros = [Filtro("UF", "texto", "igual a", None, alias=alias, parametro="uf")]

    assert "T1.UF = &uf" in r.sql()


def test_entre_declara_dois_parametros():
    r = rsc.Rascunho()
    alias = r.acrescentar("DB2COP", "A", ["DT"])
    r.filtros = [
        Filtro("DT", "data", "entre", None, None, alias=alias, parametro="periodo")
    ]

    ids = [p["id"] for p in r.parametros()]

    assert ids == ["periodo", "periodo_final"]
    assert "between &periodo and &periodo_final" in r.sql()


def test_lista_declara_a_coluna_do_dataset(com_parametro):
    """
    A subconsulta le a coluna pelo nome, entao o dataset de parametro tem
    de ter esse mesmo nome - senao o SAS falha so na execucao.
    """
    declarado = com_parametro.parametros()[0]

    assert declarado["coluna_planilha"] == "NRO_PROP"
    assert declarado["tipo"] == "lista_inteiros"


# ============================================================
# CONFERENCIA
# ============================================================

def test_rascunho_vazio_nao_publica(tmp_path):
    with pytest.raises(rsc.RascunhoInvalido):
        rsc.publicar(rsc.Rascunho(), "vazio", "Vazio", diretorio=tmp_path)


def test_dois_filtros_com_o_mesmo_parametro_sao_recusados():
    """Um sobrescreveria o outro na execucao, em silencio."""
    r = rsc.Rascunho()
    alias = r.acrescentar("DB2COP", "A", ["UF", "MUN"])
    r.filtros = [
        Filtro("UF", "texto", "igual a", None, alias=alias, parametro="lugar"),
        Filtro("MUN", "texto", "igual a", None, alias=alias, parametro="lugar"),
    ]

    assert any("mesmo nome de parametro" in p for p in r.conferir())


def test_conferir_devolve_todos_os_problemas_de_uma_vez():
    r = rsc.Rascunho()
    alias = r.acrescentar("DB2COP", "A", ["UF"])
    r.filtros = [Filtro("UF", "texto", "igual a", None, alias=alias, parametro="Nao Vale")]

    assert len(r.conferir()) >= 1


def test_id_de_modelo_invalido_e_recusado(simples, tmp_path):
    with pytest.raises(rsc.RascunhoInvalido, match="Id invalido"):
        rsc.publicar(simples, "Meu Modelo", "x", diretorio=tmp_path)


def test_nao_sobrescreve_modelo_existente_sem_ordem(simples, tmp_path):
    rsc.publicar(simples, "meu_modelo", "Meu modelo", diretorio=tmp_path)

    with pytest.raises(rsc.RascunhoInvalido, match="Ja existe"):
        rsc.publicar(simples, "meu_modelo", "Meu modelo", diretorio=tmp_path)

    rsc.publicar(simples, "meu_modelo", "Meu modelo", diretorio=tmp_path, sobrescrever=True)


# ============================================================
# A VOLTA COMPLETA
# ============================================================

def test_modelo_publicado_carrega_como_qualquer_outro(com_parametro, tmp_path):
    """
    O criterio de aceite desta funcionalidade inteira: o que a tela grava,
    modelo.py carrega e valida sem saber que veio de tela.
    """
    alvo = rsc.publicar(
        com_parametro, "teste_volta", "Teste da volta", diretorio=tmp_path, usuario="u"
    )

    carregado = mod.carregar(alvo)

    assert carregado.origem == "tela"
    assert [p.id for p in carregado.parametros] == ["propostas"]
    assert carregado.etapas[0].programa == rsc.PROGRAMA
    assert carregado.saidas[0].dataset == rsc.DATASET


def test_parametros_do_modelo_publicado_se_materializam(com_parametro, tmp_path):
    """
    Nao basta carregar: o valor que o formulario entrega precisa virar o
    dataset que a subconsulta gerada procura, com o nome que ela usa.
    """
    alvo = rsc.publicar(com_parametro, "teste_par", "Teste", diretorio=tmp_path)
    carregado = mod.carregar(alvo)

    preparado = par.validar(carregado, {"propostas": "1, 2, 3"})

    assert "p_propostas" in preparado.datasets
    assert list(preparado.datasets["p_propostas"].columns) == ["NRO_PROP"]
    assert len(preparado.datasets["p_propostas"]) == 3


def test_montagem_sobrevive_a_ida_e_volta_pelo_yaml(tmp_path):
    """Reabrir para editar exige que nada da montagem se perca no disco."""
    r = rsc.Rascunho()
    a = r.acrescentar("DB2COP", "A", ["K", "DT"])
    b = r.acrescentar("DB2MCI", "B", ["K"])
    r.ligacoes = [Ligacao(a, b, [("K", "K")], "todas da esquerda")]
    r.filtros = [
        Filtro("DT", "data", "a partir de", date(2026, 1, 31), alias=a),
        Filtro("K", "texto", "esta na lista", None, alias=b, parametro="chaves"),
    ]

    alvo = rsc.publicar(r, "ida_volta", "Ida e volta", diretorio=tmp_path)
    reaberto = rsc.de_dicionario(mod.carregar(alvo).consulta)

    assert reaberto.sql() == r.sql()


def test_sas_gerado_nao_dispara_a_defesa_do_executor(simples, tmp_path):
    """
    O programa gerado passa pela mesma verificacao dos escritos a mao.
    """
    from nucleo.executor import verificar_programa

    alvo = rsc.publicar(simples, "teste_defesa", "Teste", diretorio=tmp_path)
    verificar_programa((alvo / rsc.PROGRAMA).read_text(encoding="utf-8"), "consulta")


# ============================================================
# EDICAO MANUAL
# ============================================================

def test_sas_intocado_nao_conta_como_descolado(simples, tmp_path):
    alvo = rsc.publicar(simples, "intocado", "Intocado", diretorio=tmp_path)

    assert not rsc.descolou(mod.carregar(alvo))


def test_sas_editado_a_mao_e_detectado(simples, tmp_path):
    """
    Editar o gerado e legitimo. Perder essa edicao em silencio, ao salvar
    de novo pela tela, nao seria.
    """
    alvo = rsc.publicar(simples, "editado", "Editado", diretorio=tmp_path)
    programa = alvo / rsc.PROGRAMA
    programa.write_text(programa.read_text(encoding="utf-8") + "\n/* ajuste */\n", encoding="utf-8")

    assert rsc.descolou(mod.carregar(alvo))


def test_modelo_escrito_a_mao_nunca_descola():
    """Ele nao tem impressao registrada porque nunca foi gerado."""
    escrito = mod.carregar(mod.DIRETORIO_MODELOS / "audit_captura")

    assert escrito.origem == "escrito"
    assert not rsc.descolou(escrito)


# ============================================================
# EXCLUSAO
# ============================================================

def test_excluir_apaga_modelo_de_tela(simples, tmp_path):
    alvo = rsc.publicar(simples, "descartavel", "Descartavel", diretorio=tmp_path)

    rsc.excluir(mod.carregar(alvo))

    assert not alvo.exists()


def test_excluir_recusa_modelo_escrito_a_mao():
    """
    Um clique nao pode apagar seis etapas, contagens de referencia e o
    historico de conversao que ninguem sabe reproduzir.
    """
    escrito = mod.carregar(mod.DIRETORIO_MODELOS / "audit_captura")

    with pytest.raises(rsc.RascunhoInvalido, match="escrito a mao"):
        rsc.excluir(escrito)

    assert escrito.diretorio.exists()


# ============================================================
# AMOSTRA
# ============================================================

class _SasFalso:
    """
    Registra o que foi submetido e devolve um resultado fixo.

    Uma sessao SAS de verdade exigiria VPN, credencial e um servidor no
    ar; o que precisa ser testado aqui e o SQL que sai daqui e o que a
    funcao faz com o log que volta - nada disso depende do SAS.
    """

    def __init__(self, log: str = "NOTE: ok"):
        self.log = log
        self.submetido = ""

    def submit(self, codigo, results="TEXT"):
        self.submetido = codigo
        return {"LOG": self.log}

    def sasdata2dataframe(self, table, libref):
        import pandas as pd

        return pd.DataFrame({"COD": [1, 2]})


def test_amostra_limita_no_sas(simples):
    sas = _SasFalso()
    rsc.amostrar(sas, simples, limite=100)

    assert sas.submetido.startswith("proc sql outobs=100 nowarn;")


def test_amostra_de_tudo_nao_limita(simples):
    sas = _SasFalso()
    rsc.amostrar(sas, simples, limite=None)

    assert sas.submetido.startswith("proc sql;")


def test_amostra_deixa_de_fora_os_filtros_ajustaveis(com_parametro):
    """
    O valor deles so existe na execucao. Referenciar a macro agora daria
    erro de variavel nao resolvida, e inventar um valor mostraria um
    resultado que nao corresponde a nada.
    """
    sas = _SasFalso()
    _, ignorados = rsc.amostrar(sas, com_parametro)

    assert ignorados == ["NRO_PROP"]
    assert "p_propostas" not in sas.submetido
    assert "where" not in sas.submetido.lower()


def test_amostra_com_filtro_fixo_mantem_o_filtro(simples):
    sas = _SasFalso()
    rsc.amostrar(sas, simples)

    assert "T1.COD_BEM = 'X'" in sas.submetido


def test_amostra_transforma_erro_do_log_em_mensagem(simples):
    """Sem isso, a tela mostraria um DataFrame vazio como se fosse resposta."""
    sas = _SasFalso(log="ERROR: Table DB2COP.TCOP142 does not exist.\nNOTE: fim")

    with pytest.raises(rsc.RascunhoInvalido, match="does not exist"):
        rsc.amostrar(sas, simples)
