"""
Catalogo de libraries, tabelas e colunas.

Duas correcoes em relacao ao codigo anterior:

1. dictionary.libnames devolve uma linha por caminho concatenado, nao uma
   por library. O inventario antigo tinha 54 linhas para muito menos
   librefs - MAPS aparecia 6 vezes. Todas as consultas aqui usam DISTINCT.

2. dictionary.tables e dictionary.columns nao sao usadas para listar. Para
   engines externas o SAS as resolve varrendo todos os membros de todas as
   libraries atribuidas antes de aplicar o WHERE - com 53 schemas DB2
   atribuidos, uma varredura do banco. dictionary.members (so nomes) e
   PROC CONTENTS (uma tabela) fazem o mesmo trabalho em segundos.

3. Nenhum identificador vai para o SAS sem passar por validar_nome(). Um
   libref ou nome de tabela vindo da interface e entrada de usuario, e
   dentro de um PROC SQL nao existe parametro ligado - a unica defesa e
   recusar o que nao for um nome SAS valido.
"""

from __future__ import annotations

import re

import pandas as pd

from nucleo import cache


NOME_SAS = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,31}$")

MARCA_CONTAGEM = "ANALISA_N"


class NomeInvalido(ValueError):
    """Identificador que nao e um nome SAS valido."""


def validar_nome(valor: str, papel: str = "nome") -> str:
    """
    Aceita apenas nomes SAS validos: comeca com letra ou sublinhado, ate 32
    caracteres, sem espaco, aspas ou ponto e virgula.

    Recusar e melhor do que escapar. Um nome que nao passa aqui nao e um
    nome de tabela - e uma tentativa de injetar codigo, ou um bug.
    """
    limpo = (valor or "").strip()

    if not NOME_SAS.match(limpo):
        raise NomeInvalido(f"{papel} invalido para o SAS: {valor!r}")

    return limpo.upper()


def _submeter(sas, codigo: str) -> str:
    """Submete e devolve o LOG, levantando se houver ERROR."""
    log = sas.submit(codigo, results="TEXT").get("LOG", "")

    if "ERROR:" in log.upper():
        for linha in log.splitlines():
            if linha.strip().upper().startswith("ERROR"):
                raise RuntimeError(linha.strip())
        raise RuntimeError("Erro no SAS sem linha ERROR identificavel.")

    return log


# ============================================================
# SQL
# ============================================================
# Em funcoes proprias para a tela poder mostrar o que a plataforma
# executa. Mostrar uma copia envelheceria; isto e o proprio codigo.

def sql_inventario() -> str:
    return """
        proc sql;
            create table work.analisa_libraries as
            select distinct libname, engine, path
              from dictionary.libnames
             order by libname, path;
        quit;
        """


def sql_tabelas(libref: str) -> str:
    return f"""
        proc sql;
            create table work.analisa_tabelas as
            select distinct memname, memtype
              from dictionary.members
             where libname = '{validar_nome(libref, "libref")}'
               and memtype in ('DATA', 'VIEW')
             order by memname;
        quit;
        """


def sql_colunas(libref: str, tabela: str) -> str:
    alvo = f"{validar_nome(libref, 'libref')}.{validar_nome(tabela, 'tabela')}"

    return f"""
        proc contents data={alvo} out=work.analisa_ct noprint;
        run;
        """


def sql_contagem(libref: str, tabela: str, onde: str = "") -> str:
    alvo = f"{validar_nome(libref, 'libref')}.{validar_nome(tabela, 'tabela')}"
    filtro = f"where {onde}" if onde.strip() else ""

    return f"""
        proc sql noprint;
            select count(*) into :analisa_n trimmed
              from {alvo}
             {filtro};
        quit;
        %put {MARCA_CONTAGEM}=&analisa_n;
        """


def sql_equivalente(
    libref: str,
    tabela: str,
    colunas: list[str] | None = None,
    onde: str = "",
    limite: int | None = None,
    colunas_filtro: list[str] | None = None,
) -> str:
    """
    A extracao escrita como SQL, para leitura.

    extrair() nao usa SQL: aplica keep, where e obs na leitura do dataset.
    Isto devolve as mesmas linhas e serve para colar em outro lugar.
    colunas_filtro nao muda nada aqui: no SQL o where ve a tabela inteira.
    """
    alvo = f"{validar_nome(libref, 'libref')}.{validar_nome(tabela, 'tabela')}"
    selecao = ", ".join(validar_nome(c, "coluna") for c in colunas or []) or "*"
    opcao = f" outobs={int(limite)}" if limite is not None else ""
    filtro = f"\n     where {onde}" if onde.strip() else ""

    return f"proc sql{opcao};\n    select {selecao}\n      from {alvo}{filtro};\nquit;"


# ============================================================
# INVENTARIO
# ============================================================

def inventario_libraries(sas) -> pd.DataFrame:
    """Libraries atribuidas, sem as duplicatas de caminho concatenado."""
    _submeter(sas, sql_inventario())

    return sas.sasdata2dataframe(table="analisa_libraries", libref="WORK")


def listar_tabelas(
    sas,
    libref: str,
    servidor: str = "",
    forcar: bool = False,
) -> pd.DataFrame:
    """
    Tabelas e views de uma library, so os nomes.

    Usa dictionary.members, nao dictionary.tables. A diferenca decide se a
    tela responde ou trava: dictionary.tables traz nobs e nvar, e para
    isso o SAS ABRE cada membro da library. Num schema DB2 com centenas de
    tabelas isso e uma varredura - foi o que deixou a sonda de tipos mais
    de 30 minutos sem terminar, antes de trocar por PROC CONTENTS.

    dictionary.members resolve com uma consulta ao catalogo do banco.

    Contagem de linhas e numero de colunas ficam sob demanda, para a
    tabela que o usuario escolher: contar_registros() e listar_colunas().
    """
    lib = validar_nome(libref, "libref")

    if servidor and not forcar:
        guardado = cache.ler(servidor, "tabelas", lib)

        if guardado is not None:
            return guardado.dados

    _submeter(sas, sql_tabelas(lib))

    dados = sas.sasdata2dataframe(table="analisa_tabelas", libref="WORK")

    if servidor:
        cache.gravar(servidor, "tabelas", lib, dados)

    return dados


def listar_colunas(
    sas,
    libref: str,
    tabela: str,
    servidor: str = "",
    forcar: bool = False,
) -> pd.DataFrame:
    """
    Colunas de uma tabela, na ordem em que existem nela.

    PROC CONTENTS abre exatamente a tabela nomeada. dictionary.columns
    faria o mesmo estrago que dictionary.tables: para engines externas o
    SAS resolve as dictionary tables varrendo todos os membros de todas as
    libraries atribuidas antes de aplicar o WHERE.
    """
    lib = validar_nome(libref, "libref")
    mem = validar_nome(tabela, "tabela")

    if servidor and not forcar:
        guardado = cache.ler(servidor, "colunas", f"{lib}.{mem}")

        if guardado is not None:
            return guardado.dados

    _submeter(sas, sql_colunas(lib, mem))

    bruto = sas.sasdata2dataframe(table="analisa_ct", libref="WORK")
    bruto.columns = [str(c).upper() for c in bruto.columns]

    dados = pd.DataFrame(
        {
            "varnum": bruto["VARNUM"].astype(int),
            "name": bruto["NAME"].astype(str),
            "type": ["num" if int(v) == 1 else "char" for v in bruto["TYPE"]],
            "length": bruto["LENGTH"].astype(int),
            "format": bruto.get("FORMAT", ""),
            "label": bruto.get("LABEL", ""),
        }
    )

    dados = dados.sort_values("varnum").reset_index(drop=True)

    if servidor:
        cache.gravar(servidor, "colunas", f"{lib}.{mem}", dados)

    return dados


# ============================================================
# VOLUME
# ============================================================

def contar_registros(sas, libref: str, tabela: str, onde: str = "") -> int:
    """
    Conta os registros que a extracao traria, aplicando o mesmo filtro.

    Chamar antes de extrair. E o que separa uma consulta de 18 linhas de
    uma que traria a tabela inteira para a memoria do Python.

    `onde` deve vir de consulta.montar_where(), nunca de texto digitado
    direto pelo usuario.
    """
    log = _submeter(sas, sql_contagem(libref, tabela, onde))

    achado = re.search(rf"{MARCA_CONTAGEM}=(\d+)", log)

    if not achado:
        raise RuntimeError("O SAS nao devolveu a contagem de registros.")

    return int(achado.group(1))


def extrair(
    sas,
    libref: str,
    tabela: str,
    colunas: list[str] | None = None,
    onde: str = "",
    limite: int | None = None,
    colunas_filtro: list[str] | None = None,
) -> pd.DataFrame:
    """
    Traz os dados para o Python.

    Colunas e filtro sao aplicados no SAS, antes da transferencia. Trazer
    tudo e filtrar em pandas desperdicaria rede e memoria, e no caso de
    tabelas DB2 grandes simplesmente nao termina.

    colunas_filtro: as colunas usadas em onde. Entram na leitura mesmo sem
    estar em colunas e nao vem no resultado.
    """
    lib = validar_nome(libref, "libref")
    mem = validar_nome(tabela, "tabela")

    opcoes: dict[str, str | int] = {}
    so_do_filtro: list[str] = []

    if colunas:
        validadas = [validar_nome(c, "coluna") for c in colunas]

        # Na leitura o SAS aplica o keep antes do where: a coluna que so
        # aparece no filtro precisa ser lida, ou o where nao a encontra.
        # Ela sai do resultado depois.
        if onde.strip():
            pedidas = {c.upper() for c in validadas}
            for c in colunas_filtro or []:
                nome = validar_nome(c, "coluna")
                if nome.upper() not in pedidas:
                    pedidas.add(nome.upper())
                    so_do_filtro.append(nome)

        opcoes["keep"] = " ".join(validadas + so_do_filtro)

    if onde.strip():
        opcoes["where"] = onde

    if limite is not None:
        opcoes["obs"] = int(limite)

    dados = sas.sasdata2dataframe(table=mem, libref=lib, dsopts=opcoes)

    # Com erro na leitura o saspy devolve None e deixa a causa no log.
    if dados is None:
        raise RuntimeError(_erro_da_leitura(sas, lib, mem))

    if so_do_filtro:
        retirar = {c.upper() for c in so_do_filtro}
        dados = dados.drop(columns=[c for c in dados.columns if str(c).upper() in retirar])

    return dados


def _erro_da_leitura(sas, lib: str, mem: str) -> str:
    """A linha ERROR do ultimo log, ou um aviso quando nao ha log."""
    try:
        log = sas.lastlog() or ""
    except Exception:
        log = ""

    for linha in log.splitlines():
        if linha.strip().upper().startswith("ERROR"):
            return linha.strip()[:300]

    return f"O SAS nao devolveu os dados de {lib}.{mem}. Veja o log da sessao."
