"""
Area de trabalho persistente no servidor SAS.

O PROBLEMA

WORK morre com a sessao. Enquanto todo resultado vive em WORK, duas
coisas ficam impossiveis:

1. Retomar. Uma consulta de milhoes de linhas leva uma ou duas horas. Se
   a rede oscila, se a pessoa desloga para almocar, se a sessao cai, todo
   o processamento vai junto - e recomeca do zero.

2. Baixar em partes. O download de uma tabela grande e uma resposta HTTP
   unica: cai no meio, recomeca do zero. Nao ha retomada possivel se o
   arquivo nunca existe em lugar nenhum.

Uma area persistente resolve as duas: o resultado fica no servidor, sobrevive
a sessao, e pode ser exportado em arquivos de tamanho controlado que sao
baixados um a um, em outro dia se for preciso.

POR QUE UM LIBREF FIXO, E NAO UMA PASTA QUALQUER

A trava do executor barra escrita fora de WORK, e a razao continua valida:
modelo publicado nao deve apagar tabela de library corporativa. A saida
nao e afrouxar a regra - e dar um lugar certo, com nome conhecido.

ANLTRAB e esse lugar. A plataforma o atribui, o executor o reconhece, e
qualquer outro destino continua barrado. Um programa que escreva em
DB2COP continua sendo recusado; um que escreva em ANLTRAB, nao.

O CAMINHO E DE QUEM USA

Nao ha pasta padrao aqui de proposito. Cada equipe tem a sua area no
servidor, com permissao propria, e adivinhar um caminho daria erro
obscuro em vez de pergunta clara. Sem caminho informado, a plataforma
segue funcionando como antes - so sem retomada e sem exportacao em
partes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from nucleo.arquivos import escapar_texto
from nucleo.catalogo import validar_nome


LIBREF = "ANLTRAB"

MARCA = "ANALISA_AREA"

# Nome de arquivo gerado por nos: base + numero da parte. O que vem do
# usuario e so a base, e ela passa por aqui antes de virar nome de arquivo.
BASE_VALIDA = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,40}$")

# Quantas linhas por arquivo, quando nao se diz outra coisa. 500 mil linhas
# de tabela larga dao um arquivo de algumas centenas de MB - grande o
# suficiente para nao virar dezenas de partes, pequeno o suficiente para
# um download interrompido nao custar caro.
LINHAS_POR_PARTE = 500_000


class AreaInvalida(ValueError):
    """Area que nao da para usar."""


@dataclass(frozen=True)
class Area:
    """A area de trabalho de uma sessao."""

    caminho: str
    atribuida: bool = False
    detalhe: str = ""

    @property
    def libref(self) -> str:
        return LIBREF


def validar_base(base: str) -> str:
    """
    Confere o nome base dos arquivos de uma exportacao.

    Vira nome de arquivo no servidor, entao segue a mesma regra do resto
    da plataforma: recusar em vez de escapar.
    """
    limpo = (base or "").strip()

    if not BASE_VALIDA.match(limpo):
        raise AreaInvalida(
            f"Nome invalido para os arquivos: {base!r}. Use letras, numeros "
            f"e sublinhado, comecando por letra."
        )

    return limpo.lower()


# ============================================================
# ATRIBUICAO
# ============================================================

def sql_atribuir(caminho: str) -> str:
    """
    O LIBNAME da area, com a pasta criada se ainda nao existir.

    Criar a pasta e parte do servico: pedir que alguem crie a mao um
    diretorio antes de usar a tela e transferir trabalho sem motivo.
    """
    seguro = escapar_texto(caminho)

    return f"""
%let analisa_area_rc = 0;

data _null_;
    caminho = '{seguro}';

    if fileexist(caminho) = 0 then do;
        rc = dcreate(scan(caminho, -1, '/'), substr(caminho, 1, length(caminho) - length(scan(caminho, -1, '/')) - 1));
        put "{MARCA}_CRIOU=" rc=;
    end;
run;

libname {LIBREF} '{seguro}';

%put {MARCA}_RC=%sysfunc(libref({LIBREF}));
"""


def atribuir(sas, caminho: str) -> Area:
    """
    Atribui a area e confirma com libref().

    Devolve o resultado em vez de levantar: area indisponivel nao e erro
    da sessao, e so a ausencia de um recurso opcional.
    """
    limpo = (caminho or "").strip()

    if not limpo:
        return Area(caminho="", atribuida=False, detalhe="nenhum caminho informado")

    log = sas.submit(sql_atribuir(limpo), results="TEXT").get("LOG", "")

    if f"{MARCA}_RC=0" in log:
        return Area(caminho=limpo, atribuida=True)

    erro = next(
        (l.strip() for l in log.splitlines() if l.strip().upper().startswith("ERROR")),
        "a library nao foi atribuida (verifique o caminho e a permissao)",
    )

    return Area(caminho=limpo, atribuida=False, detalhe=erro[:200])


# ============================================================
# EXPORTACAO EM PARTES
# ============================================================

def sql_exportar(
    dataset: str,
    caminho: str,
    base: str,
    linhas_por_parte: int = LINHAS_POR_PARTE,
    separador: str = ";",
) -> str:
    """
    Grava o dataset em arquivos CSV de tamanho controlado, no servidor.

    O corte e por numero de linhas, e nao por bytes: e o unico criterio
    que da para aplicar antes de escrever, e o que permite dizer de
    antemao quantas partes vao sair.

    Cada parte leva o cabecalho. Um arquivo sem cabecalho nao se abre
    sozinho, e a pessoa que recebeu a parte 3 nao tem a 1 para consultar.
    """
    nome = validar_nome(dataset, "dataset")
    raiz = validar_base(base)
    seguro = escapar_texto(caminho)
    por_parte = max(1, int(linhas_por_parte))

    return f"""
proc sql noprint;
    select count(*) into :analisa_linhas trimmed from WORK.{nome};
quit;

%let analisa_partes = %sysfunc(ceil(&analisa_linhas. / {por_parte}));

%put {MARCA}_LINHAS=&analisa_linhas.;
%put {MARCA}_PARTES=&analisa_partes.;

%macro analisa_exportar;

    %local parte primeira ultima;

    %do parte = 1 %to &analisa_partes.;

        %let primeira = %eval((&parte. - 1) * {por_parte} + 1);
        %let ultima = %eval(&parte. * {por_parte});

        data work.analisa_parte;
            set WORK.{nome}(firstobs=&primeira. obs=&ultima.);
        run;

        filename anlpart "{seguro}/{raiz}_%sysfunc(putn(&parte., z3.)).csv"
            encoding="utf-8";

        proc export
            data=work.analisa_parte
            outfile=anlpart
            dbms=dlm
            replace;

            delimiter='{separador}';
            putnames=yes;

        run;

        filename anlpart clear;

        %put {MARCA}_PARTE=&parte. de &analisa_partes.;

    %end;

%mend analisa_exportar;

%analisa_exportar;

proc datasets library=work nolist nowarn;
    delete analisa_parte;
quit;
"""


def exportar(
    sas,
    dataset: str,
    area: Area,
    base: str,
    linhas_por_parte: int = LINHAS_POR_PARTE,
    separador: str = ";",
) -> dict[str, int]:
    """
    Exporta e devolve o que foi escrito: linhas e quantas partes.

    Os numeros vem do log, e nao de uma contagem nossa: o que interessa e
    o que o SAS de fato gravou.
    """
    if not area.atribuida:
        raise AreaInvalida(
            "A area de trabalho nao esta atribuida. Informe o caminho em "
            "Configuracoes e conecte de novo antes de exportar."
        )

    log = sas.submit(
        sql_exportar(dataset, area.caminho, base, linhas_por_parte, separador),
        results="TEXT",
    ).get("LOG", "")

    if "ERROR:" in log.upper():
        erro = next(
            (l.strip() for l in log.splitlines() if l.strip().upper().startswith("ERROR")),
            "erro sem linha ERROR identificavel",
        )
        raise AreaInvalida(erro[:300])

    def _numero(marca: str) -> int:
        achado = re.search(rf"{MARCA}_{marca}=(\d+)", log)
        return int(achado.group(1)) if achado else 0

    return {"linhas": _numero("LINHAS"), "partes": _numero("PARTES")}


# ============================================================
# PARTES NO SERVIDOR
# ============================================================

def listar_partes(sas, area: Area, base: str = "") -> pd.DataFrame:
    """
    Os arquivos de exportacao que existem na area, agora.

    Le do servidor a cada chamada, de proposito: a lista precisa refletir
    o que esta la, inclusive o que foi gravado por uma execucao de ontem
    que ninguem baixou ainda. E esse o ponto da area persistente.
    """
    if not area.atribuida:
        return pd.DataFrame(columns=["arquivo", "parte"])

    try:
        nomes = sas.dirlist(area.caminho)
    except Exception:
        return pd.DataFrame(columns=["arquivo", "parte"])

    procurado = validar_base(base) if base else ""
    padrao = re.compile(rf"^({procurado or r'[a-z][a-z0-9_]*'})_(\d{{3}})\.csv$")

    achados = []

    for nome in sorted(str(n) for n in nomes):
        casou = padrao.match(nome)

        if casou:
            achados.append({"arquivo": nome, "parte": int(casou.group(2))})

    return pd.DataFrame(achados, columns=["arquivo", "parte"])


def baixar(sas, area: Area, arquivo: str, destino: Path) -> Path:
    """
    Traz uma parte do servidor para o disco local.

    Uma parte por vez, por escolha: e o que permite parar no meio e
    continuar depois - que e a razao de existir da exportacao em partes.
    """
    if not area.atribuida:
        raise AreaInvalida("A area de trabalho nao esta atribuida.")

    if "/" in arquivo or "\\" in arquivo or arquivo.startswith("."):
        raise AreaInvalida(f"Nome de arquivo invalido: {arquivo!r}")

    destino.parent.mkdir(parents=True, exist_ok=True)
    remoto = f"{area.caminho.rstrip('/')}/{arquivo}"

    resultado = sas.download(str(destino), remoto)

    if isinstance(resultado, dict) and not resultado.get("Success", True):
        raise AreaInvalida(
            f"Nao foi possivel baixar {arquivo}: {resultado.get('LOG', '')[:200]}"
        )

    if not destino.exists():
        raise AreaInvalida(f"O download de {arquivo} nao produziu arquivo local.")

    return destino


def apagar_partes(sas, area: Area, base: str) -> int:
    """
    Apaga os arquivos de uma exportacao, quando ninguem precisa mais.

    Area persistente que so cresce vira pasta cheia de arquivo que
    ninguem sabe de quando e.
    """
    if not area.atribuida:
        return 0

    partes = listar_partes(sas, area, base)

    if partes.empty:
        return 0

    seguro = escapar_texto(area.caminho)
    linhas = [
        f"    rc = filename('anldel', '{seguro}/{escapar_texto(str(nome))}');\n"
        f"    rc = fdelete('anldel');\n"
        f"    rc = filename('anldel');"
        for nome in partes["arquivo"]
    ]

    sas.submit("data _null_;\n" + "\n".join(linhas) + "\nrun;", results="TEXT")

    return len(partes)
