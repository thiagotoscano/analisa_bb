"""
Dicionario de dados: entidade e descricao de negocio das tabelas.

O catalogo diz o que existe no servidor - libraries, tabelas, colunas,
tipos. Nao diz o que as coisas SAO. Um nome como CTR_CDC nao se explica,
e a diferenca entre a tabela certa e a parecida costuma estar na
descricao, nao no nome.

Os arquivos vem da pesquisa de Metadados de Modelos, exportada em CSV,
uma por modelo corporativo (COP, MCI, MCO, ...). O acervo e parcial de
proposito: cobre os modelos que ja foram obtidos, e cresce conforme
novos CSVs forem colocados na pasta. Nada aqui precisa mudar para isso -
basta o arquivo aparecer em METADADOS/.

Por isso toda a leitura e tolerante. Pasta ausente, arquivo ilegivel,
tabela sem verbete: nenhum desses casos e erro. A tela mostra o que
existe e cala sobre o resto, porque um dicionario incompleto que
funciona vale mais do que um completo que ninguem alimenta.

Os .erwin da mesma pasta sao binarios proprietarios do erwin Data
Modeler e ficam de fora - nada aqui os le.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd


RAIZ = Path(__file__).resolve().parent.parent
DIRETORIO = RAIZ / "METADADOS"

COLUNAS = ["modelo", "libref", "tabela", "entidade", "descricao", "tipo_visao", "fisica"]

# O nome do modelo no CSV nao e o libref. Para os modelos DB2 a regra e
# direta - COP vira DB2COP - e vale para os oito ja obtidos. Os de Oracle
# fogem dela e entram como excecao explicita.
LIBREF_POR_MODELO = {
    "SIG - ORACLE": "ORASIG",
}

# Um nome fisico citado dentro da descricao, no formato LIBREF.TABELA.
# Aparece em cerca de um decimo dos verbetes e costuma ser a informacao
# mais util deles, porque o nome logico do modelo muitas vezes NAO e o
# nome fisico: a entidade BASE_CPF do ANC mora em DB2MCI.CPF_BASE.
FISICA = re.compile(r"\b([A-Z][A-Z0-9]{2,7})\.([A-Z][A-Z0-9_]{2,31})\b")


def _libref_do_modelo(modelo: str) -> str:
    nome = (modelo or "").strip().upper()

    if nome in LIBREF_POR_MODELO:
        return LIBREF_POR_MODELO[nome]

    # "RTA - Oracle - BB Valor de Bens Rurais" e outros modelos compostos
    # nao tem libref conhecido. Ficam sem, e continuam pesquisaveis pelo
    # nome da tabela - so nao casam automaticamente com uma library.
    return f"DB2{nome}" if re.fullmatch(r"[A-Z0-9]{2,5}", nome) else ""


def _fisica(descricao: str) -> str:
    achados = FISICA.findall(descricao or "")
    return f"{achados[-1][0]}.{achados[-1][1]}" if achados else ""


def carregar(diretorio: Path | None = None) -> pd.DataFrame:
    """
    Le todos os CSVs da pasta e devolve um quadro unico.

    Um arquivo que nao abre e pulado, nao derruba os outros: o acervo e
    alimentado a mao, e um CSV truncado no meio de uma copia nao pode
    deixar a tela inteira sem dicionario.
    """
    pasta = diretorio or DIRETORIO

    if not pasta.exists():
        return pd.DataFrame(columns=COLUNAS)

    partes: list[pd.DataFrame] = []

    for arquivo in sorted(pasta.glob("*.csv")):
        try:
            # utf-8-sig por causa do BOM que a exportacao grava; ';' porque
            # e CSV brasileiro; dtype=str para nao transformar codigo em
            # numero; keep_default_na=False para que campo vazio seja "" e
            # nao NaN, que quebraria as buscas por substring.
            bruto = pd.read_csv(
                arquivo,
                sep=";",
                encoding="utf-8-sig",
                dtype=str,
                keep_default_na=False,
            )
        except Exception:
            continue

        if "Tabela" not in bruto.columns:
            continue

        parte = pd.DataFrame(
            {
                "modelo": bruto.get("Modelo", ""),
                "tabela": bruto["Tabela"].str.strip().str.upper(),
                "entidade": bruto.get("Entidade", "").str.strip(),
                "descricao": bruto.get("Descrição", "").str.strip(),
                "tipo_visao": bruto.get("Tipo Visão", "").str.strip(),
            }
        )

        parte["libref"] = parte["modelo"].map(_libref_do_modelo)
        parte["fisica"] = parte["descricao"].map(_fisica)
        partes.append(parte[COLUNAS])

    if not partes:
        return pd.DataFrame(columns=COLUNAS)

    return pd.concat(partes, ignore_index=True)


def da_tabela(acervo: pd.DataFrame, libref: str, tabela: str) -> pd.DataFrame:
    """
    Verbetes de uma tabela, do mais confiavel para o menos.

    Sao tres graus de certeza, e a tela precisa distinguir:

    1. libref e nome batem - o verbete e daquela tabela;
    2. o nome fisico citado na descricao bate - o verbete e de outro
       modelo, mas aponta para esta tabela;
    3. so o nome bate - pode ser homonimo em outro schema.

    Devolver os tres com a origem visivel e melhor do que devolver so o
    primeiro: em 10 modelos de um banco com dezenas de schemas, o caso 3
    e comum e frequentemente e o verbete certo.
    """
    if acervo.empty:
        return acervo

    lib = (libref or "").strip().upper()
    tab = (tabela or "").strip().upper()

    exato = acervo[(acervo["libref"] == lib) & (acervo["tabela"] == tab)]
    fisico = acervo[acervo["fisica"] == f"{lib}.{tab}"]
    homonimo = acervo[(acervo["tabela"] == tab) & (acervo["libref"] != lib)]

    achados = pd.concat([exato, fisico, homonimo]).drop_duplicates()

    return achados.assign(
        confianca=[
            "exato" if (r.libref == lib and r.tabela == tab)
            else "citada na descricao" if r.fisica == f"{lib}.{tab}"
            else "mesmo nome, outro modelo"
            for r in achados.itertuples()
        ]
    )


def buscar(acervo: pd.DataFrame, termo: str, limite: int = 200) -> pd.DataFrame:
    """
    Procura em nome, entidade e descricao.

    E o uso que o catalogo sozinho nao permite: achar a tabela pelo
    assunto - "aval", "gleba", "assistencia tecnica" - em vez de precisar
    saber o nome dela de antemao.
    """
    procurado = (termo or "").strip()

    if acervo.empty or len(procurado) < 2:
        return acervo.head(0)

    alvo = (
        acervo["tabela"] + " " + acervo["entidade"] + " " + acervo["descricao"]
    ).str.upper()

    return acervo[alvo.str.contains(re.escape(procurado.upper()), regex=True)].head(limite)


def cobertura(acervo: pd.DataFrame) -> pd.DataFrame:
    """Quantos verbetes existem por modelo, para a tela dizer o que tem."""
    if acervo.empty:
        return pd.DataFrame(columns=["modelo", "libref", "verbetes"])

    return (
        acervo.groupby(["modelo", "libref"], as_index=False)
        .size()
        .rename(columns={"size": "verbetes"})
        .sort_values("verbetes", ascending=False)
    )
