"""
Cache em disco do catalogo.

Enumerar o catalogo e caro: cada listagem de tabelas consulta o catalogo
remoto do DB2, e cada leitura de colunas abre a tabela. Refazer isso a
cada conexao desperdicaria minutos por sessao para obter, quase sempre,
exatamente o mesmo resultado - estrutura de schema muda raramente.

Entao o catalogo vira arquivo. Consequencias:

  - reconectar nao custa nada: a tela abre com o que ja se sabe;
  - a busca por coluna passa a ser possivel, porque existe onde procurar
    sem varrer 70 libraries a cada tecla;
  - o indice cresce sozinho, conforme o usuario navega.

O QUE O CACHE NAO E
Nao e fonte de verdade. E uma copia datada. Toda leitura devolve tambem
QUANDO foi gravada, e a interface mostra isso - um catalogo de tres
semanas atras pode nao ter a tabela criada ontem. Extracao de dados nunca
passa por aqui: o cache guarda estrutura, nunca conteudo.

ONDE FICA
Em catalogo/<servidor>/, fora do versionamento. E dado local de quem usa,
e revela a estrutura interna dos schemas.

PERMISSAO
O que cada um enxerga depende do seu acesso: uma tabela que o usuario nao
pode ler nao aparece na listagem e portanto nao entra no cache. Como o
arquivo e local, ele reflete a visao de quem o construiu - o que esta
correto para uso individual, e seria errado se algum dia isso virasse
cache compartilhado.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd


RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "catalogo"

SEGURO = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


@dataclass(frozen=True)
class Entrada:
    """Um recorte do catalogo, com a data em que foi lido."""

    dados: pd.DataFrame
    quando: datetime

    @property
    def idade(self) -> timedelta:
        return datetime.now() - self.quando

    def descricao_da_idade(self) -> str:
        segundos = self.idade.total_seconds()

        if segundos < 90:
            return "agora"
        if segundos < 3600:
            return f"há {int(segundos // 60)} min"
        if segundos < 86400:
            return f"há {int(segundos // 3600)} h"

        dias = int(segundos // 86400)
        return "ontem" if dias == 1 else f"há {dias} dias"


def _arquivo(servidor: str, tipo: str, chave: str) -> Path:
    """
    Caminho do arquivo de cache.

    Os tres pedacos entram no nome de um arquivo, entao passam por uma
    lista branca: sao nomes de servidor, de library e de tabela, nunca
    texto livre. Recusar e mais simples do que sanear.
    """
    for pedaco, papel in ((servidor, "servidor"), (tipo, "tipo"), (chave, "chave")):
        if not SEGURO.match(pedaco or ""):
            raise ValueError(f"{papel} invalido para nome de arquivo: {pedaco!r}")

    return PASTA / servidor / tipo / f"{chave}.json"


def ler(servidor: str, tipo: str, chave: str) -> Entrada | None:
    """Devolve o que esta em cache, ou None."""
    caminho = _arquivo(servidor, tipo, chave)

    if not caminho.exists():
        return None

    try:
        bruto = json.loads(caminho.read_text(encoding="utf-8"))
        quando = datetime.fromisoformat(bruto["quando"])

        # Gravado vazio por versao anterior a 15/09/2026, sem o cabecalho:
        # nao da para saber que colunas teria. Conta como nao lido, e a tela
        # oferece ler de novo - que e o que conserta o arquivo.
        if "colunas" not in bruto and not bruto["dados"]:
            return None

        # As colunas vem gravadas a parte porque uma lista de registros
        # VAZIA nao carrega esquema nenhum: sem isto, uma library sem
        # tabelas voltava do cache como um quadro sem colunas, e quem
        # pedisse dados["memname"] levava KeyError - derrubando a tela
        # inteira por causa de uma library vazia.
        dados = pd.DataFrame(bruto["dados"], columns=bruto.get("colunas") or None)
    except Exception:
        # cache corrompido nao pode derrubar a tela; vale reconstruir
        return None

    return Entrada(dados=dados, quando=quando)


def gravar(servidor: str, tipo: str, chave: str, dados: pd.DataFrame) -> None:
    """
    Guarda um recorte do catalogo com a data de agora.

    ATENCAO AO TIPO: tudo vira TEXTO aqui (astype(str)), e volta como texto
    na leitura. E o que mantem o JSON simples e o cache legivel a olho nu,
    mas significa que o quadro que sai de ler() NAO tem os tipos do quadro
    que entrou.

    A pegadinha e o booleano: False vira a string "False", que em Python e
    verdadeira. Quem guarda coluna booleana precisa normalizar na leitura -
    ver oracle._restaurar, escrito depois de um ~ sobre texto derrubar a
    aba de dados inteira.
    """
    caminho = _arquivo(servidor, tipo, chave)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    conteudo = {
        "servidor": servidor,
        "tipo": tipo,
        "chave": chave,
        "quando": datetime.now().isoformat(timespec="seconds"),
        "colunas": [str(c) for c in dados.columns],
        "dados": dados.fillna("").astype(str).to_dict(orient="records"),
    }

    caminho.write_text(
        json.dumps(conteudo, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )


def esquecer(servidor: str, tipo: str | None = None, chave: str | None = None) -> int:
    """
    Apaga o que estiver em cache. Devolve quantos arquivos sairam.

    Sem tipo, apaga o servidor inteiro. Com tipo e sem chave, apaga aquele
    tipo todo.
    """
    if tipo is None:
        alvo = PASTA / servidor
        padrao = "**/*.json"
    elif chave is None:
        alvo = PASTA / servidor / tipo
        padrao = "*.json"
    else:
        arquivo = _arquivo(servidor, tipo, chave)
        if arquivo.exists():
            arquivo.unlink()
            return 1
        return 0

    if not alvo.exists():
        return 0

    saiu = 0
    for arquivo in alvo.glob(padrao):
        arquivo.unlink()
        saiu += 1

    return saiu


def cobertura(servidor: str) -> pd.DataFrame:
    """
    O que ja foi indexado neste servidor.

    Alimenta o aviso da tela de busca: sem isso, uma busca que nao acha
    nada e ambigua - pode nao existir, ou so nao ter sido lido ainda.
    """
    pasta = PASTA / servidor

    if not pasta.exists():
        return pd.DataFrame(columns=["tipo", "chave", "linhas", "quando"])

    linhas = []

    for arquivo in sorted(pasta.glob("*/*.json")):
        try:
            bruto = json.loads(arquivo.read_text(encoding="utf-8"))
        except Exception:
            continue

        linhas.append(
            {
                "tipo": arquivo.parent.name,
                "chave": arquivo.stem,
                "linhas": len(bruto.get("dados", [])),
                "quando": bruto.get("quando", ""),
            }
        )

    return pd.DataFrame(linhas)


def buscar_colunas(servidor: str, termo: str, limite: int = 100) -> pd.DataFrame:
    """
    Procura um termo entre as colunas ja indexadas.

    So enxerga o que ja foi lido - e por isso a tela precisa mostrar a
    cobertura junto do resultado. Uma busca que nao acha nada num catalogo
    parcialmente indexado nao prova ausencia.
    """
    pasta = PASTA / servidor / "colunas"
    procurado = (termo or "").strip().upper()

    if not procurado or not pasta.exists():
        return pd.DataFrame(columns=["libref", "tabela", "coluna", "tipo", "rotulo"])

    achados = []

    for arquivo in sorted(pasta.glob("*.json")):
        try:
            bruto = json.loads(arquivo.read_text(encoding="utf-8"))
        except Exception:
            continue

        # a chave e LIBREF.TABELA
        partes = bruto.get("chave", "").split(".", 1)

        if len(partes) != 2:
            continue

        libref, tabela = partes

        for linha in bruto.get("dados", []):
            nome = str(linha.get("name", ""))
            rotulo = str(linha.get("label", ""))

            if procurado in nome.upper() or procurado in rotulo.upper():
                achados.append(
                    {
                        "libref": libref,
                        "tabela": tabela,
                        "coluna": nome,
                        "tipo": linha.get("type", ""),
                        "rotulo": rotulo,
                    }
                )

                if len(achados) >= limite:
                    return pd.DataFrame(achados)

    return pd.DataFrame(achados)
