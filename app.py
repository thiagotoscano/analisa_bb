"""
ANALISA - plataforma de dados do SAS ANL08.

Camada de interface. Toda conversa com o SAS passa por nucleo/; esta
camada so monta tela, coleta entrada e mostra resultado.
"""

from __future__ import annotations

import inspect
import os
import tempfile
import time
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import pandas as pd
import saspy
import streamlit as st

from nucleo.versao import VERSAO, atualizado_com_o_app_aberto

# antes dos outros imports de nucleo/: com versoes misturadas, sao eles
# que quebram primeiro
if atualizado_com_o_app_aberto():
    st.warning(
        "**A plataforma foi atualizada enquanto estava aberta.**\n\n"
        "Para usar a versão nova:\n"
        "1. Feche a janela preta do `run_app.bat` (todas, se houver mais de uma).\n"
        "2. Feche esta aba do navegador.\n"
        "3. Abra `run_app.bat` de novo.",
        icon=":material/restart_alt:",
    )
    st.stop()

from nucleo import acervo_sql, animacao, area, arquivos, cache, catalogo, configuracoes
from nucleo import executor, historico, hive, juncao
from nucleo import libnames, metadados
from nucleo import exportacao, geometria, oracle, parametros, rascunho
from nucleo import envio, servidores
from nucleo import modelo as mod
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

LIMITE_AVISO = 200_000


st.set_page_config(page_title="ANALISA", page_icon="🌾", layout="wide")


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

    for chave in ("relatorio", "libraries", "tabelas", "colunas", "usuario",
                  "log", "arquivos", "servidor", "conjunto", "execucao",
                  "area"):
        st.session_state.pop(chave, None)


def sessao():
    return st.session_state.get("sas")


# ============================================================
# NAVEGACAO
# ============================================================

CONFIGURACOES = "configuracoes"
CONECTA = "conecta"
EXPLORADOR = "explorador"

SECOES = {
    CONFIGURACOES: ("Configurações", ":material/settings:"),
    CONECTA: ("Conecta Banco de Dados", ":material/database:"),
    EXPLORADOR: ("Explorador de Dados", ":material/travel_explore:"),
}


def _ir_para(secao: str) -> None:
    st.session_state.secao = secao


st.session_state.setdefault("secao", EXPLORADOR if sessao() else CONECTA)

with st.sidebar:
    st.header("ANALISA")

    for _id, (_rotulo, _icone) in SECOES.items():
        st.button(
            _rotulo,
            key=f"nav_{_id}",
            icon=_icone,
            type="primary" if st.session_state.secao == _id else "secondary",
            on_click=_ir_para,
            args=(_id,),
            use_container_width=True,
        )

    # fixado no rodape da barra pelo CSS abaixo
    with st.container(key="rodape_sessao"):
        if sessao() is not None:
            st.success(
                f"Conectado como **{st.session_state.get('usuario', '')}**",
                icon=":material/account_circle:",
            )
            st.caption(
                f"{st.session_state.get('servidor', '')} · "
                f"conjunto `{st.session_state.get('conjunto', '')}`"
            )
        else:
            st.caption("Não conectado")

        st.caption(f":grey[Versão {VERSAO}]")


# As tres secoes sao SEMPRE desenhadas, e as inativas ficam escondidas.
# O Streamlit descarta o estado de todo campo que deixa de ser desenhado:
# com um if por secao, ir a Configuracoes e voltar apagaria os filtros, a
# tabela escolhida e o formulario do modelo no Explorador.
_escondidas = [s for s in SECOES if s != st.session_state.secao]

st.markdown(
    "<style>"
    + ", ".join(f".st-key-secao_{s}" for s in _escondidas)
    + " { display: none !important; }"
    # itens de menu alinhados a esquerda, e nao centralizados como botao
    + " [class*='st-key-nav_'] button, [class*='st-key-nav_'] button > div"
    + " { justify-content: flex-start; }"
    # Sem o botao de revelar senha. Sair do campo com Tab leva o foco para
    # ele, e o Streamlit nao registra o que foi digitado: a senha continua
    # visivel no campo e nunca chega aqui. (No login nao acontece: dentro
    # de um form o valor e registrado a cada tecla.)
    + f" .st-key-secao_{CONFIGURACOES} [data-testid='stTextInputRootElement'] button"
    + " { display: none; }"
    # o rodape desce por margem automatica, e nao por position: fixed: em
    # janela baixa ele fica depois do menu, em vez de cobri-lo
    + " [data-testid='stSidebarContent'] { display: flex; flex-direction: column; }"
    + " [data-testid='stSidebarUserContent'] { flex: 1; display: flex;"
    + " flex-direction: column; padding-bottom: 1.5rem; }"
    + " [data-testid='stSidebarUserContent'] > div,"
    + " [data-testid='stSidebarUserContent'] > div > [data-testid='stVerticalBlock']"
    + " { flex: 1; display: flex; flex-direction: column; }"
    + " [data-testid='stSidebarUserContent'] > div > [data-testid='stVerticalBlock']"
    + " > :last-child { margin-top: auto; }"
    + "</style>",
    unsafe_allow_html=True,
)

# fora das secoes: um erro ao salvar tem de aparecer em qualquer uma delas
area_recado = st.container()
sec_configuracoes = st.container(key=f"secao_{CONFIGURACOES}")
sec_conecta = st.container(key=f"secao_{CONECTA}")
sec_explorador = st.container(key=f"secao_{EXPLORADOR}")


# ============================================================
# CONFIGURACOES
# ============================================================

def _rodada() -> int:
    """
    Sufixo das chaves dos campos de configuracao.

    Aumentar a rodada faz todos nascerem de novo, lidos do que foi salvo.
    E como a senha recem-digitada some do campo depois de gravada.
    """
    return st.session_state.get("cfg_rodada", 0)


def _gravar_configuracoes(cfg: configuracoes.Configuracoes) -> bool:
    """Grava e deixa o recado para a proxima vez que a tela for desenhada."""
    try:
        de_fora = configuracoes.salvar(cfg)
    except OSError as erro:
        st.session_state.cfg_recado = (
            "erro", f"As configurações não foram salvas: {erro}"
        )
        return False

    if de_fora:
        st.session_state.cfg_recado = (
            "aviso",
            "Configurações salvas, mas este sistema não permite guardar senhas "
            f"com proteção. Ficaram de fora: {', '.join(de_fora)}.",
        )
        return False

    st.session_state.cfg_rodada = _rodada() + 1
    st.session_state.cfg_recado = ("ok", "Configurações salvas nesta máquina.")
    return True


def _esquecer_senha(campo_id: str) -> None:
    """Tira uma senha do disco, sem mexer no que esta sendo editado."""
    cfg = configuracoes.carregar()
    cfg.conexoes.pop(campo_id, None)

    try:
        configuracoes.salvar(cfg)
        st.session_state.cfg_recado = ("ok", "Senha removida desta máquina.")
    except OSError as erro:
        st.session_state.cfg_recado = ("erro", f"A senha não foi removida: {erro}")


def _recado() -> None:
    recado = st.session_state.pop("cfg_recado", None)

    if recado:
        situacao, texto = recado
        {"ok": st.success, "aviso": st.warning, "erro": st.error}[situacao](texto)


def _campo_conexao(campo, salvas: configuracoes.Configuracoes) -> str:
    """Um campo de conexao opcional. Devolve o valor que vale agora."""
    guardado = salvas.conexoes.get(campo.id, "")
    chave = f"cfg_{campo.id}_{_rodada()}"

    if not campo.segredo:
        return st.text_input(
            campo.rotulo, value=guardado, key=chave, help=campo.ajuda or None
        )

    # A senha salva NAO volta para o navegador: o campo fica vazio e o
    # texto de fundo diz que existe uma. Em branco, vale a salva.
    digitada = st.text_input(
        campo.rotulo,
        type="password",
        key=chave,
        placeholder="•••••• salva — digite para trocar" if guardado else "não informada",
    )

    if guardado:
        st.button(
            "Esquecer senha",
            key=f"cfg_esq_{campo.id}",
            on_click=_esquecer_senha,
            args=(campo.id,),
        )

    return digitada or guardado


def _tela_configuracoes() -> configuracoes.Configuracoes:
    """Desenha a secao e devolve as configuracoes como estao na tela."""
    salvas = configuracoes.carregar()
    r = _rodada()

    st.title("Configurações")
    st.caption(
        "Preencha uma vez: fica salvo nesta máquina ao conectar ou ao clicar em "
        "**Salvar configurações**. Mudanças valem a partir da próxima conexão."
    )

    for aviso in salvas.avisos:
        st.warning(aviso)

    st.subheader("Conexão SAS")

    prontos = servidores.disponiveis()
    conjuntos = libnames.listar_conjuntos()

    if not conjuntos:
        st.error("Nenhum conjunto de libnames em `sas/libnames/`.")

    c1, c2 = st.columns(2)

    with c1:
        ids = [s.id for s in prontos]
        servidor = st.selectbox(
            "Servidor",
            prontos,
            index=ids.index(salvas.servidor) if salvas.servidor in ids else 0,
            format_func=lambda s: s.nome,
            key=f"cfg_servidor_{r}",
            help="Só aparecem servidores com endpoint IOM levantado e testado.",
        )
        st.caption(f"`{servidor.endpoint}` — {servidor.nota}")

        for indisponivel in servidores.em_construcao():
            st.caption(f":grey[**{indisponivel.nome}** — {indisponivel.nota}]")

    with c2:
        nomes = [c.nome for c in conjuntos]
        conjunto = st.selectbox(
            "Conjunto de libraries",
            conjuntos,
            index=(
                nomes.index(salvas.conjunto) if salvas.conjunto in nomes
                else 0 if nomes else None
            ),
            format_func=lambda c: f"{c.nome} ({c.librefs})",
            key=f"cfg_conjunto_{r}",
            help="Cada arquivo .sas em sas/libnames/ vira uma opção aqui.",
        )

        if salvas.conjunto and salvas.conjunto not in nomes:
            st.warning(
                f"O conjunto salvo, `{salvas.conjunto}`, não existe mais em "
                "`sas/libnames/`."
            )

        if conjunto is not None:
            if conjunto.descricao:
                st.caption(conjunto.descricao)

            if conjunto.librefs > 40:
                st.caption(
                    ":grey[Conjunto grande: a atribuição leva um tempo. "
                    "Para trabalhar só no modelo Audit, escolha `audit_minimo`.]"
                )

    caminho_area = st.text_input(
        "Área de trabalho no servidor (opcional)",
        value=salvas.area,
        key=f"cfg_area_{r}",
        placeholder="/dados/sasdados/.../minha_area",
        help=(
            "Pasta onde você tem permissão de escrita. Habilita retomada de "
            "consulta longa e exportação em arquivos para baixar em partes."
        ),
    )

    st.subheader("Conexões opcionais")
    st.caption(
        "As libraries DB2 dos conjuntos resolvem credencial pelo "
        "AUTHDOMAIN=DB2SAGRO e não precisam de senha aqui. Preencha apenas o "
        "que for usar: conexão sem senha não é atribuída."
    )

    conexoes: dict[str, str] = {}
    grupos = list(dict.fromkeys(c.conexao for c in configuracoes.CAMPOS))
    colunas = st.columns(2)

    for posicao, grupo in enumerate(grupos):
        with colunas[posicao % 2].container(border=True):
            st.markdown(f"**{grupo}**")

            for campo in configuracoes.CAMPOS:
                if campo.conexao == grupo:
                    conexoes[campo.id] = _campo_conexao(campo, salvas)

    atual = configuracoes.Configuracoes(
        servidor=servidor.id,
        conjunto=conjunto.nome if conjunto is not None else "",
        area=caminho_area.strip(),
        conexoes=conexoes,
    )

    if st.button("Salvar configurações", type="primary", key="cfg_salvar"):
        _gravar_configuracoes(atual)
        st.rerun()

    st.caption(
        f":grey[Arquivo: `{configuracoes.arquivo()}`. As senhas são cifradas e "
        "só abrem no seu usuário do Windows. A senha Sisbb não é salva.]"
    )

    return atual


with area_recado:
    _recado()

with sec_configuracoes:
    cfg_atual = _tela_configuracoes()


# ============================================================
# CONECTA BANCO DE DADOS
# ============================================================

def _conectar(usuario: str, senha: str, cfg: configuracoes.Configuracoes) -> None:
    """Abre a sessao com as configuracoes da tela, e as salva se der certo."""
    conjunto = next(
        (c for c in libnames.listar_conjuntos() if c.nome == cfg.conjunto), None
    )

    if conjunto is None:
        st.error("Escolha um conjunto de libraries em **Configurações**.")
        return

    encerrar()
    espera = st.empty()
    espera.markdown(
        animacao.html_espera("conexao", f"Abrindo sessão no {cfg.servidor}"),
        unsafe_allow_html=True,
    )
    barra = st.progress(0.0, text="Abrindo sessão...")

    try:
        nova = saspy.SASsession(
            cfgname=cfg.servidor,
            cfgfile=str(CFG),
            omruser=usuario,
            omrpw=senha,
            prompt=False,
        )

        # guardada ja: se algo abaixo falhar, encerrar() a encontra e fecha
        st.session_state.sas = nova

        def andamento(feito: int, total: int, libref: str) -> None:
            barra.progress(feito / total, text=f"Atribuindo {libref} ({feito}/{total})")

        relatorio = libnames.atribuir_todas(
            nova, cfg.conexoes, progresso=andamento, caminho=conjunto.caminho
        )

        barra.progress(1.0, text="Lendo o inventário...")

        st.session_state.usuario = usuario
        st.session_state.servidor = cfg.servidor
        st.session_state.conjunto = conjunto.nome
        st.session_state.relatorio = relatorio
        st.session_state.libraries = catalogo.inventario_libraries(nova)

        # a area e opcional: nao atribuir nao impede a sessao
        st.session_state.area = area.atribuir(nova, cfg.area)

    except Exception as erro:
        barra.empty()
        espera.empty()
        encerrar()
        st.error(f"{type(erro).__name__}: {erro}")
        return

    barra.empty()
    espera.empty()
    _gravar_configuracoes(cfg)
    _ir_para(EXPLORADOR)
    st.rerun()


def _painel_conexao(cfg: configuracoes.Configuracoes) -> None:
    st.subheader("Conexão SAS/OMR")

    if sessao() is not None:
        st.success(
            f"Conectado ao {st.session_state.get('servidor', '')} como "
            f"{st.session_state.get('usuario', '')}."
        )

        minha_area = st.session_state.get("area")

        if minha_area is not None and minha_area.caminho:
            if minha_area.atribuida:
                st.caption(f":grey[Área de trabalho: `{minha_area.caminho}`]")
            else:
                st.warning(f"Área de trabalho não atribuída — {minha_area.detalhe}")

        c1, c2 = st.columns(2)
        c1.button(
            "Abrir o Explorador de Dados", type="primary", key="con_abrir",
            on_click=_ir_para, args=(EXPLORADOR,), use_container_width=True,
        )
        c2.button(
            "Desconectar", key="con_sair", on_click=encerrar, use_container_width=True
        )
        return

    with st.form("form_conexao"):
        usuario = st.text_input(
            "Usuário", value=os.getenv("SAS_USER", ""), placeholder="Chave F"
        )
        senha = st.text_input("Senha", type="password", placeholder="Senha Sisbb")
        st.caption("Dica: use sua Chave F / Sisbb.")
        conectar = st.form_submit_button(
            "Conectar", type="primary", use_container_width=True
        )

    st.caption(
        f":grey[Servidor {cfg.servidor} · conjunto `{cfg.conjunto}`. "
        "Para mudar, abra **Configurações**.]"
    )

    if conectar:
        if usuario.strip() and senha:
            _conectar(usuario.strip(), senha, cfg)
        else:
            st.error("Informe usuário e senha.")


def _mostrar_programas(programas: list, chave: str) -> None:
    escolhido = st.selectbox(
        "Programa", programas, format_func=lambda p: p.titulo, key=f"sql_{chave}"
    )
    st.caption(escolhido.explicacao)
    st.code(inspect.cleandoc(escolhido.codigo), language=escolhido.linguagem)


def _painel_sql() -> None:
    """Os programas que a plataforma roda. Funciona sem conexao."""
    st.caption(
        "Somente leitura. São os próprios programas que a plataforma executa; "
        "nomes como `LIBRARY` e `TABELA` são exemplos."
    )

    grupo = st.radio(
        "O que consultar",
        ["Conexão ao servidor", "Consultas do Explorador", "Modelos"],
        horizontal=True,
        key="sql_grupo",
    )

    if grupo == "Conexão ao servidor":
        _mostrar_programas(acervo_sql.conexao(), "conexao")
        return

    if grupo == "Consultas do Explorador":
        _mostrar_programas(acervo_sql.consultas(), "consultas")
        return

    try:
        publicados = mod.listar()
    except mod.ModeloInvalido as erro:
        st.error(f"Modelo com contrato inválido: {erro}")
        return

    if not publicados:
        st.info("Nenhum modelo publicado em `modelos/`.")
        return

    modelo = st.selectbox(
        "Modelo",
        publicados,
        format_func=lambda m: f"{m.nome}  ·  v{m.versao}",
        key="sql_modelo",
    )
    st.caption(modelo.descricao)

    for etapa in mod.ordenar(modelo.etapas):
        with st.expander(f"{etapa.id} · {etapa.programa}"):
            if etapa.descricao:
                st.caption(etapa.descricao)
            st.code(modelo.sas_da_etapa(etapa), language="sql")


with sec_conecta:
    st.title("Conecta Banco de Dados")

    aba_conexao, aba_sql = st.tabs(["Conexão", "SQL e modelos"])

    with aba_sql:
        _painel_sql()

    # por ultimo: conectar termina em rerun, e o resto ja esta desenhado
    with aba_conexao:
        _painel_conexao(cfg_atual)


# ============================================================
# EXPLORADOR DE DADOS
# ============================================================

sas = sessao()

with sec_explorador:
    st.title("Explorador de Dados")

    if sas is None:
        st.info("Conecte-se em **Conecta Banco de Dados** para começar.")
        st.button(
            "Ir para Conecta Banco de Dados", key="exp_conectar",
            on_click=_ir_para, args=(CONECTA,),
        )
        st.stop()


def _linhas(prefixo: str) -> list[str]:
    """
    As linhas de uma lista editavel, cada uma com identidade propria.

    As chaves dos campos do Streamlit sao o que guarda o preenchimento.
    Se fossem a posicao - fc0, fc1 - remover a linha do meio faria a de
    baixo subir e HERDAR o que estava na removida. Com chave propria,
    remover uma nao mexe nas outras.

    Usado pelos filtros das tres telas: consulta SAS, consulta Oracle e
    criacao de modelo. Eram tres jeitos diferentes de filtrar, e so um
    deles sabia remover.
    """
    return st.session_state.setdefault(f"linhas_{prefixo}", [])


def _acrescentar_linha(prefixo: str) -> str:
    st.session_state.linha_seq = st.session_state.get("linha_seq", 0) + 1
    chave = f"L{st.session_state.linha_seq}"
    _linhas(prefixo).append(chave)

    return chave


def _remover_linha(prefixo: str, chave: str) -> None:
    """Tira a linha e os campos dela, para a chave nao ser reencontrada."""
    for k in [
        k for k in st.session_state
        if k.startswith(prefixo) and k.endswith(f"_{chave}")
    ]:
        del st.session_state[k]

    st.session_state[f"linhas_{prefixo}"] = [
        c for c in _linhas(prefixo) if c != chave
    ]


def _barra_da_linha(prefixo: str, chave: str, rotulo: str):
    """Cabecalho com o botao de remover. Devolve a coluna do conteudo."""
    conteudo, remover = st.columns([6, 1])
    conteudo.caption(f"**{rotulo}**")

    if remover.button("Remover", key=f"{prefixo}_rm_{chave}", use_container_width=True):
        _remover_linha(prefixo, chave)
        st.rerun()

    return conteudo


def _guardar(chave: str, **conteudo) -> None:
    """
    Guarda um resultado para ele sobreviver ao proximo clique.

    Sem isto, qualquer botao apertado depois da consulta - baixar, testar
    geometria - apagaria o resultado da tela: no rerun o botao que rodou a
    consulta volta a False, e o bloco que desenhava o resultado nem chega
    a ser executado.
    """
    st.session_state[f"res_{chave}"] = conteudo


def _reler(aviso: str, leitura, *args, **opcoes) -> None:
    """Le de novo do servidor, por cima do cache, e redesenha a tela."""
    with st.spinner(aviso):
        try:
            leitura(*args, forcar=True, **opcoes)
        except Exception as erro:
            st.error(f"{type(erro).__name__}: {erro}")
            return

    st.rerun()


@contextmanager
def _registrando(origem: str, alvo: str, **campos):
    """
    Anota no historico a consulta feita dentro do bloco, com erro ou sem.

    Falha ao gravar o historico vira aviso: perder a anotacao e menos
    grave do que perder o resultado de uma consulta de uma hora.
    """
    consulta = historico.Consulta(
        origem=origem,
        alvo=alvo,
        usuario=st.session_state.get("usuario", ""),
        servidor=st.session_state.get("servidor", ""),
        **campos,
    )
    comeco = time.monotonic()

    try:
        yield consulta
        # quem tem situacao propria (modelo) ja a preencheu
        if consulta.situacao == "interrompida":
            consulta.situacao = "ok"
    except Exception as erro:
        consulta.situacao = "erro"
        consulta.detalhe = f"{type(erro).__name__}: {erro}"[:300]
        raise
    finally:
        consulta.segundos = round(time.monotonic() - comeco, 1)

        try:
            historico.registrar(consulta)
        except OSError as erro:
            st.toast(f"A consulta não entrou no histórico: {erro}")


@contextmanager
def _esperando(fase: str, estado: str):
    """
    A animacao de espera (nucleo/animacao.py) enquanto o bloco roda. Devolve
    uma funcao para trocar a fase e o estado, por exemplo a cada etapa.
    """
    lugar = st.empty()

    def mudar(nova_fase: str, novo_estado: str) -> None:
        lugar.markdown(animacao.html_espera(nova_fase, novo_estado), unsafe_allow_html=True)

    mudar(fase, estado)
    try:
        yield mudar
    finally:
        lugar.empty()


def _executar_modelo(sas, modelo, preparado, valores: dict):
    """Roda um modelo com barra de progresso e anota no historico."""
    barra = st.progress(0.0, text="Preparando...")
    descricoes = {e.id: e.descricao for e in modelo.etapas}
    mudar_espera = []

    def andamento(feito: int, total: int, etapa: str) -> None:
        barra.progress((feito - 1) / total, text=f"Etapa {feito}/{total}: {etapa}")
        descricao = descricoes.get(etapa, "")
        if mudar_espera:
            mudar_espera[0](
                animacao.fase_da_etapa(etapa, descricao),
                f"Etapa {feito} de {total}: {descricao or etapa}",
            )

    with _esperando("captura", "Preparando os parâmetros no SAS") as mudar, _registrando(
        "Modelo",
        modelo.nome,
        filtros=preparado.resumo(),
        repetir={
            "modelo": modelo.id,
            "versao": modelo.versao,
            "valores": historico.valores_para_registro(modelo, valores),
        },
    ) as consulta:
        mudar_espera.append(mudar)
        execucao = executor.executar(
            sas,
            modelo,
            preparado,
            usuario=st.session_state.get("usuario", ""),
            progresso=andamento,
        )
        consulta.situacao = execucao.situacao
        consulta.detalhe = execucao.detalhe[:300]
        consulta.linhas = sum(len(d) for d in execucao.saidas.values())

    barra.empty()

    if execucao.etapas:
        st.session_state.log = execucao.etapas[-1].log

    return execucao


def _resultado(chave: str) -> dict | None:
    return st.session_state.get(f"res_{chave}")


def _area() -> area.Area:
    """A área de trabalho da sessão, ou uma vazia se ninguém informou."""
    return st.session_state.get("area") or area.Area(caminho="", atribuida=False)


def _exportar_em_partes(sas, dados: pd.DataFrame, dataset: str, chave: str) -> None:
    """
    Gravar o resultado no servidor, em arquivos, e baixar um a um.

    Existe para o caso que o download direto não atende: milhões de linhas
    e uma a duas horas de espera, em que uma oscilação de rede custa tudo.
    Aqui o arquivo fica no servidor — sobrevive a deslogar, ao almoço e à
    sessão cair — e cada parte é um download independente.
    """
    minha = _area()

    with st.expander(
        "Exportar no servidor e baixar em partes"
        + ("" if minha.atribuida else " — área de trabalho não configurada")
    ):
        if not minha.atribuida:
            st.caption(
                ":grey[Informe a **área de trabalho** em Configurações: uma pasta "
                "do servidor onde você tenha permissão de escrita. Sem ela, resta "
                "o download direto acima, que recomeça do zero se cair.]"
            )

            if minha.detalhe:
                st.caption(f":grey[{minha.detalhe}]")

            return

        c1, c2 = st.columns([2, 1])

        base = c1.text_input(
            "Nome dos arquivos",
            value=str(dataset).lower()[:40],
            key=f"part_base_{chave}",
            help="Vira glebas_001.csv, glebas_002.csv... na área do servidor.",
        )

        por_parte = c2.number_input(
            "Linhas por arquivo",
            10_000, 5_000_000, area.LINHAS_POR_PARTE, 50_000,
            key=f"part_n_{chave}",
        )

        if st.button("Exportar no servidor", key=f"part_go_{chave}"):
            comeco = time.monotonic()

            with st.spinner("Gravando os arquivos no servidor..."):
                try:
                    resumo = area.exportar(sas, dataset, minha, base, int(por_parte))
                except Exception as erro:
                    st.error(f"{erro}  ·  {_decorrido(comeco)}")
                    return

            st.success(
                f"{resumo['linhas']} linhas em {resumo['partes']} arquivo(s) · "
                f"{_decorrido(comeco)}. Eles ficam no servidor até você apagar."
            )

        _partes_para_baixar(sas, minha, base, chave)


def _partes_para_baixar(sas, minha, base: str, chave: str) -> None:
    """A lista do que está gravado na área, com download por parte."""
    try:
        partes = area.listar_partes(sas, minha, base) if base else pd.DataFrame()
    except area.AreaInvalida as erro:
        st.caption(f":grey[{erro}]")
        return

    if partes.empty:
        return

    st.caption(f"**No servidor** · {len(partes)} arquivo(s) em `{minha.caminho}`")

    for _, linha in partes.iterrows():
        arquivo = str(linha["arquivo"])
        c1, c2 = st.columns([3, 1])
        c1.caption(f"`{arquivo}`")

        guardado = _resultado(f"parte_{chave}_{arquivo}")

        if guardado is None:
            if c2.button("Trazer", key=f"part_get_{chave}_{arquivo}", use_container_width=True):
                with st.spinner(f"Trazendo {arquivo}..."):
                    try:
                        destino = Path(tempfile.gettempdir()) / "analisa_partes" / arquivo
                        area.baixar(sas, minha, arquivo, destino)
                        _guardar(f"parte_{chave}_{arquivo}", conteudo=destino.read_bytes())
                        st.rerun()
                    except Exception as erro:
                        st.error(f"{type(erro).__name__}: {erro}")
            continue

        c2.download_button(
            "Baixar",
            guardado["conteudo"],
            file_name=arquivo,
            mime="text/csv",
            key=f"part_dl_{chave}_{arquivo}",
            use_container_width=True,
        )

    if st.button("Apagar os arquivos do servidor", key=f"part_rm_{chave}"):
        quantas = area.apagar_partes(sas, minha, base)
        st.toast(f"{quantas} arquivo(s) apagado(s)")
        st.rerun()


def _baixar(dados: pd.DataFrame, base: str, chave: str) -> None:
    """
    O botão de download, com escolha de formato.

    Um só lugar para todos os downloads do app: antes eram cinco chamadas
    iguais a to_csv, e mudar o separador exigiria acertar as cinco — que é
    como uma delas fica para trás.
    """
    c1, c2 = st.columns([2, 1])

    formato = c1.radio(
        "Formato",
        exportacao.FORMATOS,
        format_func=lambda f: f.rotulo,
        horizontal=True,
        key=f"fmt_{chave}",
        label_visibility="collapsed",
    )

    c1.caption(f":grey[{formato.ajuda}]")

    c2.download_button(
        "Baixar",
        exportacao.converter(dados, formato),
        file_name=exportacao.nome_arquivo(base, formato),
        mime=formato.mime,
        key=f"dl_{chave}",
        use_container_width=True,
    )


def _qualidade_da_geometria(dados: pd.DataFrame, chave: str) -> None:
    """
    Confere a geometria, quando pedido.

    O defeito que isto pega é silencioso: a conversão no Oracle corta o
    WKT em 32.767 caracteres, e um polígono grande chega cortado no meio.
    O texto parece geometria, o CSV abre, a coluna está preenchida — e a
    feição não carrega no QGIS, dias depois.

    Roda por botão, e não junto da consulta: percorrer vértice a vértice
    milhares de polígonos custa, e quem está só capturando dado não
    precisa pagar esse custo toda vez.
    """
    colunas = geometria.colunas_wkt(dados)

    if not colunas:
        return

    st.caption(
        ":grey[Há geometria em WKT nesta consulta: "
        + ", ".join(f"`{c}`" for c in colunas)
        + ".]"
    )

    if st.button("Testar geometria", key=f"geo_btn_{chave}"):
        _guardar(
            f"geo_{chave}",
            conferencias={c: geometria.conferir(dados, c) for c in colunas},
        )

    guardado = _resultado(f"geo_{chave}")

    if guardado is None:
        return

    for coluna, conferencia in guardado["conferencias"].items():
        contagens = geometria.resumir(conferencia)

        st.caption(f"**Qualidade da geometria** · `{coluna}`")

        m1, m2, m3 = st.columns(3)
        m1.metric("Geometrias", contagens["total"])
        m2.metric("Sem problema", contagens["ok"])
        m3.metric("Com problema", contagens["problemas"])

        if contagens["truncadas"]:
            st.error(
                f"{contagens['truncadas']} geometria(s) cortadas no limite de "
                f"{geometria.CORTE} caracteres da conversão. O texto parece "
                f"geometria mas nenhuma ferramenta de SIG vai aceitá-lo. "
                f"Polígonos grandes não cabem nesse limite — para esses, o "
                f"caminho é trazer a geometria simplificada ou por partes."
            )
        elif contagens["problemas"]:
            st.warning(
                f"{contagens['problemas']} geometria(s) com problema. Veja o "
                f"detalhe antes de usar o arquivo."
            )
        else:
            st.success(
                f"As {contagens['total']} geometrias estão íntegras: texto "
                f"completo, anéis fechados e coordenadas dentro do Brasil."
            )

        # A verificação é de forma, não de topologia. Dizer isso importa:
        # "sem problema" aqui não é certificado de geometria válida.
        st.caption(
            ":grey[Confere o texto: se está inteiro, se o tipo é WKT, se os "
            "anéis fecham e se as coordenadas caem no Brasil. Não confere "
            "auto-interseção nem orientação de anel.]"
        )

        ruins = conferencia[conferencia["situacao"] != "ok"]

        if not ruins.empty:
            st.dataframe(ruins, use_container_width=True, hide_index=True, height=200)

        with st.expander(f"Ver as {len(conferencia)} linhas conferidas"):
            st.dataframe(conferencia, use_container_width=True, hide_index=True)


def _decorrido(comeco: float) -> str:
    """Tempo desde o inicio da consulta, em linguagem de quem esperou."""
    segundos = time.monotonic() - comeco

    if segundos < 60:
        return f"{segundos:.1f} s"

    return f"{int(segundos // 60)} min {int(segundos % 60):02d} s"


(
    aba_libs, aba_dados, aba_criar, aba_modelo, aba_hist, aba_arq, aba_sas, aba_log,
) = sec_explorador.tabs(
    ["Libraries", "Consultar dados", "Criar modelo", "Executar modelo",
     "Histórico", "Arquivos", "Executar SAS", "Log"]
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
        _baixar(libraries, "libraries", "inventario")


# ============================================================
# CONSULTAR DADOS
# ============================================================

def _librefs_atribuidas(relatorio: pd.DataFrame) -> list[str]:
    """Só vale oferecer library que atribuiu."""
    if relatorio.empty:
        return []

    ok = relatorio[relatorio["situacao"] == "atribuida"]
    return sorted(ok["libref"].astype(str).unique())


def _alternar(chave: str) -> None:
    st.session_state[chave] = not st.session_state.get(chave, False)


@st.cache_data(show_spinner=False)
def _dicionario() -> pd.DataFrame:
    """
    O acervo de metadados, lido uma vez por sessao.

    Sao cerca de 6 mil verbetes em CSV; reler a cada interacao da tela
    seria desperdicio. Como a pasta e alimentada a mao, quem acrescentar
    um arquivo precisa recarregar a pagina para ve-lo.
    """
    return metadados.carregar()


def _busca_no_dicionario(termo: str) -> None:
    """
    Segunda metade da busca: o dicionario de dados.

    A busca do cache so alcanca o que ja foi lido do servidor. Esta
    alcanca tudo que tem verbete, inclusive library que ninguem abriu
    ainda - e procura por assunto, nao por nome, que e como se procura
    quando nao se sabe o nome.
    """
    acervo = _dicionario()

    if acervo.empty:
        return

    achados = metadados.buscar(acervo, termo)

    st.caption(
        f"**Dicionário de dados** · {len(achados)} resultados "
        f"em {len(acervo)} verbetes"
    )

    if achados.empty:
        st.caption(
            ":grey[Nada no dicionário. O acervo é parcial — cobre os modelos "
            "já obtidos, não todas as libraries.]"
        )
        return

    st.dataframe(
        achados[["libref", "tabela", "entidade", "descricao", "modelo"]],
        use_container_width=True,
        hide_index=True,
        column_config={
            "descricao": st.column_config.TextColumn("descrição", width="large"),
        },
    )


def _tipo_visao(primeiro) -> str:
    """
    O 'Tipo Visão' do dicionário, dito por extenso.

    A coluna existe nos CSVs e não aparecia em lugar nenhum, mas é a que
    responde à pergunta mais cara de descobrir tarde: a entidade é só
    lógica - modelada, sem tabela física correspondente com esse nome - ou
    existe mesmo no banco para ser consultada.
    """
    bruto = str(primeiro.get("tipo_visao", "") or "").strip()

    if not bruto:
        return ""

    explicacao = {
        "Somente Lógico": "só modelagem — não existe tabela física com este nome",
        "Somente Físico": "existe no banco, sem entidade lógica correspondente",
        "Lógico e Físico": "modelada e existente no banco",
    }.get(bruto, "")

    return f"{bruto} — {explicacao}" if explicacao else bruto


def _verbete(libref: str, tabela: str) -> None:
    """Entidade, descricao e tipo de visao da tabela, quando existem."""
    achados = metadados.da_tabela(_dicionario(), libref, tabela)

    if achados.empty:
        return

    primeiro = achados.iloc[0]
    visao = _tipo_visao(primeiro)

    if primeiro["confianca"] == "exato":
        st.caption(f"**{primeiro['entidade']}**")
        if primeiro["descricao"]:
            st.caption(f":grey[{primeiro['descricao']}]")
        if visao:
            st.caption(f":grey[Tipo de visão: {visao}]")
    else:
        # Verbete que nao e desta tabela com certeza. Dizer de onde veio e
        # essencial: um homonimo em outro schema descreve outra coisa, e
        # apresenta-lo como se fosse desta tabela seria pior do que calar.
        st.caption(
            f"**{primeiro['entidade']}** "
            f":grey[— do modelo {primeiro['modelo']} ({primeiro['confianca']})]"
        )
        if primeiro["descricao"]:
            st.caption(f":grey[{primeiro['descricao']}]")
        if visao:
            st.caption(f":grey[Tipo de visão: {visao}]")

    if len(achados) > 1:
        with st.expander(f"Outros {len(achados) - 1} verbetes com esse nome"):
            st.dataframe(
                achados[
                    ["modelo", "libref", "tabela", "entidade", "descricao",
                     "tipo_visao", "confianca"]
                ],
                use_container_width=True,
                hide_index=True,
            )


def _aba_dados(sas) -> None:
    servidor = st.session_state.get("servidor", "")
    librefs = _librefs_atribuidas(st.session_state.get("relatorio", pd.DataFrame()))

    if not librefs:
        st.info("Nenhuma library atribuída.")
        return

    # ---- barra de topo: recolher e buscar ----
    b1, b2, b3 = st.columns([1, 1, 6])

    b1.button(
        "◧ Libraries",
        on_click=_alternar,
        args=("recolher_libs",),
        use_container_width=True,
        help="Recolher ou expandir o painel de libraries",
    )
    b2.button(
        "◨ Tabelas",
        on_click=_alternar,
        args=("recolher_tabs",),
        use_container_width=True,
        help="Recolher ou expandir o painel de tabelas",
    )

    termo = b3.text_input(
        "Buscar",
        placeholder="Buscar por coluna, tabela ou assunto",
        label_visibility="collapsed",
    )

    if termo:
        achados = cache.buscar_colunas(servidor, termo)
        cobertura = cache.cobertura(servidor)
        indexadas = len(cobertura[cobertura["tipo"] == "colunas"]) if not cobertura.empty else 0

        st.caption(
            f"{len(achados)} resultados — a busca cobre {indexadas} tabelas já lidas, "
            f"de {len(librefs)} libraries atribuídas. Abrir uma tabela a indexa."
        )

        if not achados.empty:
            st.dataframe(achados, use_container_width=True, hide_index=True)
        else:
            st.info(
                "Nada encontrado no que já foi lido. Isso não prova que não existe — "
                "abra a library onde suspeita que esteja."
            )

        _busca_no_dicionario(termo)

        st.divider()

    recolher_libs = st.session_state.get("recolher_libs", False)
    recolher_tabs = st.session_state.get("recolher_tabs", False)

    larguras = [
        1 if recolher_libs else 3,
        1 if recolher_tabs else 4,
        10,
    ]
    painel_libs, painel_tabs, painel_det = st.columns(larguras, gap="medium")

    # ---- painel 1: libraries ----
    with painel_libs:
        if recolher_libs:
            st.caption(f"**{len(librefs)}**")
            st.caption(st.session_state.get("libref", "")[:8])
        else:
            st.caption(f"**Libraries** · {len(librefs)}")

            filtro = st.text_input(
                "Filtrar libraries", placeholder="Filtrar", label_visibility="collapsed"
            )
            visiveis = [l for l in librefs if filtro.upper() in l] if filtro else librefs

            st.radio(
                "Library",
                visiveis,
                key="libref",
                label_visibility="collapsed",
            )

    libref = st.session_state.get("libref") or librefs[0]

    # Hive nao cabe no modelo library -> tabela: sao centenas de
    # schemas dentro de uma libref so. O painel proprio assume a aba.
    if _engine_da(libref) == "hadoop":
        with painel_det:
            _painel_hive(sas, servidor, libref)
        return

    # ---- painel 2: tabelas ----
    with painel_tabs:
        if not recolher_tabs:
            st.caption(f"**Tabelas** · {libref}")

        guardado = cache.ler(servidor, "tabelas", libref) if servidor else None

        c1, c2 = st.columns([3, 1]) if not recolher_tabs else (st.container(), st.container())

        if guardado is None:
            if not recolher_tabs:
                st.caption(":grey[não lida ainda]")
            if st.button("Carregar", key="carregar_tabs", use_container_width=True):
                with st.spinner(f"Lendo {libref}..."):
                    try:
                        catalogo.listar_tabelas(sas, libref, servidor=servidor)
                        st.rerun()
                    except Exception as erro:
                        st.error(f"{type(erro).__name__}: {erro}")
            return

        tabelas = guardado.dados

        if recolher_tabs:
            st.caption(f"**{len(tabelas)}**")
        else:
            st.caption(f":grey[{len(tabelas)} tabelas · lido {guardado.descricao_da_idade()}]")

            if st.button("Reler", key="reler_tabs", use_container_width=True):
                _reler(
                    f"Relendo {libref}...",
                    catalogo.listar_tabelas, sas, libref, servidor=servidor,
                )

            _tabelas_no_oracle(sas, servidor, libref)

            filtro_t = st.text_input(
                "Filtrar tabelas", placeholder="Filtrar", label_visibility="collapsed"
            )
            # Library sem tabela nenhuma existe - schema novo, ou permissao
            # que nao alcanca nada dentro dele. E cache gravado antes da
            # correcao do esquema volta sem coluna alguma. Nos dois casos a
            # tela informa, em vez de quebrar.
            if "memname" not in tabelas.columns:
                st.caption(":grey[nenhuma tabela nesta library]")
                st.caption(
                    ":grey[Se você espera tabelas aqui, use **Reler** — esta "
                    "leitura pode ser de um cache antigo.]"
                )
                return

            nomes = sorted(tabelas["memname"].astype(str))
            visiveis = [n for n in nomes if filtro_t.upper() in n.upper()] if filtro_t else nomes

            # Os dois casos diziam a mesma coisa, e so um deles fala de
            # filtro. "Nenhuma tabela com esse filtro" sem filtro nenhum manda
            # a pessoa procurar o que digitou errado, quando o que houve foi a
            # library ter voltado vazia do servidor.
            if not nomes:
                st.caption(":grey[a library foi lida e não tem tabela nenhuma]")
                st.caption(
                    ":grey[Pode ser permissão que não alcança o conteúdo, schema "
                    "vazio, ou engine que não lista membros por `dictionary.members`. "
                    "Use **Reler** para conferir.]"
                )
                return

            if not visiveis:
                st.caption(f":grey[nenhuma das {len(nomes)} tabelas casa com esse filtro]")
                return

            st.radio(
                "Tabela",
                visiveis,
                key="tabela",
                label_visibility="collapsed",
            )

    tabela = st.session_state.get("tabela")

    if not tabela:
        return

    # ---- painel 3: detalhe ----
    with painel_det:
        _detalhe(sas, servidor, libref, tabela)


def _engine_da(libref: str) -> str:
    """A engine com que a library foi atribuída, segundo o relatório."""
    relatorio = st.session_state.get("relatorio", pd.DataFrame())

    if relatorio.empty or "engine" not in relatorio.columns:
        return ""

    linha = relatorio[relatorio["libref"].astype(str).str.upper() == libref.upper()]

    return str(linha.iloc[0]["engine"]).lower() if not linha.empty else ""


def _painel_hive(sas, servidor: str, libref: str) -> bool:
    """
    A navegação do Hive, que não cabe no modelo de library → tabela.

    Devolve True quando assumiu o painel — o caminho normal não desenha
    por cima.

    O LIBNAME do Hadoop fixa um schema, e aqui há centenas. O schema que
    ele aponta (`hive_m4e`) está vazio: o SAS conecta, lê a versão do Hive
    e não encontra membro nenhum. Então a navegação não passa pelo
    catálogo do SAS — pergunta ao próprio Hive, como no Oracle.
    """
    if _engine_da(libref) != "hadoop":
        return False

    st.caption(
        ":grey[Library Hive. A navegação não usa o catálogo do SAS: o "
        "`LIBNAME` aponta para um schema só, e aqui existem centenas.]"
    )

    guardado = cache.ler(servidor, "hive", f"{libref.upper()}_databases") if servidor else None

    if guardado is None:
        if st.button("Ler os schemas do Hive", key=f"hive_db_{libref}"):
            with st.spinner("Consultando SHOW DATABASES..."):
                try:
                    hive.listar_databases(sas, libref, servidor=servidor)
                    st.rerun()
                except Exception as erro:
                    st.error(f"{type(erro).__name__}: {erro}")
        return True

    todos = [str(d) for d in guardado.dados[guardado.dados.columns[0]]] if len(
        guardado.dados.columns
    ) else []

    c1, c2 = st.columns([2, 1])

    termo = c1.text_input(
        "Filtrar schema",
        key=f"hive_filtro_{libref}",
        placeholder="db2, glebas, inventario...",
        help=f"{len(todos)} schemas visíveis.",
    )

    visiveis = hive.procurar(todos, termo)

    if c2.button("Reler schemas", key=f"hive_reler_{libref}", use_container_width=True):
        _reler(
            "Consultando SHOW DATABASES...",
            hive.listar_databases, sas, libref, servidor=servidor,
        )

    if not visiveis:
        st.caption(f":grey[nenhum dos {len(todos)} schemas casa com esse filtro]")
        return True

    database = st.selectbox(
        f"Schema ({len(visiveis)} de {len(todos)})",
        visiveis,
        key=f"hive_db_sel_{libref}",
    )

    _tabelas_hive(sas, servidor, libref, database)

    return True


def _tabelas_hive(sas, servidor: str, libref: str, database: str) -> None:
    """As tabelas de um schema, e a consulta de uma delas."""
    chave = f"{libref.upper()}_{database.lower()}"
    guardado = cache.ler(servidor, "hive", chave) if servidor else None

    if guardado is None:
        if st.button(f"Ler tabelas de `{database}`", key=f"hive_tabs_{libref}_{database}"):
            with st.spinner(f"Consultando SHOW TABLES IN {database}..."):
                try:
                    hive.listar_tabelas(sas, libref, database, servidor=servidor)
                    st.rerun()
                except Exception as erro:
                    st.error(f"{type(erro).__name__}: {erro}")
        return

    tabelas = (
        [str(t) for t in guardado.dados[guardado.dados.columns[0]]]
        if len(guardado.dados.columns)
        else []
    )

    if not tabelas:
        st.caption(
            f":grey[o schema `{database}` respondeu e não tem tabela nenhuma — "
            "foi o que aconteceu com `hive_m4e`]"
        )
        return

    tabela = st.selectbox(
        f"Tabela ({len(tabelas)})", sorted(tabelas), key=f"hive_tab_{libref}_{database}"
    )

    _detalhe_hive(sas, servidor, libref, database, tabela)


def _detalhe_hive(sas, servidor: str, libref: str, database: str, tabela: str) -> None:
    """Colunas de uma tabela do Hive, e a consulta com limite."""
    st.markdown(f"##### `{database}.` **{tabela}**")

    chave = f"{libref.upper()}_{database.lower()}_{tabela.lower()}"[:64]
    guardado = cache.ler(servidor, "hive", chave) if servidor else None

    if guardado is None:
        if st.button("Ler colunas", key=f"hive_col_{database}_{tabela}", type="primary"):
            with st.spinner(f"Consultando DESCRIBE {database}.{tabela}..."):
                try:
                    hive.listar_colunas(sas, libref, database, tabela, servidor=servidor)
                    st.rerun()
                except Exception as erro:
                    st.error(f"{type(erro).__name__}: {erro}")
        return

    colunas = guardado.dados

    if "name" not in colunas.columns or colunas.empty:
        st.caption(":grey[o DESCRIBE não devolveu colunas]")
        return

    st.dataframe(colunas, use_container_width=True, hide_index=True, height=240)

    todas = [str(c) for c in colunas["name"]]

    escolhidas = st.multiselect(
        "Colunas (vazio = todas)",
        todas,
        key=f"hive_sel_{database}_{tabela}",
    )

    c1, c2, c3 = st.columns([2, 1, 2])

    tudo = c2.toggle("Tudo", key=f"hive_tudo_{database}_{tabela}", help="Sem LIMIT.")
    linhas = c1.number_input(
        "Linhas", 1, 1_000_000, hive.LIMITE_PADRAO, 100,
        key=f"hive_n_{database}_{tabela}",
        disabled=tudo,
        label_visibility="collapsed",
    )

    chave_res = f"hive_{database}_{tabela}"

    if c3.button("Consultar no Hive", key=f"hive_go_{database}_{tabela}",
                 use_container_width=True):
        comeco = time.monotonic()

        with st.spinner("Consultando o Hive..."):
            try:
                limite = None if tudo else int(linhas)
                sql = hive.sql_consulta(
                    libref, database, tabela, escolhidas or None, limite=limite
                )

                with _registrando(
                    "Hive", f"{database}.{tabela}",
                    colunas=escolhidas, limite=limite, sql=sql,
                ) as consulta:
                    dados = hive.executar_sql(sas, sql)
                    consulta.linhas = len(dados)

                _guardar(chave_res, dados=dados, sql=sql, tempo=_decorrido(comeco))
            except Exception as erro:
                st.error(f"{type(erro).__name__}: {erro}  ·  {_decorrido(comeco)}")
                return

    resultado = _resultado(chave_res)

    if resultado is None:
        return

    dados, tempo = resultado["dados"], resultado["tempo"]

    with st.expander("SQL executado"):
        st.code(resultado["sql"], language="sql")

    if dados.empty:
        st.warning(f"Consulta concluída em {tempo}, sem nenhuma linha.")
        return

    st.success(f"{len(dados)} linhas, {len(dados.columns)} colunas · {tempo}.")
    st.dataframe(dados, use_container_width=True, hide_index=True, height=300)

    _qualidade_da_geometria(dados, chave_res)
    _baixar(dados, f"{database}_{tabela}", chave_res)


def _colunas_no_oracle(sas, servidor: str, libref: str, tabela: str, do_sas) -> None:
    """
    A tabela como o Oracle a vê, quando a library é Oracle.

    Existe por uma diferença concreta: o SAS omite colunas de tipo de
    objeto - MDSYS.SDO_GEOMETRY, no caso desta base - sem erro e sem nota
    no log. Quem olha só pela lista do PROC CONTENTS conclui que o dado não
    existe, quando ele existe e apenas não atravessa.
    """
    if _engine_da(libref) != "oracle":
        return

    st.divider()
    st.caption("**No Oracle**")

    guardado = cache.ler(servidor, "colunas_oracle", f"{libref}.{tabela}") if servidor else None

    if guardado is None:
        st.caption(
            ":grey[O SAS não traz colunas de tipo de objeto, como geometria. "
            "Leia o catálogo do Oracle para ver a tabela inteira.]"
        )

        if st.button("Ler do Oracle", key=f"ora_{libref}_{tabela}"):
            with st.spinner("Consultando ALL_TAB_COLUMNS..."):
                try:
                    oracle.listar_colunas(sas, libref, tabela, servidor=servidor)
                    st.rerun()
                except Exception as erro:
                    st.error(f"{type(erro).__name__}: {erro}")
        return

    colunas = guardado.dados
    faltando = oracle.ocultas(colunas)

    c1, c2, c3 = st.columns([1, 1, 1])
    c1.metric("Colunas no Oracle", len(colunas))
    c2.metric("Chegam ao SAS", len(colunas) - len(faltando))

    if c3.button("Reler do Oracle", key=f"ora_re_{libref}_{tabela}", use_container_width=True):
        _reler(
            "Consultando ALL_TAB_COLUMNS...",
            oracle.listar_colunas, sas, libref, tabela, servidor=servidor,
        )

    if not faltando.empty:
        nomes = ", ".join(faltando["name"])
        st.warning(
            f"{len(faltando)} coluna(s) que o SAS não traz pela LIBNAME: {nomes}. "
            f"Elas existem na tabela — só não atravessam, porque o tipo não tem "
            f"equivalente no SAS. Para usá-las, a consulta precisa ser "
            f"pass-through, como no modelo `consulta_car`."
        )

        for _, linha in faltando.iterrows():
            if linha["conversao"]:
                st.caption(f":grey[{linha['name']} — no SELECT do pass-through:]")
                st.code(linha["conversao"], language="sql")

    st.dataframe(
        colunas[["ordem", "name", "tipo", "nulo", "no_sas", "comentario"]],
        use_container_width=True,
        hide_index=True,
        height=300,
        column_config={
            "no_sas": st.column_config.CheckboxColumn(
                "chega ao SAS", help="Desmarcada: só por pass-through."
            ),
            "nulo": st.column_config.CheckboxColumn("aceita nulo"),
            "comentario": st.column_config.TextColumn("comentário", width="large"),
        },
    )

    # O nome no SAS e o nome no Oracle podem divergir por truncamento em 32
    # caracteres; e uma diferenca que so aparece comparando as duas listas.
    if do_sas is not None and not do_sas.empty:
        no_sas = {str(n).upper() for n in do_sas["name"]}
        so_no_oracle = [
            n for n, ok in zip(colunas["name"], colunas["no_sas"])
            if ok and str(n).upper() not in no_sas
        ]

        if so_no_oracle:
            st.caption(
                ":grey[Existem no Oracle e não apareceram na leitura do SAS, "
                "apesar de o tipo ser suportado: " + ", ".join(so_no_oracle) + ". "
                "Vale reler as colunas pelo SAS antes de concluir algo.]"
            )


def _consulta_oracle(sas, servidor: str, libref: str, tabela: str) -> None:
    """
    Consulta por pass-through, para ver o que a LIBNAME não traz.

    O SQL roda dentro do Oracle, que converte a geometria para WKT antes
    de entregar ao SAS. É o mesmo caminho do modelo `consulta_car`, e a
    única forma de ver essas colunas sem sair do app.
    """
    if _engine_da(libref) != "oracle":
        return

    guardado = cache.ler(servidor, "colunas_oracle", f"{libref}.{tabela}") if servidor else None

    if guardado is None:
        st.info(
            "Esta é uma tabela Oracle. Leia o catálogo do Oracle na aba "
            "**Colunas** para consultar por pass-through — é o que permite "
            "trazer geometria e outros tipos que a LIBNAME não carrega."
        )
        return

    catalogo_ora = guardado.dados
    faltando = oracle.ocultas(catalogo_ora)

    st.caption("**Consulta por pass-through (roda dentro do Oracle)**")

    if not faltando.empty:
        st.caption(
            ":grey[Só por aqui aparecem: " + ", ".join(faltando["name"]) + ". "
            "A geometria vem convertida para WKT.]"
        )

    todas = [str(n) for n in catalogo_ora["name"]]
    # As que a LIBNAME nao traz vem marcadas ja na escolha - sao o motivo
    # de esta consulta existir, entao entram pre-selecionadas
    padrao = [str(n) for n in faltando["name"]][:1] + [
        str(n) for n in catalogo_ora[oracle.como_bool(catalogo_ora["no_sas"])]["name"]
    ][:5]

    escolhidas = st.multiselect(
        "Colunas",
        todas,
        default=padrao,
        key=f"ora_cons_cols_{libref}_{tabela}",
        format_func=lambda n: (
            f"{n} ⚑" if n in set(faltando["name"].astype(str)) else n
        ),
        help="As marcadas com ⚑ não chegam pela LIBNAME.",
    )

    prefixo = f"fora_{libref}_{tabela}"
    condicoes: list[str] = []

    for ordem, chave in enumerate(list(_linhas(prefixo)), start=1):
        with st.container(border=True):
            _barra_da_linha(prefixo, chave, f"Filtro {ordem}")

            f1, f2, f3 = st.columns([2, 2, 3])

            coluna_f = f1.selectbox("Coluna", todas, key=f"{prefixo}_col_{chave}")

            operador = f2.selectbox(
                "Condição", list(oracle.OPERADORES), key=f"{prefixo}_op_{chave}",
            )

            tipo_ora = str(
                catalogo_ora[catalogo_ora["name"].astype(str) == coluna_f].iloc[0]["tipo"]
            ).upper()
            tipo = (
                "numero" if tipo_ora.startswith(("NUMBER", "FLOAT"))
                else "data" if tipo_ora.startswith(("DATE", "TIMESTAMP"))
                else "texto"
            )
            f1.caption(f":grey[{tipo}]")

            valor = None

            if oracle.OPERADORES[operador] not in oracle.SEM_VALOR:
                valor = f3.text_input(
                    "Valor",
                    key=f"{prefixo}_v_{chave}",
                    help="Datas em AAAA-MM-DD. Lista separada por vírgula.",
                )

            if valor or oracle.OPERADORES[operador] in oracle.SEM_VALOR:
                try:
                    condicoes.append(oracle.condicao(coluna_f, operador, valor, tipo))
                except oracle.ConsultaOracleInvalida as erro:
                    st.error(str(erro))

    if st.button("Adicionar filtro", key=f"{prefixo}_add"):
        _acrescentar_linha(prefixo)
        st.rerun()

    if condicoes:
        st.caption(":grey[Condições: " + " e ".join(condicoes) + "]")

    c1, c2, c3 = st.columns([2, 1, 2])

    tudo = c2.toggle("Tudo", key=f"ora_cons_tudo_{libref}_{tabela}")
    linhas = c1.number_input(
        "Linhas", 1, 1_000_000, 100, 100,
        key=f"ora_cons_n_{libref}_{tabela}",
        disabled=tudo,
        label_visibility="collapsed",
    )

    chave = f"ora_{libref}_{tabela}"

    if c3.button("Consultar no Oracle", key=f"ora_cons_go_{libref}_{tabela}",
                 use_container_width=True, disabled=not escolhidas):
        comeco = time.monotonic()

        with st.spinner("Consultando o Oracle..."):
            try:
                limite = None if tudo else int(linhas)
                sql = oracle.montar_consulta(
                    libref, tabela, catalogo_ora, escolhidas,
                    condicoes=condicoes, limite=limite,
                )

                with _registrando(
                    "Oracle", f"{libref}.{tabela}", colunas=escolhidas,
                    filtros=" e ".join(condicoes), limite=limite, sql=sql,
                ) as consulta:
                    dados = oracle.executar_sql(sas, sql)
                    consulta.linhas = len(dados)

                _guardar(chave, dados=dados, sql=sql, tempo=_decorrido(comeco))
            except Exception as erro:
                st.error(f"{type(erro).__name__}: {erro}  ·  {_decorrido(comeco)}")
                return

    guardado = _resultado(chave)

    if guardado is None:
        return

    dados, tempo = guardado["dados"], guardado["tempo"]

    with st.expander("SQL executado"):
        st.code(guardado["sql"], language="sql")

    if dados.empty:
        st.warning(f"Consulta concluída em {tempo}, sem nenhuma linha.")
        return

    st.success(f"{len(dados)} linhas, {len(dados.columns)} colunas · {tempo}.")
    st.dataframe(dados, use_container_width=True, hide_index=True, height=320)

    # a conferencia vem ANTES do download, que e o unico momento em que
    # ela ainda pode evitar alguem levar embora um arquivo quebrado
    _qualidade_da_geometria(dados, chave)
    _baixar(dados, f"{libref}_{tabela}_oracle", f"ora_cons_{libref}_{tabela}")


def _tabelas_no_oracle(sas, servidor: str, libref: str) -> None:
    """
    As tabelas do schema, do catálogo do Oracle.

    O LIBNAME mostra o que a engine resolveu expor; ALL_TABLES mostra o que
    o usuário alcança. A diferença aparece quando há view, tabela de outro
    schema acessível por sinônimo, ou objeto que a engine não mapeia.
    """
    if _engine_da(libref) != "oracle":
        return

    with st.expander("Tabelas segundo o catálogo do Oracle"):
        guardado = cache.ler(servidor, "tabelas_oracle", libref) if servidor else None

        if guardado is None:
            if st.button("Ler do Oracle", key=f"ora_tabs_{libref}"):
                with st.spinner("Consultando ALL_TABLES..."):
                    try:
                        oracle.listar_tabelas(sas, libref, servidor=servidor)
                        st.rerun()
                    except Exception as erro:
                        st.error(f"{type(erro).__name__}: {erro}")
            return

        st.dataframe(guardado.dados, use_container_width=True, hide_index=True, height=260)


def _detalhe(sas, servidor: str, libref: str, tabela: str) -> None:
    """Painel direito: colunas, filtros, volume e extração."""
    st.markdown(f"##### `{libref}.` **{tabela}**")

    _verbete(libref, tabela)

    guardado = cache.ler(servidor, "colunas", f"{libref}.{tabela}") if servidor else None

    if guardado is None:
        st.caption(":grey[colunas não lidas ainda]")

        if st.button("Ler colunas", type="primary"):
            with st.spinner("Lendo..."):
                try:
                    catalogo.listar_colunas(sas, libref, tabela, servidor=servidor)
                    st.rerun()
                except Exception as erro:
                    st.error(f"{type(erro).__name__}: {erro}")
        return

    colunas = guardado.dados

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Colunas", len(colunas))
    m2.metric("Registros", f"{st.session_state.get('estimativa'):,}".replace(",", ".")
              if st.session_state.get("estimativa") is not None else "—")
    m3.metric("Lido", guardado.descricao_da_idade())

    if m4.button("Reler colunas", use_container_width=True):
        _reler(
            "Lendo...",
            catalogo.listar_colunas, sas, libref, tabela, servidor=servidor,
        )

    if colunas.empty:
        st.info(
            "O SAS leu esta tabela e não devolveu nenhuma coluna. Ela pode ter "
            "sido criada vazia, ou estar incompleta. Use **Reler colunas** para "
            "conferir."
        )
        _colunas_no_oracle(sas, servidor, libref, tabela, colunas)
        _consulta_oracle(sas, servidor, libref, tabela)
        return

    aba_col, aba_consulta = st.tabs(["Colunas", "Consultar"])

    with aba_col:
        st.dataframe(colunas, use_container_width=True, hide_index=True, height=340)
        _colunas_no_oracle(sas, servidor, libref, tabela, colunas)

    with aba_consulta:
        todas = colunas["name"].astype(str).tolist()

        escolhidas = st.multiselect(
            "Colunas a trazer (vazio = todas)",
            todas,
            help="Selecionar só o necessário reduz a transferência do SAS para o Python.",
        )

        tipos = {
            str(l["name"]): tipo_da_coluna(str(l.get("type", "")), str(l.get("format", "")))
            for _, l in colunas.iterrows()
        }

        prefixo = f"fsas_{libref}_{tabela}"
        filtros: list[Filtro] = []

        for ordem, chave in enumerate(list(_linhas(prefixo)), start=1):
            with st.container(border=True):
                _barra_da_linha(prefixo, chave, f"Filtro {ordem}")

                f1, f2, f3, f4 = st.columns([2, 2, 2, 2])

                coluna = f1.selectbox("Coluna", todas, key=f"{prefixo}_col_{chave}")
                tipo = tipos.get(coluna, "texto")
                f1.caption(f":grey[{tipo}]")

                operador = f2.selectbox(
                    "Condição", list(operadores_para(tipo)),
                    key=f"{prefixo}_op_{chave}",
                )
                bruto = operadores_para(tipo)[operador]

                valor = final = None

                if bruto not in ("is null", "is not null"):
                    if tipo == "data":
                        valor = f3.date_input(
                            "Valor", value=date.today(), key=f"{prefixo}_v_{chave}",
                        )
                        if bruto == "between":
                            final = f4.date_input(
                                "Até", value=date.today(), key=f"{prefixo}_f_{chave}",
                            )
                    elif bruto == "in":
                        valor = f3.text_area(
                            "Valores", key=f"{prefixo}_v_{chave}", height=68,
                        )
                    else:
                        valor = f3.text_input("Valor", key=f"{prefixo}_v_{chave}")
                        if bruto == "between":
                            final = f4.text_input("Até", key=f"{prefixo}_f_{chave}")

                filtros.append(Filtro(coluna, tipo, operador, valor, final))

        if st.button("Adicionar filtro", key=f"{prefixo}_add"):
            _acrescentar_linha(prefixo)
            st.rerun()

        try:
            onde = montar_where(filtros)
        except (FiltroInvalido, NomeInvalido) as erro:
            st.error(str(erro))
            onde = None

        if onde is not None:
            st.code(f"where {onde}" if onde else "-- sem filtro: a tabela inteira --",
                    language="sql")

        e1, e2, e3 = st.columns([1, 1, 2])

        if e1.button("Estimar volume", use_container_width=True, disabled=onde is None):
            with st.spinner("Contando no SAS..."):
                try:
                    st.session_state.estimativa = catalogo.contar_registros(
                        sas, libref, tabela, onde or ""
                    )
                    st.rerun()
                except Exception as erro:
                    st.error(f"{type(erro).__name__}: {erro}")

        estimativa = st.session_state.get("estimativa")

        if estimativa is not None and estimativa > LIMITE_AVISO:
            st.warning(
                f"{estimativa:,}".replace(",", ".")
                + " registros. Acrescente filtros ou reduza as colunas antes de extrair."
            )

        modo = e2.radio("Extração", ["Amostra", "Tudo"], horizontal=True)
        limite = int(e3.number_input("Linhas", 1, 100_000, 100)) if modo == "Amostra" else None

        chave_ext = f"ext_{libref}_{tabela}"

        if st.button("Extrair", type="primary", disabled=onde is None):
            with _esperando("captura", f"Extraindo {libref}.{tabela}"):
                try:
                    pedido = {
                        "libref": libref, "tabela": tabela,
                        "colunas": escolhidas or None,
                        "onde": onde or "", "limite": limite,
                        "colunas_filtro": [f.coluna for f in filtros] or None,
                    }

                    with _registrando(
                        "SAS", f"{libref}.{tabela}", colunas=escolhidas,
                        filtros=onde or "", limite=limite,
                        sql=catalogo.sql_equivalente(**pedido), repetir=pedido,
                    ) as consulta:
                        dados = catalogo.extrair(sas, **pedido)
                        consulta.linhas = len(dados)

                    _guardar(chave_ext, dados=dados)
                except Exception as erro:
                    st.error(f"{type(erro).__name__}: {erro}")

        extraido = _resultado(chave_ext)

        if extraido is not None:
            dados = extraido["dados"]
            st.success(f"{len(dados)} registros, {len(dados.columns)} colunas.")
            st.dataframe(dados, use_container_width=True, hide_index=True)
            _qualidade_da_geometria(dados, chave_ext)
            _baixar(dados, f"{libref}_{tabela}", chave_ext)

        st.divider()
        _consulta_oracle(sas, servidor, libref, tabela)


with aba_dados:
    _aba_dados(sas)




# ============================================================
# CRIAR MODELO
# ============================================================

EXEMPLO_JUNCAO = {
    "interna": "só o que casa dos dois lados; sem par, a linha some",
    "todas da esquerda": "tudo da esquerda; sem par, as colunas da direita vêm vazias",
    "todas da direita": "tudo da direita; sem par, as colunas da esquerda vêm vazias",
    "todas dos dois lados": "tudo dos dois lados, casando o que der",
}

# Duas tabelinhas de brinquedo, com uma chave que casa em parte: 20 e 30
# estao nas duas, 10 so na esquerda, 40 so na direita. E o minimo que
# mostra a diferenca entre os quatro tipos - com chaves que casam todas,
# os quatro dao o mesmo resultado, que e justamente o que engana.
_DEMO_ESQ = pd.DataFrame({"chave": [10, 20, 30], "esquerda": ["A", "B", "C"]})
_DEMO_DIR = pd.DataFrame({"chave": [20, 30, 40], "direita": ["X", "Y", "Z"]})

_DEMO_COMO = {
    "interna": "inner",
    "todas da esquerda": "left",
    "todas da direita": "right",
    "todas dos dois lados": "outer",
}


def _demonstrar_juncao(tipo: str) -> None:
    """
    Mostra, com dados de brinquedo, o que aquele tipo de junção faz.

    Vale mais que a definição: o efeito que importa - linha que some, ou
    coluna que vem vazia - aparece no resultado, não no nome.
    """
    with st.expander(f"Como fica: {tipo}"):
        c1, c2, c3 = st.columns(3)

        c1.caption("Esquerda")
        c1.dataframe(_DEMO_ESQ, hide_index=True, use_container_width=True)

        c2.caption("Direita")
        c2.dataframe(_DEMO_DIR, hide_index=True, use_container_width=True)

        resultado = _DEMO_ESQ.merge(
            _DEMO_DIR, on="chave", how=_DEMO_COMO.get(tipo, "inner")
        ).sort_values("chave")

        c3.caption(f"Resultado · {len(resultado)} linhas")
        c3.dataframe(resultado, hide_index=True, use_container_width=True)


def _rascunho() -> rascunho.Rascunho:
    """O rascunho da sessao. Nasce vazio e sobrevive a navegacao."""
    if "rascunho" not in st.session_state:
        st.session_state.rascunho = rascunho.Rascunho()

    return st.session_state.rascunho


def _trocar_montagem(nova: rascunho.Rascunho) -> None:
    """
    Poe outra montagem no lugar da atual, sem nada da anterior por cima.

    Filtros, amostra e os campos de cada tabela vivem fora do rascunho. Os
    campos tem a montagem na chave - ver _da_montagem - porque o alias se
    repete: o t1 de um modelo herdaria as colunas do t1 do outro.
    """
    st.session_state.rascunho = nova
    st.session_state["linhas_nf"] = []
    st.session_state.filtro_por_chave = {}
    st.session_state.montagem = st.session_state.get("montagem", 0) + 1
    st.session_state.pop("res_amostra", None)
    st.session_state.pop("res_geo_amostra_modelo", None)


def _da_montagem(campo: str) -> str:
    """Chave de um campo que so vale para a montagem atual."""
    return f"{campo}_m{st.session_state.get('montagem', 0)}"


def _colunas_de(servidor: str, libref: str, tabela: str) -> pd.DataFrame | None:
    """
    As colunas em cache, ou None quando nao ha o que usar.

    Quadro sem a coluna "name" conta como nao lido, e nao como lido vazio:
    quem chama trata None oferecendo o botao de ler, que e o que resolve.
    Devolver o quadro inutil so empurraria o KeyError para a frente.
    """
    guardado = cache.ler(servidor, "colunas", f"{libref}.{tabela}") if servidor else None

    if guardado is None or "name" not in guardado.dados.columns:
        return None

    return guardado.dados


def _acrescentar_tabela(sas, servidor: str, librefs: list[str]) -> None:
    """
    Escolher library, tabela e colunas, e por no rascunho.

    Le do cache, nao do servidor: a tabela precisa ter sido aberta uma vez
    na aba Consultar dados. E deliberado - montar modelo em cima de uma
    tabela que ninguem olhou e como escrever SQL de cabeca.
    """
    c1, c2 = st.columns(2)

    libref = c1.selectbox("Library", librefs, key="nova_lib")

    guardado = cache.ler(servidor, "tabelas", libref) if servidor else None

    if guardado is None:
        c2.caption(":grey[tabelas não lidas]")
        st.info(
            f"A library `{libref}` ainda não foi lida. Abra-a em **Consultar dados** "
            f"uma vez; daqui em diante ela fica no cache."
        )
        return

    if "memname" not in guardado.dados.columns:
        c2.caption(":grey[sem tabelas]")
        st.info(
            f"A library `{libref}` não tem tabela nenhuma na leitura em cache. "
            f"Releia-a em **Consultar dados** antes de usá-la aqui."
        )
        return

    nomes = sorted(guardado.dados["memname"].astype(str))
    tabela = c2.selectbox("Tabela", nomes, key="nova_tab")

    # o verbete aparece na hora de escolher, nao depois de acrescentar:
    # e aqui que ele evita levar a tabela errada para dentro do modelo
    _verbete(libref, tabela)

    if _acrescentar_oracle(sas, servidor, libref, tabela):
        return

    colunas = _colunas_de(servidor, libref, tabela)

    if colunas is None:
        st.caption(":grey[colunas não lidas ainda]")

        if st.button("Ler colunas", key="ler_col_nova"):
            with st.spinner(f"Lendo {libref}.{tabela}..."):
                try:
                    catalogo.listar_colunas(sas, libref, tabela, servidor=servidor)
                    st.rerun()
                except Exception as erro:
                    st.error(f"{type(erro).__name__}: {erro}")
        return

    todas = [str(c) for c in colunas["name"]]

    escolhidas = st.multiselect(
        "Colunas (vazio = todas)",
        todas,
        key="novas_colunas",
        help="Escolher só o necessário reduz o volume e deixa a saída legível.",
    )

    if st.button("Acrescentar ao modelo", type="primary", use_container_width=True):
        alias = _rascunho().acrescentar(libref, tabela, escolhidas)
        st.session_state.pop("novas_colunas", None)
        st.toast(f"{libref}.{tabela} entrou como {alias}")
        st.rerun()


def _acrescentar_oracle(sas, servidor: str, libref: str, tabela: str) -> bool:
    """
    O caminho da tabela Oracle trazida por pass-through.

    Devolve True quando assumiu a escolha das colunas, para o caminho
    normal não desenhar por cima.

    Vale a pena mesmo sem geometria: o catálogo do Oracle é a lista
    completa, e a da LIBNAME pode estar faltando coluna sem avisar.
    """
    if _engine_da(libref) != "oracle":
        return False

    guardado = cache.ler(servidor, "colunas_oracle", f"{libref}.{tabela}") if servidor else None

    if guardado is None:
        st.caption(":grey[library Oracle — catálogo não lido]")

        if st.button("Ler catálogo do Oracle", key="ora_cat_novo"):
            with st.spinner(f"Lendo {libref}.{tabela} no Oracle..."):
                try:
                    oracle.listar_colunas(sas, libref, tabela, servidor=servidor)
                    st.rerun()
                except Exception as erro:
                    st.error(f"{type(erro).__name__}: {erro}")
        return True

    catalogo_ora = guardado.dados
    faltando = set(oracle.ocultas(catalogo_ora)["name"].astype(str))

    st.caption(
        ":grey[Tabela Oracle. Ela é trazida por pass-through numa etapa "
        "própria, antes da consulta — é o que permite incluir geometria, "
        "convertida para WKT.]"
    )

    escolhidas = st.multiselect(
        "Colunas",
        [str(n) for n in catalogo_ora["name"]],
        key="novas_colunas_ora",
        format_func=lambda n: f"{n} ⚑" if n in faltando else n,
        help="As marcadas com ⚑ só existem por pass-through.",
    )

    if st.button(
        "Acrescentar ao modelo", type="primary", use_container_width=True,
        disabled=not escolhidas,
    ):
        try:
            alias = _rascunho().acrescentar_oracle(
                libref, tabela, catalogo_ora, escolhidas
            )
        except rascunho.RascunhoInvalido as erro:
            st.error(str(erro))
            return True

        st.session_state.pop("novas_colunas_ora", None)
        st.toast(f"{libref}.{tabela} entrou como {alias}, via pass-through")
        st.rerun()

    return True


def _painel_fontes(servidor: str) -> None:
    """As tabelas ja no rascunho: alterar colunas, remover."""
    r = _rascunho()

    if not r.fontes:
        st.caption(":grey[Nenhuma tabela ainda.]")
        return

    for alias, fonte in list(r.fontes.items()):
        with st.container(border=True):
            c1, c2 = st.columns([5, 1])
            c1.markdown(f"`{alias}` · **{fonte.libref}.{fonte.tabela}**")

            if c2.button("Remover", key=f"rm_{alias}", use_container_width=True):
                r.remover(alias)
                st.rerun()

            if fonte.via_oracle:
                # Sem multiselect aqui de proposito: as colunas desta fonte
                # sao os nomes DEPOIS da conversao, e cada uma tem uma
                # expressao de SELECT por tras. Editar pela lista do SAS
                # separaria os nomes das expressoes e o pass-through sairia
                # errado. Para mudar, remove-se e acrescenta-se de novo.
                c1.caption(":grey[via pass-through do Oracle]")
                st.caption(":grey[" + ", ".join(fonte.colunas) + "]")
                continue

            colunas = _colunas_de(servidor, fonte.libref, fonte.tabela)
            todas = [str(c) for c in colunas["name"]] if colunas is not None else fonte.colunas

            fonte.colunas = st.multiselect(
                "Colunas (vazio = todas)",
                todas,
                default=[c for c in fonte.colunas if c in todas],
                key=_da_montagem(f"cols_{alias}"),
                label_visibility="collapsed",
            )


def _painel_ligacoes(servidor: str) -> None:
    """
    Como cada tabela se liga as anteriores.

    Uma linha por tabela a partir da segunda. Tabela sem ligacao nao passa
    em montar_sql - e essa e a trava contra produto cartesiano acidental,
    o defeito que existia na query raiz do projeto Enterprise Guide.
    """
    r = _rascunho()
    aliases = list(r.fontes)

    if len(aliases) < 2:
        return

    st.markdown("##### Ligações")

    novas: list[juncao.Ligacao] = []

    for alias in aliases[1:]:
        # Qualquer outra tabela, e nao so as acrescentadas antes desta. A
        # ordem do FROM e decidida por juncao._ordem, que resolve sozinho
        # quem entra primeiro; obrigar a ligar com uma anterior seria uma
        # restricao da tela, nao do SQL - e impediria juncoes legitimas,
        # como ligar a terceira tabela com a quarta.
        outras = [a for a in aliases if a != alias]
        atual = next(
            (l for l in r.ligacoes if l.direita == alias),
            juncao.Ligacao(esquerda=outras[0], direita=alias),
        )

        fonte = r.fontes[alias]

        with st.container(border=True):
            c1, c2, c3 = st.columns([1, 2, 2])

            c1.markdown(f"`{alias}`")
            c1.caption(f":grey[{fonte.tabela}]")

            esquerda = c2.selectbox(
                "Liga com",
                outras,
                index=outras.index(atual.esquerda) if atual.esquerda in outras else 0,
                key=_da_montagem(f"lig_esq_{alias}"),
                format_func=lambda a: f"{a} · {r.fontes[a].tabela}",
            )

            tipos = list(juncao.TIPOS_JUNCAO)
            tipo = c3.selectbox(
                "Tipo",
                tipos,
                index=tipos.index(atual.tipo) if atual.tipo in tipos else 0,
                key=_da_montagem(f"lig_tipo_{alias}"),
            )

            c3.caption(f":grey[{EXEMPLO_JUNCAO.get(tipo, '')}]")
            _demonstrar_juncao(tipo)

            cols_e = _colunas_de(servidor, r.fontes[esquerda].libref, r.fontes[esquerda].tabela)
            cols_d = _colunas_de(servidor, fonte.libref, fonte.tabela)

            # Tabela nao lida nesta maquina - modelo que veio de outra: as
            # unicas colunas conhecidas sao as da propria ligacao. Uma lista
            # vazia aqui apagaria a ligacao so por abrir o modelo.
            nomes_e = (
                [str(c) for c in cols_e["name"]] if cols_e is not None
                else [e for e, _ in atual.pares] if esquerda == atual.esquerda else []
            )
            nomes_d = (
                [str(c) for c in cols_d["name"]] if cols_d is not None
                else [d for _, d in atual.pares]
            )

            p1, p2 = st.columns(2)
            padrao_e = [e for e, _ in atual.pares if e in nomes_e]
            padrao_d = [d for _, d in atual.pares if d in nomes_d]

            chaves_e = p1.multiselect(
                f"Colunas de {esquerda}", nomes_e, default=padrao_e, key=_da_montagem(f"lig_ce_{alias}")
            )
            chaves_d = p2.multiselect(
                f"Colunas de {alias}", nomes_d, default=padrao_d, key=_da_montagem(f"lig_cd_{alias}")
            )

            cruzamento = st.checkbox(
                "Cruzamento total (sem condição)",
                value=atual.cruzamento_total,
                key=_da_montagem(f"lig_cross_{alias}"),
                help=(
                    "Cada linha de uma tabela com todas as da outra. Marque só "
                    "se for mesmo o que quer - é o erro que mais passa despercebido."
                ),
            )

            pares = list(zip(chaves_e, chaves_d))

            if len(chaves_e) != len(chaves_d) and not cruzamento:
                st.warning(
                    "Escolha o mesmo número de colunas dos dois lados: elas são "
                    "comparadas na ordem, uma a uma."
                )

            ligacao = juncao.Ligacao(esquerda, alias, pares, tipo, cruzamento)
            novas.append(ligacao)

            avisos = juncao.verificar_tipos(servidor, r.fontes, [ligacao])

            for aviso in avisos:
                st.warning(aviso)

    r.ligacoes = novas


def _chaves_de_filtro(r: rascunho.Rascunho) -> list[str]:
    """
    As linhas de filtro do rascunho, sobre o mecanismo comum.

    O que esta tela tem a mais que as outras duas: um filtro aqui tem
    valor GUARDADO - o que o modelo salvou - e nao so o que esta no
    campo da tela. Por isso o mapa chave->filtro, que as consultas
    simples nao precisam: nelas o proprio widget guarda o valor.
    """
    st.session_state.setdefault("filtro_por_chave", {})

    chaves = _linhas("nf")
    guardados = st.session_state.filtro_por_chave

    while len(chaves) < len(r.filtros):
        _acrescentar_linha("nf")

    # Rascunho recem carregado - modelo reaberto - chega com filtros e sem
    # chaves. E o unico momento em que a posicao vale como vinculo, porque
    # a ordem e a do YAML e ainda nao houve edicao nenhuma.
    for posicao, chave in enumerate(chaves):
        if chave not in guardados and posicao < len(r.filtros):
            guardados[chave] = r.filtros[posicao]

    return chaves


def _painel_filtros(servidor: str) -> None:
    """
    Os filtros, cada um fixo ou promovido a parametro.

    A promocao e o que separa modelo de foto: um filtro fixo congela o
    valor no .sas, um promovido vira campo do formulario na execucao.
    """
    r = _rascunho()

    if not r.fontes:
        return

    st.markdown("##### Filtros")

    chaves = _chaves_de_filtro(r)
    guardados = st.session_state.filtro_por_chave
    aliases = list(r.fontes)

    # (chave, filtro) em vez de duas listas soltas: e o que garante que a
    # identidade da linha e o filtro que ela produziu nao se separem. O
    # filtro pode ser None - a linha existe na tela e ainda nao produziu
    # condicao nenhuma - e some da consulta sem sumir da tela.
    montados: list[tuple[str, Filtro | None]] = []

    for i, chave in enumerate(list(chaves)):
        anterior = guardados.get(chave)

        with st.container(border=True):
            _barra_da_linha("nf", chave, f"Filtro {i + 1}")

            c1, c2, c3 = st.columns([2, 2, 3])

            alias = c1.selectbox(
                "Tabela",
                aliases,
                index=aliases.index(anterior.alias) if anterior and anterior.alias in aliases else 0,
                key=f"nf_alias_{chave}",
                format_func=lambda a: f"{a} · {r.fontes[a].tabela}",
            )

            fonte = r.fontes[alias]
            colunas = _colunas_de(servidor, fonte.libref, fonte.tabela)

            if colunas is None:
                c2.caption(":grey[colunas não lidas]")

                # A linha continua existindo; so nao da para edita-la ate a
                # tabela ser lida. Guardar a chave mesmo sem filtro e o que
                # impede a linha de sumir da tela sem ninguem ter pedido.
                montados.append((chave, anterior))
                continue

            nomes = [str(c) for c in colunas["name"]]
            tipos = {
                str(l["name"]): tipo_da_coluna(str(l.get("type", "")), str(l.get("format", "")))
                for _, l in colunas.iterrows()
            }

            coluna = c2.selectbox(
                "Coluna",
                nomes,
                index=nomes.index(anterior.coluna) if anterior and anterior.coluna in nomes else 0,
                key=f"nf_col_{chave}",
            )

            tipo = tipos.get(coluna, "texto")
            c2.caption(f":grey[{tipo}]")

            opcoes = list(operadores_para(tipo))
            operador = c3.selectbox(
                "Condição",
                opcoes,
                index=opcoes.index(anterior.operador) if anterior and anterior.operador in opcoes else 0,
                key=f"nf_op_{chave}",
            )

            bruto = operadores_para(tipo)[operador]

            ajustavel = st.checkbox(
                "Ajustável na execução",
                value=bool(anterior.parametro) if anterior else False,
                key=f"nf_par_{chave}",
                help=(
                    "O valor sai do código e passa a ser pedido no formulário, "
                    "cada vez que alguém executar o modelo."
                ),
                disabled=bruto in ("is null", "is not null"),
            )

            valor = final = None
            parametro = ""

            if ajustavel:
                sugestao = (anterior.parametro if anterior and anterior.parametro
                            else coluna.lower()[:24])
                parametro = st.text_input(
                    "Nome do parâmetro",
                    value=sugestao,
                    key=f"nf_nome_{chave}",
                    help="Vira o rótulo do campo no formulário de execução.",
                )
            elif bruto not in ("is null", "is not null"):
                v1, v2 = st.columns(2)

                if tipo == "data":
                    padrao = anterior.valor if anterior and isinstance(anterior.valor, date) else date.today()
                    valor = v1.date_input("Valor", value=padrao, key=f"nf_v_{chave}")
                    if bruto == "between":
                        final = v2.date_input("Até", value=padrao, key=f"nf_f_{chave}")
                elif bruto == "in":
                    valor = v1.text_area(
                        "Valores (um por linha)",
                        value=str(anterior.valor or "") if anterior else "",
                        key=f"nf_v_{chave}",
                        height=80,
                    )
                else:
                    valor = v1.text_input(
                        "Valor",
                        value=str(anterior.valor or "") if anterior else "",
                        key=f"nf_v_{chave}",
                    )
                    if bruto == "between":
                        final = v2.text_input(
                            "Até",
                            value=str(anterior.valor_final or "") if anterior else "",
                            key=f"nf_f_{chave}",
                        )

            montados.append(
                (chave, Filtro(coluna, tipo, operador, valor, final, alias=alias, parametro=parametro))
            )

    st.session_state["linhas_nf"] = [c for c, _ in montados]
    st.session_state.filtro_por_chave = {c: f for c, f in montados if f is not None}
    r.filtros = [f for _, f in montados if f is not None]

    if st.button("Adicionar filtro", use_container_width=True, key="nf_add"):
        _acrescentar_linha("nf")
        st.rerun()


def _amostra(sas, r: rascunho.Rascunho) -> None:
    """
    Rodar a consulta em construcao antes de publicar.

    Publicar sem ter visto o resultado e publicar uma hipotese. O caso que
    isso pega mais rapido e a juncao que casa errado: o SQL esta correto,
    a consulta roda, e voltam zero linhas ou linhas demais.
    """
    c1, c2, c3 = st.columns([2, 1, 2])

    tudo = c2.toggle("Tudo", key="amostra_tudo", help="Sem limite de linhas.")

    linhas = c1.number_input(
        "Linhas",
        min_value=1,
        max_value=1_000_000,
        value=100,
        step=100,
        key="amostra_linhas",
        disabled=tudo,
        label_visibility="collapsed",
    )

    limite = None if tudo else int(linhas)

    if c3.button("Executar amostra", use_container_width=True):
        comeco = time.monotonic()

        with st.spinner("Consultando o SAS..."):
            try:
                with _registrando(
                    "Amostra",
                    " + ".join(f"{f.libref}.{f.tabela}" for f in r.fontes.values()),
                    limite=limite, sql=f"{r.sql_oracle()}\n{r.sql()}".strip(),
                    repetir={"consulta": r.para_dicionario()},
                ) as consulta:
                    dados, ignorados = rascunho.amostrar(sas, r, limite)
                    consulta.linhas = len(dados)

                _guardar("amostra", dados=dados, ignorados=ignorados,
                         tempo=_decorrido(comeco))
            except rascunho.RascunhoInvalido as erro:
                st.error(f"{erro}  ·  {_decorrido(comeco)}")
                return
            except Exception as erro:
                st.error(f"{type(erro).__name__}: {erro}  ·  {_decorrido(comeco)}")
                return

    guardado = _resultado("amostra")

    if guardado is None:
        return

    dados = guardado["dados"]
    ignorados = guardado["ignorados"]
    tempo = guardado["tempo"]

    if ignorados:
        st.info(
            "Filtros ajustáveis ficaram de fora desta amostra, porque o valor "
            "deles só existe na execução: " + ", ".join(ignorados) + ". "
            "O resultado real será menor."
        )

    if dados.empty:
        # Concluida e sem dados nao e o mesmo que falhou, e a tela precisa
        # dizer qual dos dois foi: quem ve so "nenhuma linha" fica sem saber
        # se a consulta chegou a rodar.
        st.warning(f"Consulta concluída em {tempo}, sem nenhuma linha.")
        st.caption(
            ":grey[Com junção interna isso costuma ser chave que não casa — "
            "confira os tipos e o sentido das ligações antes de publicar.]"
        )
        return

    st.success(f"{len(dados)} linhas, {len(dados.columns)} colunas · {tempo}.")
    st.dataframe(dados, use_container_width=True, hide_index=True, height=300)
    _qualidade_da_geometria(dados, "amostra_modelo")
    _baixar(dados, "amostra_modelo", "amostra_modelo")


def _publicar(servidor_ativo: str, usuario: str) -> None:
    """Nome, descricao e gravacao do modelo."""
    r = _rascunho()

    st.markdown("##### Publicar")

    c1, c2 = st.columns(2)

    id_modelo = c1.text_input(
        "Id",
        key="novo_id",
        placeholder="consulta_glebas",
        help="Vira o nome da pasta em modelos/. Minúsculas, números e sublinhado.",
    )
    nome = c2.text_input("Nome", key="novo_nome", placeholder="Glebas por proposta")

    descricao = st.text_area(
        "Descrição",
        key="nova_desc",
        placeholder="O que este modelo responde, e para quem.",
        height=80,
    )

    existentes = {m.id for m in _modelos_publicados()}
    substituir = False

    if id_modelo in existentes:
        substituir = st.checkbox(
            f"Substituir o modelo `{id_modelo}`, que já existe",
            # por id: autorizar a substituicao de um nao vale para outro
            key=f"novo_sub_{id_modelo}",
            help="O conteúdo anterior é perdido. O histórico fica no Git.",
        )

    problemas = r.conferir()

    if problemas:
        for problema in problemas:
            st.warning(problema)

    if st.button(
        "Salvar modelo",
        type="primary",
        use_container_width=True,
        disabled=bool(problemas) or not id_modelo,
    ):
        try:
            alvo = rascunho.publicar(
                r,
                id_modelo=id_modelo.strip(),
                nome=nome.strip() or id_modelo,
                descricao=descricao.strip(),
                servidor=servidor_ativo or "ANL08",
                usuario=usuario,
                sobrescrever=substituir,
            )
            st.success(f"Modelo salvo em `{alvo}`. Já aparece em **Executar modelo**.")
            st.info(
                "Ele ainda não está no GitHub. Commit e push para que outras "
                "pessoas recebam - é o que torna o modelo compartilhado."
            )
            _trocar_montagem(rascunho.Rascunho())
        except rascunho.RascunhoInvalido as erro:
            st.error(str(erro))
        except Exception as erro:
            st.error(f"{type(erro).__name__}: {erro}")


def _modelos_publicados() -> list:
    try:
        return mod.listar()
    except mod.ModeloInvalido:
        return []


def _reabrir_modelo(modelo) -> None:
    """
    Carrega um modelo publicado para edicao.

    Tem de rodar como on_click, que acontece ANTES de a tela ser desenhada:
    depois de o campo Id existir, o Streamlit recusa que se mude o valor
    dele por codigo.
    """
    _trocar_montagem(rascunho.de_dicionario(modelo.consulta))
    st.session_state.novo_id = modelo.id
    st.session_state.novo_nome = modelo.nome
    st.session_state.nova_desc = modelo.descricao


def _painel_existentes() -> None:
    """Reabrir para editar, ou excluir, os modelos criados pela tela."""
    de_tela = [m for m in _modelos_publicados() if m.origem == "tela"]

    if not de_tela:
        return

    st.markdown("##### Modelos criados na tela")

    for modelo in de_tela:
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1, 1])
            c1.markdown(f"**{modelo.nome}** · `{modelo.id}` · v{modelo.versao}")

            if rascunho.descolou(modelo):
                c1.warning(
                    "O `.sas` deste modelo foi editado à mão depois de gerado. "
                    "Reabrir e salvar pela tela desfaria essa edição."
                )

            c2.button(
                "Reabrir", key=f"abrir_{modelo.id}", use_container_width=True,
                on_click=_reabrir_modelo, args=(modelo,),
            )

            if c3.button("Excluir", key=f"excluir_{modelo.id}", use_container_width=True):
                try:
                    rascunho.excluir(modelo)
                    st.toast(f"{modelo.id} excluído")
                    st.rerun()
                except rascunho.RascunhoInvalido as erro:
                    st.error(str(erro))


def _aba_criar(sas) -> None:
    servidor = st.session_state.get("servidor", "")
    librefs = _librefs_atribuidas(st.session_state.get("relatorio", pd.DataFrame()))

    if not librefs:
        st.info("Nenhuma library atribuída. Conecte-se primeiro.")
        return

    st.caption(
        "Monte a consulta escolhendo tabelas, colunas, ligações e filtros. "
        "Um filtro marcado como ajustável vira campo do formulário na execução."
    )

    montar, revisar = st.columns([3, 2], gap="large")

    with montar:
        with st.container(border=True):
            st.markdown("##### Acrescentar tabela")
            _acrescentar_tabela(sas, servidor, librefs)

        st.markdown("##### No modelo")
        _painel_fontes(servidor)
        _painel_ligacoes(servidor)
        _painel_filtros(servidor)

    with revisar:
        r = _rascunho()

        st.markdown("##### Consulta gerada")

        pronta = True
        passagem = r.sql_oracle()

        if passagem:
            st.caption(
                ":grey[**Etapa 1** — traz as tabelas Oracle para WORK, "
                "convertendo o que a LIBNAME não carrega.]"
            )
            st.code(passagem, language="sql")
            st.caption(":grey[**Etapa 2** — a consulta.]")

        try:
            st.code(r.sql(), language="sql")
        except Exception as erro:
            pronta = False
            st.caption(f":grey[{erro}]")

        if pronta:
            _amostra(sas, r)

        declarados = r.parametros()

        if declarados:
            st.caption("**Parâmetros que o modelo vai pedir**")
            st.dataframe(
                pd.DataFrame(declarados)[["id", "titulo", "tipo"]],
                use_container_width=True,
                hide_index=True,
            )

        _publicar(servidor, st.session_state.get("usuario", ""))
        _painel_existentes()


with aba_criar:
    _aba_criar(sas)


# ============================================================
# EXECUTAR MODELO
# ============================================================

def _aba_modelo(sas) -> None:
    try:
        disponiveis = mod.listar()
    except mod.ModeloInvalido as erro:
        st.error(f"Modelo com contrato inválido: {erro}")
        return

    if not disponiveis:
        st.info("Nenhum modelo publicado em `modelos/`.")
        return

    escolhido = st.selectbox(
        "Modelo",
        disponiveis,
        format_func=lambda m: f"{m.nome}  ·  v{m.versao}",
    )

    st.caption(escolhido.descricao)

    for aviso in escolhido.avisos:
        st.warning(aviso.strip())

    servidor_ativo = st.session_state.get("servidor", "")

    if escolhido.servidor != servidor_ativo:
        st.error(
            f"O modelo declara o servidor {escolhido.servidor}, mas a sessão "
            f"está no {servidor_ativo}. Confirme com `diagnostico/libnames_audit.py` "
            f"que as fontes resolvem aqui antes de confiar no resultado."
        )

    st.divider()
    st.subheader("Parâmetros")

    valores: dict[str, object] = {}

    for parametro in escolhido.parametros:
        rotulo = parametro.titulo + (" *" if parametro.obrigatorio else "")

        if parametro.e_lista:
            col_a, col_b = st.columns([2, 1])

            digitado = col_a.text_area(
                rotulo,
                key=f"p_{parametro.id}",
                height=110,
                help=parametro.ajuda,
                placeholder="Um por linha, ou separados por vírgula",
            )

            enviado = None

            if "planilha" in parametro.origem:
                arquivo = col_b.file_uploader(
                    f"ou envie a planilha ({parametro.coluna_planilha})",
                    type=["xlsx", "xls"],
                    key=f"f_{parametro.id}",
                )

                if arquivo is not None:
                    try:
                        enviado = parametros.ler_planilha(arquivo, parametro.coluna_planilha)
                        col_b.success(f"{len(enviado)} itens lidos")
                    except Exception as erro:
                        col_b.error(str(erro))

            valores[parametro.id] = enviado if enviado else digitado

        elif parametro.tipo == "data":
            valores[parametro.id] = st.date_input(rotulo, value=None, key=f"p_{parametro.id}")
        else:
            valores[parametro.id] = st.text_input(
                rotulo, key=f"p_{parametro.id}", help=parametro.ajuda
            )

    # validação acontece antes de ocupar a sessão com qualquer submissão
    preparado = None
    problema = ""

    try:
        preparado = parametros.validar(escolhido, valores)
    except parametros.ParametroInvalido as erro:
        problema = str(erro)
    except ValueError as erro:
        problema = str(erro)

    if problema:
        st.info(f"Falta ajustar: {problema}")
    elif preparado is not None:
        st.success(f"Parâmetros prontos — {preparado.resumo()}")

    st.divider()

    if st.button("Executar modelo", type="primary", disabled=preparado is None):
        st.session_state.execucao = _executar_modelo(
            sas, escolhido, preparado, valores
        )

    execucao = st.session_state.get("execucao")

    if execucao is None:
        return

    st.subheader("Resultado")

    m1, m2, m3 = st.columns(3)
    m1.metric("Situação", execucao.situacao)
    m2.metric("Etapas", len(execucao.etapas))
    m3.metric("Tempo", f"{execucao.segundos:.1f} s")

    if execucao.situacao == "erro":
        st.error(execucao.detalhe)
    elif execucao.detalhe:
        st.warning(execucao.detalhe)

    st.dataframe(
        pd.DataFrame(
            [
                {
                    "etapa": e.etapa,
                    "situação": e.situacao,
                    "segundos": round(e.segundos, 1),
                    "linhas": e.linhas,
                    "detalhe": e.detalhe,
                }
                for e in execucao.etapas
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    if execucao.saidas:
        st.subheader("Saídas")

        referencia = escolhido.referencia
        por_dataset = {s.rotulo: s.dataset for s in escolhido.saidas}

        for rotulo, dados in execucao.saidas.items():
            esperado = referencia.get(por_dataset.get(rotulo, ""))

            if esperado is None:
                cabecalho = f"{rotulo} — {len(dados)} linhas"
            elif len(dados) == esperado:
                cabecalho = f"{rotulo} — {len(dados)} linhas · confere com a referência"
            else:
                cabecalho = (
                    f"{rotulo} — {len(dados)} linhas · referência do EG: {esperado}"
                )

            with st.expander(cabecalho):
                if esperado is not None and len(dados) != esperado:
                    st.warning(
                        "A contagem difere da execução de referência do Enterprise "
                        "Guide. Investigue antes de usar em laudo — a diferença "
                        "pode ser dado novo, ou um join que não casou."
                    )

                st.dataframe(dados.head(200), use_container_width=True, hide_index=True)

                _qualidade_da_geometria(dados, f"saida_{rotulo}")
                _baixar(dados, por_dataset.get(rotulo, rotulo), f"saida_{rotulo}")
                _exportar_em_partes(
                    sas, dados, por_dataset.get(rotulo, rotulo), f"saida_{rotulo}"
                )

        _gerar_caso(execucao, escolhido)

    _relatorio_qr(execucao, escolhido)


def _relatorio_qr(execucao, escolhido) -> None:
    """
    O resultado da execucao em QR code, para sair da maquina do banco sem
    digitar: etapas, tempos e contagens. Nenhuma linha de dado vai junto.
    """
    from nucleo import relatorio_execucao

    st.subheader("Relatório para QR")
    st.caption(
        "Modelo, tempo, etapas e a contagem de cada saída, sem número de "
        "operação, CAR ou nome. Abre em outra aba do navegador para ler com "
        "o celular."
    )
    texto = relatorio_execucao.texto(execucao, escolhido, VERSAO)
    with st.expander("Ver o que vai no QR"):
        st.code(texto, language=None)

    if st.button("Relatório para QR", key="relatorio_qr"):
        try:
            from diagnostico import qr

            destino = qr.gerar(texto, f"execucao_{execucao.modelo_id}")
        except ImportError:
            destino = None
        if destino is None:
            st.warning(
                "Falta o gerador de QR. Instale uma vez: "
                "`.venv\\Scripts\\python.exe -m pip install --no-index "
                "pacotes\\segno-1.6.6-py3-none-any.whl`"
            )
        else:
            st.success(f"QR aberto no navegador. Também ficou em {destino}.")


def _gerar_caso(execucao, escolhido) -> None:
    """
    Etapa 1 dos pareceres: o arquivo do caso, que o portal vai receber.
    Aparece so quando a captura traz a cedula e as mensagens do RCO.
    """
    por_rotulo = {s.rotulo: s.dataset for s in escolhido.saidas}
    quadros = {por_rotulo.get(r, r): d for r, d in execucao.saidas.items()}

    if not envio.pode_montar(quadros):
        return

    operacoes = envio.operacoes_da_captura(quadros)
    if not operacoes:
        return

    st.subheader("Caso para o parecer")
    st.caption(
        "Um arquivo por operação, com o valor, a fonte e a data de cada campo. "
        "O que não veio aparece como pendência. O arquivo tem dados de cliente: "
        "não tire desta máquina por QR code."
    )

    escolhida = st.selectbox(
        "Operação", operacoes, format_func=lambda o: f"...{o[-6:]}", key="caso_operacao"
    )
    # O CAR da defesa vem do cliente, fora dos sistemas. Se ele foi
    # capturado junto, apontá-lo aqui leva as versões e a geometria ao caso.
    car_novo = st.selectbox(
        "CAR novo apresentado na defesa",
        [""] + envio.cars_da_captura(quadros),
        format_func=lambda c: c or "Não apontar (o analista informa no portal)",
        key=f"caso_car_novo_{escolhida}",
    )

    try:
        caso = envio.montar_caso(
            escolhida,
            quadros,
            modelo=execucao.modelo_id,
            versao=execucao.modelo_versao,
            executada_em=execucao.inicio,
            servidor=st.session_state.get("servidor", ""),
            car_novo=car_novo,
        )
        conteudo = envio.ct.para_json(caso)
    except (envio.SemDados, envio.ct.ContratoInvalido) as erro:
        st.warning(f"Não deu para montar o caso: {erro}")
        return

    pendencias = caso.pendencias()
    c1, c2 = st.columns(2)
    c1.metric("Campos", len(caso.campos))
    c2.metric("Pendências", len(pendencias))

    if pendencias:
        st.info("Pendências: " + ", ".join(pendencias))
    for aviso in caso.avisos:
        st.warning(aviso)

    st.download_button(
        "Baixar o caso (JSON)",
        data=conteudo.encode("utf-8"),
        file_name=envio.nome_do_arquivo(caso),
        mime="application/json",
        key=f"caso_baixar_{escolhida}",
    )


with aba_modelo:
    _aba_modelo(sas)


# ============================================================
# HISTORICO
# ============================================================

@st.cache_data(show_spinner=False, max_entries=1)
def _ler_historico(caminho: str, alterado: int, tamanho: int) -> list:
    """O arquivo so e relido quando muda; a tela redesenha a cada clique."""
    return historico.listar()


def _historico() -> list:
    try:
        situacao = historico.arquivo().stat()
    except OSError:
        return []

    return _ler_historico(
        str(historico.arquivo()), situacao.st_mtime_ns, situacao.st_size
    )


def _repetir_modelo(sas, consulta) -> dict:
    """Roda o modelo com os mesmos parametros. Devolve {rotulo: dados}."""
    modelo = next(
        (m for m in mod.listar() if m.id == consulta.repetir.get("modelo")), None
    )

    if modelo is None:
        raise ValueError("este modelo não está mais publicado em `modelos/`")

    valores = historico.valores_do_registro(modelo, consulta.repetir["valores"])
    execucao = _executar_modelo(
        sas, modelo, parametros.validar(modelo, valores), valores
    )

    if execucao.situacao == "erro":
        raise RuntimeError(execucao.detalhe)

    if modelo.versao != consulta.repetir.get("versao"):
        st.toast(f"O modelo mudou desde então: rodou a versão {modelo.versao}.")

    return execucao.saidas


def _repetir(sas, consulta) -> None:
    chave = f"hist_{consulta.id}"
    comeco = time.monotonic()

    try:
        if consulta.origem == "Modelo":
            saidas = _repetir_modelo(sas, consulta)
        else:
            with st.spinner("Consultando..."), _registrando(
                consulta.origem, consulta.alvo, colunas=consulta.colunas,
                filtros=consulta.filtros, limite=consulta.limite,
                sql=consulta.sql, repetir=consulta.repetir,
            ) as nova:
                dados = historico.repetir(sas, consulta)
                nova.linhas = len(dados)

            saidas = {"": dados}
    except Exception as erro:
        _guardar(chave, erro=f"{type(erro).__name__}: {erro}  ·  {_decorrido(comeco)}")
    else:
        _guardar(chave, saidas=saidas, tempo=_decorrido(comeco))

    # a tabela acima foi desenhada antes desta execucao entrar na lista
    st.rerun()


def _resultado_do_historico(consulta) -> None:
    resultado = _resultado(f"hist_{consulta.id}")

    if resultado is None:
        return

    if "erro" in resultado:
        st.error(resultado["erro"])
        return

    for rotulo, dados in resultado["saidas"].items():
        if rotulo:
            st.markdown(f"**{rotulo}**")

        st.success(
            f"{len(dados)} linhas, {len(dados.columns)} colunas · {resultado['tempo']}."
        )
        st.dataframe(dados, use_container_width=True, hide_index=True, height=300)
        _qualidade_da_geometria(dados, f"hist_{consulta.id}_{rotulo}")
        _baixar(
            dados, (rotulo or consulta.alvo).replace(".", "_"),
            f"hist_{consulta.id}_{rotulo}",
        )


def _aba_historico(sas) -> None:
    todas = _historico()

    st.caption(
        "As consultas feitas nesta máquina, sem os resultados: rodar de novo "
        "traz o dado atual. O código da aba Executar SAS não é registrado."
    )

    if not todas:
        st.info("Nenhuma consulta registrada ainda.")
        return

    c1, c2 = st.columns([3, 1])
    termo = c1.text_input(
        "Procurar no histórico", key="hist_termo",
        placeholder="Tabela, coluna, filtro ou modelo",
    ).strip().lower()
    origem = c2.selectbox(
        "Origem", ["Todas", *historico.ORIGENS], key="hist_origem"
    )

    visiveis = [
        c for c in todas
        if origem in ("Todas", c.origem)
        and termo in " ".join([c.alvo, *c.colunas, c.filtros, c.sql]).lower()
    ]

    if not visiveis:
        st.caption(f":grey[nenhuma das {len(todas)} consultas casa com essa busca]")
        return

    st.dataframe(
        pd.DataFrame(
            [
                {
                    "quando": c.data_hora,
                    "origem": c.origem,
                    "consulta": c.alvo,
                    "colunas": ", ".join(c.colunas) or "todas",
                    "filtros": c.filtros,
                    "linhas": c.linhas,
                    "segundos": c.segundos,
                    "situação": c.situacao,
                }
                for c in visiveis
            ]
        ),
        use_container_width=True,
        hide_index=True,
        height=280,
    )

    por_id = {c.id: c for c in visiveis}
    escolhida = por_id[
        st.selectbox(
            f"Abrir consulta ({len(visiveis)})",
            list(por_id),
            format_func=lambda i: (
                f"{por_id[i].data_hora} · {por_id[i].origem} · {por_id[i].alvo}"
            ),
            key="hist_escolhida",
        )
    ]

    if escolhida.detalhe:
        (st.error if escolhida.situacao == "erro" else st.warning)(escolhida.detalhe)

    if escolhida.filtros:
        st.caption(f"**Filtros:** `{escolhida.filtros}`")

    if escolhida.sql:
        with st.expander("Ver SQL"):
            st.code(escolhida.sql, language="sql")

    b1, b2, b3 = st.columns(3)

    if b1.button("Rodar de novo", type="primary", key="hist_repetir",
                 use_container_width=True):
        _repetir(sas, escolhida)

    if b2.button("Apagar este registro", key="hist_apagar", use_container_width=True):
        historico.apagar(escolhida.id)
        st.rerun()

    with b3.popover("Apagar todo o histórico", use_container_width=True):
        st.caption(f"Remove as {len(todas)} consultas desta máquina. Não há como desfazer.")

        if st.button("Confirmar", key="hist_apagar_tudo"):
            historico.apagar_tudo()
            st.rerun()

    _resultado_do_historico(escolhida)

    st.caption(
        f":grey[Arquivo: `{historico.arquivo()}`. Guarda as {historico.MAXIMO} mais "
        "recentes, em texto puro: os filtros ficam legíveis nele.]"
    )


with aba_hist:
    _aba_historico(sas)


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
        f"{st.session_state.get('servidor', 'servidor')}. Prefira consultas "
        "somente leitura. Na fase 4 esta "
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
