"""
Montagem livre de consultas com varias tabelas.

MODO LIVRE, DE PROPOSITO
Na exploracao o usuario escolhe as tabelas e as chaves que quiser. Nao ha
catalogo de relacionamentos aprovados, e nao deve haver: exigir cadastro
previo para olhar dados transformaria exploracao em burocracia, e quem
explora ve o resultado e percebe quando esta errado.

Modelo publicado e outra coisa. La o join esta congelado num .sas
versionado, com contagem de referencia, e alimenta laudo. Uma exploracao
que se mostrar util vira modelo por promocao - o SQL montado aqui e o
ponto de partida.

TRES TRAVAS QUE FICAM MESMO NO MODO LIVRE
Cada uma corresponde a um erro ja observado neste projeto, e nenhuma
impede o usuario de fazer o que quer - so o obrigam a dizer que quer.

1. Produto cartesiano nao acontece por descuido. A query raiz do projeto
   Enterprise Guide tinha uma tabela no FROM sem condicao de juncao e sem
   coluna selecionada. Com SELECT DISTINCT o efeito se anulava, ate o dia
   em que a tabela ficasse vazia - ai o resultado inteiro viraria zero
   linhas, sem erro nenhum no log. Aqui, tabela sem condicao e recusada,
   a menos que o usuario marque cruzamento total explicitamente.

2. Tipo incompativel e avisado antes de submeter. A etapa 2 do modelo
   Audit falhou com "components that are of different data types" porque
   um lado era char(17) e o outro numerico. A metadata ja esta no cache,
   entao da para dizer isso na hora de montar, em vez de esperar o SAS
   reclamar com uma mensagem que nao nomeia a coluna.

3. Nome de tabela e de coluna passa por validar_nome(). Vale aqui como
   vale em todo lugar que monta SQL.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from nucleo import cache
from nucleo.catalogo import validar_nome
from nucleo.consulta import Filtro, montar_where


TIPOS_JUNCAO = {
    "interna": "inner join",
    "todas da esquerda": "left join",
    "todas da direita": "right join",
    "todas dos dois lados": "full join",
}


class JuncaoInvalida(ValueError):
    """Consulta que nao da para montar com seguranca."""


@dataclass
class Fonte:
    """Uma tabela na consulta."""

    libref: str
    tabela: str
    alias: str
    colunas: list[str] = field(default_factory=list)

    via_oracle: bool = False
    """
    A tabela e trazida antes, por pass-through, e a consulta le a copia.

    Existe porque ha colunas que a LIBNAME nao carrega - geometria, no
    caso desta base. Um join do SAS nunca alcanca essas colunas; o unico
    caminho e o Oracle converter primeiro. Entao a tabela entra na
    consulta como WORK.ora_<alias>, e nao como SCHEMA.TABELA.
    """

    schema: str = ""
    """Schema no Oracle, quando diferente do nome do libref."""

    selecao_oracle: list[str] = field(default_factory=list)
    """
    As expressoes do SELECT do pass-through, ja com as conversoes.

    Guardadas aqui porque so elas sabem a forma original: em colunas ficam
    os nomes COMO CHEGAM em WORK - OG_CAR_WKT, nao OG_CAR - que e o que a
    consulta do segundo passo enxerga.
    """

    @property
    def dataset_oracle(self) -> str:
        """Nome da copia em WORK. Curto porque o SAS limita a 32."""
        return f"ora_{validar_nome(self.alias, 'alias').lower()}"[:32]

    @property
    def qualificada(self) -> str:
        if self.via_oracle:
            return f"WORK.{self.dataset_oracle}"

        lib = validar_nome(self.libref, "libref")
        mem = validar_nome(self.tabela, "tabela")
        return f"{lib}.{mem}"

    @property
    def chave_cache(self) -> str:
        return f"{self.libref.upper()}.{self.tabela.upper()}"


@dataclass
class Ligacao:
    """Como uma fonte se liga a outra ja presente na consulta."""

    esquerda: str          # alias
    direita: str           # alias
    pares: list[tuple[str, str]] = field(default_factory=list)
    tipo: str = "interna"
    cruzamento_total: bool = False

    def para_sas(self) -> str:
        if self.cruzamento_total:
            return ""

        if not self.pares:
            raise JuncaoInvalida(
                f"{self.direita}: nenhuma coluna de ligacao com {self.esquerda}. "
                f"Sem condicao, o SAS cruza todas as linhas com todas - o "
                f"resultado explode ou zera sem avisar. Escolha as colunas, ou "
                f"marque cruzamento total se for mesmo o que quer."
            )

        condicoes = [
            f"{validar_nome(self.esquerda, 'alias')}.{validar_nome(e, 'coluna')} = "
            f"{validar_nome(self.direita, 'alias')}.{validar_nome(d, 'coluna')}"
            for e, d in self.pares
        ]

        return " and ".join(condicoes)


# ============================================================
# VERIFICACAO DE TIPOS
# ============================================================

def _tipo_da(servidor: str, fonte: Fonte, coluna: str) -> tuple[str, int] | None:
    """Tipo e tamanho de uma coluna, do cache. None se ainda nao foi lida."""
    guardado = cache.ler(servidor, "colunas", fonte.chave_cache)

    if guardado is None:
        return None

    linha = guardado.dados[
        guardado.dados["name"].astype(str).str.upper() == coluna.upper()
    ]

    if linha.empty:
        return None

    return str(linha.iloc[0]["type"]), int(linha.iloc[0]["length"])


def verificar_tipos(
    servidor: str,
    fontes: dict[str, Fonte],
    ligacoes: list[Ligacao],
) -> list[str]:
    """
    Compara os dois lados de cada ligacao e devolve os problemas.

    Lista vazia significa "nada que eu consiga ver daqui" - uma tabela
    ainda nao lida nao tem metadata em cache, e ai a verificacao e
    silenciosa em vez de falsamente tranquilizadora.
    """
    problemas: list[str] = []

    for ligacao in ligacoes:
        if ligacao.cruzamento_total:
            continue

        esquerda = fontes.get(ligacao.esquerda)
        direita = fontes.get(ligacao.direita)

        if esquerda is None or direita is None:
            continue

        for coluna_e, coluna_d in ligacao.pares:
            tipo_e = _tipo_da(servidor, esquerda, coluna_e)
            tipo_d = _tipo_da(servidor, direita, coluna_d)

            if tipo_e is None or tipo_d is None:
                continue

            if tipo_e[0] != tipo_d[0]:
                problemas.append(
                    f"{esquerda.alias}.{coluna_e} e {tipo_e[0]}({tipo_e[1]}) mas "
                    f"{direita.alias}.{coluna_d} e {tipo_d[0]}({tipo_d[1]}). "
                    f"O SAS recusa comparar tipos diferentes."
                )
            elif tipo_e[0] == "char" and abs(tipo_e[1] - tipo_d[1]) > 0:
                problemas.append(
                    f"{esquerda.alias}.{coluna_e} tem {tipo_e[1]} caracteres e "
                    f"{direita.alias}.{coluna_d} tem {tipo_d[1]}. O SAS compara "
                    f"preenchendo com espaco, entao costuma funcionar - confira "
                    f"o resultado."
                )

    return problemas


# ============================================================
# MONTAGEM
# ============================================================

def _ordem(fontes: dict[str, Fonte], ligacoes: list[Ligacao]) -> list[str]:
    """
    Ordem em que as fontes entram no FROM.

    A primeira e a base; cada seguinte precisa se ligar a alguma ja
    presente. Uma fonte que nao se liga a nenhuma nao entra: e o caso do
    produto cartesiano acidental.
    """
    if not fontes:
        raise JuncaoInvalida("nenhuma tabela escolhida")

    aliases = list(fontes)
    dentro = [aliases[0]]
    pendentes = aliases[1:]

    while pendentes:
        entrou = None

        for alias in pendentes:
            liga = any(
                (l.direita == alias and l.esquerda in dentro)
                or (l.esquerda == alias and l.direita in dentro)
                for l in ligacoes
            )

            if liga:
                entrou = alias
                break

        if entrou is None:
            soltas = ", ".join(pendentes)
            raise JuncaoInvalida(
                f"sem ligacao com o resto da consulta: {soltas}. Cada tabela "
                f"precisa se ligar a alguma das anteriores por pelo menos uma "
                f"coluna."
            )

        dentro.append(entrou)
        pendentes.remove(entrou)

    return dentro


def montar_sql(
    fontes: dict[str, Fonte],
    ligacoes: list[Ligacao],
    filtros: list[Filtro] | None = None,
    destino: str = "resultado",
    distinto: bool = True,
    limite: int | None = None,
) -> str:
    """
    Monta o PROC SQL da consulta.

    O SQL e devolvido como texto para a tela mostrar antes de executar.
    Ver a consulta que vai rodar e o que permite discordar dela.
    """
    ordem = _ordem(fontes, ligacoes)
    alvo = validar_nome(destino, "dataset de destino")

    # ---- colunas ----
    selecionadas: list[str] = []

    for alias in ordem:
        fonte = fontes[alias]
        seguro = validar_nome(alias, "alias")

        if fonte.colunas:
            selecionadas += [
                f"{seguro}.{validar_nome(c, 'coluna')}" for c in fonte.colunas
            ]
        else:
            selecionadas.append(f"{seguro}.*")

    if not selecionadas:
        raise JuncaoInvalida("nenhuma coluna selecionada")

    # ---- from e joins ----
    base = fontes[ordem[0]]
    partes = [f"  from {base.qualificada} {validar_nome(ordem[0], 'alias')}"]

    # Aliases ja emitidos no FROM, e nao todos os da consulta. A diferenca
    # aparece quando a ligacao aponta para uma tabela que entra depois: a
    # condicao ON sairia citando um alias que o SAS ainda nao conhece, e o
    # erro seria sobre o alias, nao sobre a ligacao que o causou.
    emitidos = [ordem[0]]

    for alias in ordem[1:]:
        fonte = fontes[alias]
        seguro = validar_nome(alias, "alias")

        ligacao = next(
            (
                l
                for l in ligacoes
                if (l.direita == alias and l.esquerda in emitidos)
                or (l.esquerda == alias and l.direita in emitidos)
            ),
            None,
        )

        if ligacao is None:
            raise JuncaoInvalida(f"{alias}: sem ligacao")

        if ligacao.cruzamento_total:
            partes.append(f"  cross join {fonte.qualificada} {seguro}")
            emitidos.append(alias)
            continue

        tipo = TIPOS_JUNCAO.get(ligacao.tipo)

        if tipo is None:
            raise JuncaoInvalida(f"tipo de juncao desconhecido: {ligacao.tipo!r}")

        partes.append(f"  {tipo} {fonte.qualificada} {seguro}")
        partes.append(f"    on {ligacao.para_sas()}")
        emitidos.append(alias)

    # ---- where ----
    onde = montar_where(filtros or [])

    # outobs limita o que o SAS grava, entao a amostra nao paga o preco de
    # materializar o resultado inteiro para depois jogar fora. nowarn cala o
    # aviso de truncamento, que aqui e a intencao e nao um problema.
    abertura = f"proc sql outobs={int(limite)} nowarn;" if limite is not None else "proc sql;"

    linhas = [
        abertura,
        f"  create table work.{alvo} as",
        f"  select{' distinct' if distinto else ''}",
        "    " + ",\n    ".join(selecionadas),
    ]
    linhas += partes

    if onde:
        linhas.append(f"  where {onde}")

    linhas.append(";")
    linhas.append("quit;")

    return "\n".join(linhas)


def resumo(fontes: dict[str, Fonte], ligacoes: list[Ligacao]) -> pd.DataFrame:
    """Uma linha por ligacao, para a tela mostrar o que foi montado."""
    linhas = []

    for ligacao in ligacoes:
        esquerda = fontes.get(ligacao.esquerda)
        direita = fontes.get(ligacao.direita)

        linhas.append(
            {
                "de": esquerda.chave_cache if esquerda else ligacao.esquerda,
                "para": direita.chave_cache if direita else ligacao.direita,
                "tipo": "cruzamento total" if ligacao.cruzamento_total else ligacao.tipo,
                "por": ", ".join(f"{e} = {d}" for e, d in ligacao.pares) or "—",
            }
        )

    return pd.DataFrame(linhas)
