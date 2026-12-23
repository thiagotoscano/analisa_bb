"""
Testes do contrato de modelo, dos parametros e das defesas do executor.

O foco esta em tres coisas que, se quebrarem, produzem resultado errado
em silencio: a ordem das etapas, a conversao dos parametros e a recusa
de comandos destrutivos.
"""

from __future__ import annotations

import re
import textwrap
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from nucleo import executor
from nucleo import modelo as mod
from nucleo import parametros as par
from nucleo.executor import ExecucaoInterrompida, verificar_programa
from nucleo.modelo import Etapa, ModeloInvalido


RAIZ = Path(__file__).resolve().parent.parent
AUDIT = RAIZ / "modelos" / "audit_captura"


# ============================================================
# ORDEM DAS ETAPAS
# ============================================================

def test_ordem_respeita_dependencias():
    etapas = (
        Etapa("c", "c.sas", depende=("b",)),
        Etapa("a", "a.sas"),
        Etapa("b", "b.sas", depende=("a",)),
    )

    assert [e.id for e in mod.ordenar(etapas)] == ["a", "b", "c"]


def test_ordem_e_estavel_entre_execucoes():
    """Duas etapas sem dependencia entre si mantem a ordem do YAML."""
    etapas = (
        Etapa("base", "b.sas"),
        Etapa("x", "x.sas", depende=("base",)),
        Etapa("y", "y.sas", depende=("base",)),
    )

    primeira = [e.id for e in mod.ordenar(etapas)]

    assert primeira == [e.id for e in mod.ordenar(etapas)]
    assert primeira == ["base", "x", "y"]


def test_ciclo_e_recusado():
    etapas = (
        Etapa("a", "a.sas", depende=("b",)),
        Etapa("b", "b.sas", depende=("a",)),
    )

    with pytest.raises(ModeloInvalido, match="circular"):
        mod.ordenar(etapas)


def test_dependencia_inexistente_e_recusada(tmp_path):
    _escrever_modelo(
        tmp_path,
        """
        id: x
        nome: X
        etapas:
          - {id: a, programa: a.sas, depende: [nao_existe]}
        """,
    )

    with pytest.raises(ModeloInvalido, match="etapa inexistente"):
        mod.carregar(tmp_path)


def test_programa_ausente_e_recusado(tmp_path):
    arquivo = tmp_path / "modelo.yaml"
    arquivo.write_text(
        textwrap.dedent(
            """
            id: x
            nome: X
            etapas:
              - {id: a, programa: sumiu.sas}
            """
        ),
        encoding="utf-8",
    )

    with pytest.raises(ModeloInvalido, match="nao encontrado"):
        mod.carregar(tmp_path)


def _escrever_modelo(pasta: Path, yaml_texto: str) -> None:
    (pasta / "modelo.yaml").write_text(textwrap.dedent(yaml_texto), encoding="utf-8")
    (pasta / "a.sas").write_text("proc sql; quit;", encoding="utf-8")


# ============================================================
# O MODELO AUDIT
# ============================================================

def test_audit_carrega_e_valida():
    modelo = mod.carregar(AUDIT)

    assert modelo.id == "audit_captura"
    assert len(modelo.etapas) == 7
    assert len(modelo.saidas) == 6


def test_audit_roda_a_base_antes_de_tudo_que_depende_dela():
    modelo = mod.carregar(AUDIT)
    ordem = [e.id for e in mod.ordenar(modelo.etapas)]

    assert ordem.index("dimensoes") < ordem.index("base")

    for dependente in ("imovel_car", "itens", "glebas"):
        assert ordem.index("base") < ordem.index(dependente)

    assert ordem.index("itens") < ordem.index("atni")
    assert ordem.index("glebas") < ordem.index("glebas_oracle")


def test_audit_declara_as_contagens_de_referencia():
    """Sem referencia nao ha como aceitar a conversao."""
    modelo = mod.carregar(AUDIT)

    assert modelo.referencia == {
        "audit_itens": 24,
        "audit_dados_atni": 1,
        "audit_imovel_car": 42,
        "audit_glebas": 56,
        "audit_glebas_controle": 54,
    }


def test_audit_le_as_tabelas_grandes_so_nas_chaves_da_lista():
    """
    No .egp, juntar a WORK com TCOP117, CLIENTE, CTR_OPR e END_CLI pela
    library trazia a tabela inteira do DB2: 2 h 29 min para 24 operacoes.
    Na 2.0.0 elas so aparecem dentro de SQL direto com a lista no IN.
    """
    modelo = mod.carregar(AUDIT)
    codigo = "\n".join(modelo.sas_da_etapa(e) for e in modelo.etapas)

    for tabela in ("DB2COP.TCOP117", "DB2COP.TCOP142", "DB2MCI.CLIENTE", "DB2OPR.CTR_OPR",
                   "DB2MCI.END_CLI", "DB2GST.EXEC", "DB2MCI.IMOVEL_RURAL", "DB2MCI.BEM",
                   "DB2COP.LCZC_GEO_EPRD_OBJ"):
        assert not re.search(rf"(?i)\bjoin\s+{re.escape(tabela)}\b", codigo), tabela
        assert re.search(rf"(?i)from\s+{re.escape(tabela)}\b[^;]*?in \(&audit_lista\)", codigo, re.S), tabela


def test_audit_sem_senha_no_programa():
    modelo = mod.carregar(AUDIT)
    for e in modelo.etapas:
        assert not re.search(r"(?i)password\s*=|%let\s+\w*senha\w*\s*=", modelo.sas_da_etapa(e)), e.id


def test_sql_original_do_egp_sem_senha_nem_caminho_pessoal():
    texto = (AUDIT / "original" / "egp_atualizado.sas").read_text(encoding="utf-8")
    assert "Query Builder 13" in texto and "GerarGlebas" in texto
    assert not re.search(r"(?i)onedrive|users\\|_CLIENTPROJECT", texto)
    # o programa de libnames pessoal (senhas de Postgres, ticket do Hive) ficou de fora
    assert not re.search(r"(?i)postgres|tickets_m7|LIBNAME\s+BACKUP", texto)
    for achado in re.finditer(r"(?i)(senha_oracle\s*=|password\s*=)\s*(\S+)", texto):
        assert achado.group(2).startswith("***"), achado.group(0)


def test_audit_avisa_que_ainda_nao_foi_validado():
    modelo = mod.carregar(AUDIT)
    assert modelo.avisos


def test_etapas_do_audit_passam_na_verificacao_de_seguranca():
    modelo = mod.carregar(AUDIT)

    for etapa in modelo.etapas:
        verificar_programa(modelo.sas_da_etapa(etapa), etapa.id)


def test_base_do_audit_usa_o_dataset_de_parametro():
    """O filtro precisa vir do join, nunca de uma macro variavel com a lista."""
    modelo = mod.carregar(AUDIT)
    base = next(e for e in modelo.etapas if e.id == "base")
    codigo = modelo.sas_da_etapa(base)

    assert "WORK.p_operacoes" in codigo
    assert "&operacoes" not in codigo


# ============================================================
# PARAMETROS
# ============================================================

@pytest.fixture
def audit():
    return mod.carregar(AUDIT)


def test_lista_vira_dataset_e_nao_macro(audit):
    preparado = par.validar(audit, {"operacoes": "1, 2, 3"})

    assert "p_operacoes" in preparado.datasets
    assert "operacoes" not in preparado.macros
    assert list(preparado.datasets["p_operacoes"]["NR_UNCO_OPR"]) == ["1", "2", "3"]


def test_chave_de_17_digitos_sobrevive_intacta(audit):
    """
    NR_UNCO_OPR e char(17) no SAS, medido em diagnostico/tipos_chaves.py.
    Como inteiro, 20230817336821349 viraria ...348: 17 digitos passam de
    2^53, o limite de inteiro exato no numerico de 8 bytes.
    """
    chave = "20230817336821349"

    preparado = par.validar(audit, {"operacoes": chave})
    guardado = preparado.datasets["p_operacoes"]["NR_UNCO_OPR"].iloc[0]

    assert guardado == chave
    assert isinstance(guardado, str)
    assert int(float(chave)) != int(chave)   # confirma que a perda existiria


def test_lista_remove_duplicatas_preservando_ordem(audit):
    preparado = par.validar(audit, {"operacoes": "5, 3, 5, 1, 3"})

    assert list(preparado.datasets["p_operacoes"]["NR_UNCO_OPR"]) == ["5", "3", "1"]


def test_lista_aceita_quebra_de_linha_e_ponto_e_virgula(audit):
    preparado = par.validar(audit, {"operacoes": "1\n2;3"})

    assert len(preparado.datasets["p_operacoes"]) == 3


def test_parametro_obrigatorio_ausente_e_recusado(audit):
    with pytest.raises(par.ParametroInvalido, match="obrigatorio"):
        par.validar(audit, {"operacoes": ""})


def test_parametro_opcional_ausente_e_omitido(audit):
    preparado = par.validar(audit, {"operacoes": "1", "propostas": ""})

    assert "p_propostas" not in preparado.datasets


def test_item_nao_numerico_e_recusado_em_lista_de_inteiros(audit):
    """propostas e lista_inteiros porque NRO_PROP e num 8."""
    with pytest.raises(par.ParametroInvalido, match="item 2"):
        par.validar(audit, {"operacoes": "1", "propostas": "1, abc, 3"})


def test_injecao_na_lista_vira_dado_e_nao_codigo(audit):
    """
    operacoes e lista_texto, entao nenhuma conversao recusa o valor - e nao
    precisa recusar. O item vira celula de um dataset carregado por
    dataframe2sasdata, nunca texto concatenado dentro de um PROC SQL, entao
    nao existe caminho de injecao. O pior caso e nao casar nenhuma linha.
    """
    ataque = "1) or 1=1 --"

    preparado = par.validar(audit, {"operacoes": ataque})
    guardado = preparado.datasets["p_operacoes"]["NR_UNCO_OPR"].iloc[0]

    assert guardado == ataque          # preservado como dado, verbatim
    assert "1=1" not in preparado.resumo()


def test_ponto_e_virgula_e_separador_de_lista(audit):
    """
    Consequencia de aceitar ; como separador: um valor que o contenha e
    fatiado. Aceitavel para listas de codigo, e vale estar coberto para nao
    virar surpresa em um parametro de texto livre no futuro.
    """
    preparado = par.validar(audit, {"operacoes": "10; 20; 30"})

    assert list(preparado.datasets["p_operacoes"]["NR_UNCO_OPR"]) == ["10", "20", "30"]


def test_acima_do_limite_declarado_e_recusado(audit):
    with pytest.raises(par.ParametroInvalido, match="acima do limite"):
        par.validar(audit, {"operacoes": ",".join(str(i) for i in range(6000))})


def test_resumo_nao_expoe_valores_de_lista(audit):
    """O resumo vai para o historico de auditoria; so contagem, nao conteudo."""
    preparado = par.validar(audit, {"operacoes": "111222333, 444555666"})
    resumo = preparado.resumo()

    assert "2 itens" in resumo
    assert "111222333" not in resumo


def test_planilha_real_do_projeto(audit):
    """A planilha que hoje alimenta o Enterprise Guide precisa ser aceita."""
    caminho = (
        RAIZ / "PROJETOS_SAS" / "Projeto SAS para laudos Audit" / "NR_UNCO_OPR.xlsx"
    )

    if not caminho.exists():
        pytest.skip("planilha de referencia nao esta neste checkout")

    itens = par.ler_planilha(caminho, "NR_UNCO_OPR")

    assert itens
    assert all(item.isdigit() for item in itens)


def test_planilha_de_uma_coluna_e_aceita_com_cabecalho_diferente(tmp_path):
    arquivo = tmp_path / "lista.xlsx"
    pd.DataFrame({"outro_nome": [10, 20]}).to_excel(arquivo, index=False)

    assert par.ler_planilha(arquivo, "NR_UNCO_OPR") == ["10", "20"]


def test_planilha_sem_a_coluna_pedida_diz_quais_existem(tmp_path):
    arquivo = tmp_path / "lista.xlsx"
    pd.DataFrame({"a": [1], "b": [2]}).to_excel(arquivo, index=False)

    with pytest.raises(par.ParametroInvalido, match="a, b"):
        par.ler_planilha(arquivo, "NR_UNCO_OPR")


def test_data_escalar_vira_literal_sas():
    modelo = mod.carregar(AUDIT)
    parametro = mod.Parametro(id="corte", titulo="Corte", tipo="data")
    com_data = mod.Modelo(
        id=modelo.id,
        nome=modelo.nome,
        versao=modelo.versao,
        servidor=modelo.servidor,
        descricao="",
        diretorio=modelo.diretorio,
        parametros=(parametro,),
        etapas=modelo.etapas,
    )

    preparado = par.validar(com_data, {"corte": date(2026, 3, 9)})

    assert preparado.macros["corte"] == "'09MAR2026'd"


# ============================================================
# DEFESAS DO EXECUTOR
# ============================================================

@pytest.mark.parametrize(
    "codigo, esperado",
    [
        ("proc datasets lib=RESULTS; delete tudo; run;", "PROC DATASETS"),
        ("proc sql; drop table DB2COP.TCOP142; quit;", "DROP TABLE"),
        ("proc sql; delete from RESULTS.X; quit;", "DELETE FROM"),
        ('x "rm -rf /dados";', "sistema operacional"),
        ("systask command 'algo';", "SYSTASK"),
        ("filename f pipe 'ls';", "FILENAME PIPE"),
    ],
)
def test_comando_destrutivo_e_recusado(codigo, esperado):
    with pytest.raises(ExecucaoInterrompida, match=esperado):
        verificar_programa(codigo, "etapa_x")


def test_consulta_normal_passa():
    verificar_programa(
        "proc sql; create table work.x as select * from DB2COP.TCOP142; quit;",
        "etapa_x",
    )


def test_dataset_da_etapa_pega_o_ultimo_create_table():
    """O executor conta as linhas do resultado da etapa, que e o ultimo."""
    codigo = """
        proc sql;
            create table work.intermediario as select 1 as a;
            create table work.audit_itens as select * from work.intermediario;
        quit;
    """

    achado = executor._dataset_da_etapa(Etapa("x", "x.sas"), codigo)

    assert achado == "audit_itens"


def test_nenhum_modelo_publicado_escreve_ERROR_no_fonte():
    """
    O SAS ecoa o fonte submetido dentro do log, e o executor decide que a
    etapa falhou quando acha essa palavra seguida de dois pontos no log.
    Um programa que a escreva por extenso - num PUT de validacao, num
    comentario, num rotulo - reprova toda execucao, inclusive as validas,
    e com uma mensagem que nao explica nada, porque nenhuma linha do log
    comeca com ela.

    Aconteceu no modelo consulta_car. A defesa e escrever a palavra
    partida em dois literais: o eco nao dispara, e o PUT concatena na hora.
    """
    marca = "ERR" + "OR:"
    culpados = []

    for modelo in mod.listar():
        for etapa in modelo.etapas:
            if marca in modelo.sas_da_etapa(etapa).upper():
                culpados.append(f"{modelo.id}/{etapa.programa}")

    assert not culpados, (
        "escrevem a palavra por extenso e reprovariam a propria execucao: "
        + ", ".join(culpados)
    )


# ============================================================
# A TRAVA MIRA O ESCOPO, NAO O COMANDO
# ============================================================

@pytest.mark.parametrize(
    "codigo,oque",
    [
        ("proc datasets library=work nolist; delete lote_atual; quit;", "limpeza de WORK"),
        ("proc datasets lib=WORK nolist; modify glebas; format wkt $32767.; run;", "modify em WORK"),
        ("proc datasets nolist; delete x; quit;", "sem library, que e WORK"),
        ("proc sql; delete from work.lixo where x=1; quit;", "delete em WORK"),
        ("proc sql; drop table work.tmp; quit;", "drop em WORK"),
    ],
)
def test_limpeza_de_work_e_permitida(codigo, oque):
    """
    Apagar tabela temporaria em WORK e trabalho normal de um programa que
    processa em lotes - o Baixar Glebas faz isso entre um lote e o
    seguinte, e estava sendo recusado. WORK morre com a sessao e pertence
    a quem executa; nao ha o que proteger la.
    """
    verificar_programa(codigo, "etapa_x")


@pytest.mark.parametrize(
    "codigo,esperado",
    [
        ("proc datasets library=DB2COP nolist; delete tcop142; quit;", "PROC DATASETS"),
        ("proc sql; delete from DB2COP.TCOP142; quit;", "DELETE FROM"),
        ("proc sql; drop table SIAGRO.DIM_CD_MUN_BC; quit;", "DROP TABLE"),
    ],
)
def test_mexer_em_library_corporativa_continua_barrado(codigo, esperado):
    """A regra afrouxou de escopo, nao de intencao."""
    with pytest.raises(ExecucaoInterrompida, match=esperado):
        verificar_programa(codigo, "etapa_x")
