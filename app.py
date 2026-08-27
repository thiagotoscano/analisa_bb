"""
ANALISA - Explorer do SAS ANL08.

Camada de interface. Toda conversa com o SAS passa por nucleo/; esta
camada so monta tela, coleta entrada e mostra resultado.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pandas as pd
import saspy
import streamlit as st

from nucleo import arquivos, catalogo, libnames
from nucleo.consulta import (
    Filtro,
    FiltroInvalido,
    montar_where,
    operadores_para,
    tipo_da_coluna,
)
from nucleo.catalogo import NomeInvalido


RAIZ = Path(__file__).resolve().parent
CFG = RAIZ / "sas_config.py"

SERVIDOR = "ANL08"
HOST = "sasanlapp8.intranet.bb.com.br"
PORTA = "8591"

LIMITE_AVISO = 200_000


st.set_page_config(page_title="ANALISA - Explorer SAS", page_icon="🌾", layout="wide")


# ============================================================
# SESSAO
# ============================================================

def encerrar() -> None:
    sas = st.session_state.pop("sas", None)

    if sas is not None:
        try:
            sas.endsas()
        except Exception:
            pass

    for chave in ("relatorio", "libraries", "tabelas", "colunas", "usuario", "log", "arquivos"):
        st.session_state.pop(chave, None)


def sessao():
    return st.session_state.get("sas")


# ============================================================
# BARRA LATERAL
# ============================================================

with st.sidebar:
    st.header("Conexão SAS")

    st.caption(f"**{SERVIDOR}** · {HOST}:{PORTA}")

    usuario = st.text_input("Usuário SAS/OMR", value=os.getenv("SAS_USER", ""))
    senha = st.text_input("Senha SAS/OMR", type="password")

    with st.expander("Conexões opcionais"):
        st.caption(
            "As libraries DB2 resolvem credencial pelo AUTHDOMAIN=DB2SAGRO "
            "e não precisam de senha aqui. Preencha apenas o que for usar — "
            "bloco sem senha não é gerado."
        )

        cred = {
            "db2i1481_user": st.text_input("DB2I1481 usuário", value="DB2I1481"),
            "db2i1481_password": st.text_input("DB2I1481 senha", type="password"),
            "exporta_user": st.text_input("EXPORTA usuário", value="leitor"),
            "exporta_password": st.text_input("EXPORTA senha", type="password"),
            "silo_user": st.text_input("SILO usuário", value="leitor"),
            "silo_password": st.text_input("SILO senha", type="password"),
        }

    conectar = st.button("Conectar", type="primary", use_container_width=True)
    desconectar = st.button("Desconectar", use_container_width=True)

    if sessao() is not None:
        st.success(f"Conectado como {st.session_state.get('usuario', '')}")


if desconectar:
    encerrar()
    st.rerun()


if conectar:
    encerrar()

    if not usuario or not senha:
        st.sidebar.error("Informe usuário e senha.")
    else:
        barra = st.progress(0.0, text="Abrindo sessão...")

        try:
            sas = saspy.SASsession(
                cfgname=SERVIDOR,
                cfgfile=str(CFG),
                omruser=usuario,
                omrpw=senha,
                prompt=False,
            )

            def andamento(feito: int, total: int, libref: str) -> None:
                barra.progress(feito / total, text=f"Atribuindo {libref} ({feito}/{total})")

            relatorio = libnames.atribuir_todas(sas, cred, progresso=andamento)

            barra.progress(1.0, text="Lendo o inventário...")

            st.session_state.sas = sas
            st.session_state.usuario = usuario
            st.session_state.relatorio = relatorio
            st.session_state.libraries = catalogo.inventario_libraries(sas)

            barra.empty()
            st.rerun()

        except Exception as erro:
            barra.empty()
            encerrar()
            st.error(f"{type(erro).__name__}: {erro}")


sas = sessao()

st.title("ANALISA · Explorer SAS")

if sas is None:
    st.info("Conecte-se pela barra lateral para começar.")
    st.stop()


aba_libs, aba_dados, aba_arq, aba_sas, aba_log = st.tabs(
    ["Libraries", "Consultar dados", "Arquivos", "Executar SAS", "Log"]
)


# ============================================================
# LIBRARIES
# ============================================================

with aba_libs:
    relatorio = st.session_state.get("relatorio", pd.DataFrame())

    if not relatorio.empty:
        atribuidas, falhas = libnames.resumir(relatorio)

        c1, c2, c3 = st.columns(3)
        c1.metric("Atribuídas", atribuidas)
        c2.metric("Falharam", falhas)
        c3.metric("Total", len(relatorio))

        if falhas:
            st.warning(
                f"{falhas} libraries não foram atribuídas. Isso é esperado — "
                "as permissões variam por usuário. A sessão continua válida "
                "para todas as demais."
            )

            with st.expander(f"Ver as {falhas} falhas"):
                st.dataframe(
                    relatorio[relatorio["situacao"] == "falhou"][["libref", "engine", "detalhe"]],
                    use_container_width=True,
                    hide_index=True,
                )

    st.subheader("Inventário")

    libraries = st.session_state.get("libraries", pd.DataFrame())
    st.dataframe(libraries, use_container_width=True, hide_index=True)

    if not libraries.empty:
        st.download_button(
            "Baixar inventário (CSV)",
            libraries.to_csv(index=False).encode("utf-8-sig"),
            file_name="anl08_libraries.csv",
            mime="text/csv",
        )


# ============================================================
# CONSULTAR DADOS
# ============================================================

def _colunas_de(relatorio: pd.DataFrame) -> list[str]:
    """Librefs efetivamente atribuídas, que são as que vale oferecer."""
    if relatorio.empty:
        return []

    ok = relatorio[relatorio["situacao"] == "atribuida"]
    return sorted(ok["libref"].astype(str).unique())


with aba_dados:
    opcoes = _colunas_de(st.session_state.get("relatorio", pd.DataFrame()))

    if not opcoes:
        st.info("Nenhuma library atribuída.")
        st.stop()

    c1, c2 = st.columns([1, 3])

    libref = c1.selectbox("Library", opcoes, key="libref")

    if c1.button("Carregar tabelas", use_container_width=True):
        with st.spinner(f"Lendo metadados de {libref}... pode demorar em DB2."):
            try:
                st.session_state.tabelas = catalogo.listar_tabelas(sas, libref)
                st.session_state.pop("colunas", None)
            except Exception as erro:
                st.error(f"{type(erro).__name__}: {erro}")

    tabelas = st.session_state.get("tabelas", pd.DataFrame())

    if tabelas.empty:
        st.caption("Escolha uma library e carregue as tabelas.")
        st.stop()

    nomes = sorted(tabelas["MEMNAME"].dropna().astype(str).unique()) if "MEMNAME" in tabelas else []
    tabela = c2.selectbox("Tabela ou view", nomes, key="tabela")

    if c2.button("Carregar colunas"):
        with st.spinner("Lendo colunas..."):
            try:
                st.session_state.colunas = catalogo.listar_colunas(sas, libref, tabela)
            except Exception as erro:
                st.error(f"{type(erro).__name__}: {erro}")

    colunas = st.session_state.get("colunas", pd.DataFrame())

    if colunas.empty:
        st.caption("Carregue as colunas para montar a consulta.")
        st.stop()

    st.divider()

    # ---- selecao de atributos ----
    st.subheader("Atributos")

    todas = colunas["NAME"].astype(str).tolist()

    escolhidas = st.multiselect(
        "Colunas a trazer (vazio = todas)",
        todas,
        default=[],
        help="Selecionar apenas o necessário reduz a transferência do SAS para o Python.",
    )

    with st.expander("Ver tipos e formatos"):
        st.dataframe(colunas, use_container_width=True, hide_index=True)

    # ---- filtros ----
    st.subheader("Filtros")

    tipos = {
        str(linha["NAME"]): tipo_da_coluna(str(linha.get("TYPE", "")), str(linha.get("FORMAT", "")))
        for _, linha in colunas.iterrows()
    }

    quantos = st.number_input("Quantos filtros", 0, 8, 0)

    filtros: list[Filtro] = []

    for indice in range(int(quantos)):
        f1, f2, f3, f4 = st.columns([2, 2, 2, 2])

        coluna = f1.selectbox("Coluna", todas, key=f"fc{indice}")
        tipo = tipos.get(coluna, "texto")

        f1.caption(f"tipo: {tipo}")

        operador = f2.selectbox("Condição", list(operadores_para(tipo)), key=f"fo{indice}")

        bruto = operadores_para(tipo)[operador]
        valor: object = None
        final: object = None

        if bruto not in ("is null", "is not null"):
            if tipo == "data":
                valor = f3.date_input("Valor", value=date.today(), key=f"fv{indice}")
                if bruto == "between":
                    final = f4.date_input("Até", value=date.today(), key=f"ff{indice}")
            elif bruto == "in":
                valor = f3.text_area("Valores (vírgula ou uma por linha)", key=f"fv{indice}", height=68)
            else:
                valor = f3.text_input("Valor", key=f"fv{indice}")
                if bruto == "between":
                    final = f4.text_input("Até", key=f"ff{indice}")

        filtros.append(Filtro(coluna, tipo, operador, valor, final))

    try:
        onde = montar_where(filtros)
    except (FiltroInvalido, NomeInvalido) as erro:
        st.error(str(erro))
        onde = None

    if onde is not None:
        st.code(
            f"where {onde}" if onde else "-- sem filtro: a tabela inteira --",
            language="sql",
        )

    st.divider()

    # ---- volume e extracao ----
    e1, e2, e3 = st.columns([1, 1, 2])

    if e1.button("Estimar volume", use_container_width=True, disabled=onde is None):
        with st.spinner("Contando no SAS..."):
            try:
                total = catalogo.contar_registros(sas, libref, tabela, onde or "")
                st.session_state.estimativa = total
            except Exception as erro:
                st.error(f"{type(erro).__name__}: {erro}")

    estimativa = st.session_state.get("estimativa")

    if estimativa is not None:
        e2.metric("Registros", f"{estimativa:,}".replace(",", "."))

        if estimativa > LIMITE_AVISO:
            st.warning(
                f"{estimativa:,}".replace(",", ".")
                + " registros. Acrescente filtros ou reduza as colunas antes de extrair."
            )

    modo = e3.radio(
        "Extração",
        ["Amostra", "Tabela completa"],
        horizontal=True,
    )

    limite = None

    if modo == "Amostra":
        limite = int(e3.number_input("Linhas da amostra", 1, 100_000, 100))

    if st.button("Extrair", type="primary", disabled=onde is None):
        with st.spinner("Extraindo..."):
            try:
                dados = catalogo.extrair(
                    sas,
                    libref,
                    tabela,
                    colunas=escolhidas or None,
                    onde=onde or "",
                    limite=limite,
                )

                st.success(f"{len(dados)} registros, {len(dados.columns)} colunas.")
                st.dataframe(dados, use_container_width=True, hide_index=True)

                st.download_button(
                    "Baixar CSV",
                    dados.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"{libref}_{tabela}.csv",
                    mime="text/csv",
                )
            except Exception as erro:
                st.error(f"{type(erro).__name__}: {erro}")


# ============================================================
# ARQUIVOS
# ============================================================

with aba_arq:
    caminho = st.text_input("Diretório no servidor", value="/dados/sasdados/paa7ddfb")

    if st.button("Listar"):
        try:
            st.session_state.arquivos = arquivos.listar(sas, caminho)
        except Exception as erro:
            st.error(f"{type(erro).__name__}: {erro}")

    lista = st.session_state.get("arquivos", pd.DataFrame())

    if not lista.empty:
        st.dataframe(lista, use_container_width=True, hide_index=True)


# ============================================================
# EXECUTAR SAS
# ============================================================

with aba_sas:
    st.warning(
        "Área técnica. O código roda com as suas permissões no "
        f"{SERVIDOR}. Prefira consultas somente leitura. Na fase 4 esta "
        "aba passa a ser restrita ao perfil de administrador."
    )

    codigo = st.text_area(
        "Código SAS",
        value="proc sql;\n    select distinct libname, engine from dictionary.libnames;\nquit;",
        height=240,
    )

    if st.button("Executar"):
        try:
            resultado = sas.submit(codigo, results="TEXT")
            st.session_state.log = resultado.get("LOG", "")

            saida = resultado.get("LST", "")
            st.subheader("Saída")
            st.text(saida or "Sem saída textual. Verifique o log.")
        except Exception as erro:
            st.error(f"{type(erro).__name__}: {erro}")


# ============================================================
# LOG
# ============================================================

with aba_log:
    st.code(st.session_state.get("log", "Sem log nesta sessão."), language="text")
