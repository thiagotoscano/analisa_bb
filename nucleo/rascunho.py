"""
Rascunho de consulta e sua promocao a modelo.

A plataforma ja sabia montar consulta com varias tabelas (juncao.py) e ja
sabia executar modelo publicado (executor.py). O que faltava era a ponte:
transformar a consulta que alguem acabou de montar na tela num modelo que
outra pessoa executa amanha.

O QUE SE SALVA, E POR QUE

Salvar so o SQL gerado seria mais simples e deixaria o modelo inerte:
mudar um filtro exigiria editar SQL a mao, e reabrir na tela ficaria fora
de alcance. Entao o que se grava e a MONTAGEM - fontes, ligacoes, filtros
- e o .sas e derivado dela.

Os dois vao para o disco. O YAML e o que a tela reabre; o .sas e o que o
executor roda, sem que executor.py precise saber que existe tela. E o
.sas versionado continua sendo o que se le para conferir o que o modelo
faz de verdade, que e meio caminho de uma auditoria.

FILTRO FIXO E FILTRO AJUSTAVEL

Um filtro promovido a parametro sai do SQL e passa a vir do formulario na
execucao. Nao ha mecanismo novo para isso: parametros.py ja converte
escalar em macro variavel tipada e lista em dataset em WORK. O rascunho
so declara o parametro; quem executa nem sabe que aquilo comecou como
filtro de uma exploracao.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from nucleo import juncao
from nucleo.catalogo import validar_nome
from nucleo.consulta import Filtro, operadores_para
from nucleo.juncao import Fonte, Ligacao
from nucleo.modelo import DIRETORIO_MODELOS, Modelo


PROGRAMA = "01_consulta.sas"
DATASET = "resultado"

ID_VALIDO = re.compile(r"^[a-z][a-z0-9_]{2,31}$")

# Tipo de coluna do catalogo -> tipo de parametro do modelo. Filtro de
# lista vira parametro de lista: e o unico caminho que aceita milhares de
# itens, porque vira dataset em WORK e nao clausula IN.
TIPO_PARAMETRO = {
    ("texto", False): "texto",
    ("texto", True): "lista_texto",
    ("numero", False): "numero",
    ("numero", True): "lista_inteiros",
    ("data", False): "data",
    ("data", True): "lista_texto",
}


class RascunhoInvalido(ValueError):
    """Montagem que nao da para publicar."""


@dataclass
class Rascunho:
    """A consulta em construcao, antes de virar modelo."""

    fontes: dict[str, Fonte] = field(default_factory=dict)
    ligacoes: list[Ligacao] = field(default_factory=list)
    filtros: list[Filtro] = field(default_factory=list)
    distinto: bool = True

    sequencia: int = 0
    """
    Quantos aliases ja foram dados nesta sessao de montagem.

    Contador, e nao contagem de fontes: alias removido nao volta a ser
    usado. Se t2 fosse removido e a proxima tabela virasse t2 de novo,
    qualquer referencia sobrevivente a t2 passaria a apontar para outra
    tabela - e a consulta rodaria dando resultado errado, sem erro.
    """

    # ---------- montagem ----------

    def acrescentar(self, libref: str, tabela: str, colunas: list[str] | None = None) -> str:
        """
        Poe uma tabela no rascunho e devolve o alias dado a ela.

        O alias e t1, t2, t3... e nao o nome da tabela, porque a mesma
        tabela pode entrar duas vezes na mesma consulta - hierarquia,
        auto-relacionamento - e ai o nome nao distingue.
        """
        validar_nome(libref, "libref")
        validar_nome(tabela, "tabela")

        self.sequencia += 1
        alias = f"t{self.sequencia}"

        self.fontes[alias] = Fonte(
            libref=libref.upper(),
            tabela=tabela.upper(),
            alias=alias,
            colunas=list(colunas or []),
        )

        return alias

    def remover(self, alias: str) -> None:
        """
        Tira uma tabela, e com ela tudo que dependia dela.

        Ligacao e filtro orfaos nao sao lixo inofensivo: uma ligacao para
        um alias que nao existe mais faz montar_sql recusar a consulta
        inteira, com uma mensagem sobre um alias que o usuario nao ve mais
        na tela.
        """
        self.fontes.pop(alias, None)
        self.ligacoes = [
            l for l in self.ligacoes if alias not in (l.esquerda, l.direita)
        ]
        self.filtros = [f for f in self.filtros if f.alias != alias]

    # ---------- geracao ----------

    def sql(self) -> str:
        """O PROC SQL da consulta, com os filtros fixos ja embutidos."""
        if not self.fontes:
            raise RascunhoInvalido("Nenhuma tabela no rascunho.")

        return juncao.montar_sql(
            self.fontes,
            self.ligacoes,
            self.filtros,
            destino=DATASET,
            distinto=self.distinto,
        )

    def parametros(self) -> list[dict[str, Any]]:
        """
        Os parametros declarados pelos filtros promovidos.

        Um filtro "entre" gera dois parametros - inicio e fim - porque o
        formulario precisa pedir os dois.
        """
        declarados: list[dict[str, Any]] = []

        for filtro in self.filtros:
            if not filtro.parametro:
                continue

            operador = operadores_para(filtro.tipo).get(filtro.operador, "")
            lista = operador == "in"
            tipo = TIPO_PARAMETRO.get((filtro.tipo, lista), "texto")

            declarado: dict[str, Any] = {
                "id": filtro.parametro,
                "titulo": f"{filtro.coluna} ({filtro.operador})",
                "tipo": tipo,
                "obrigatorio": True,
                "origem": ["digitacao", "planilha"] if lista else ["digitacao"],
            }

            if lista:
                # o dataset de parametro precisa ter a coluna com o mesmo
                # nome da coluna filtrada: a subconsulta gerada le por nome
                declarado["coluna_planilha"] = filtro.coluna.upper()

            declarados.append(declarado)

            if operador == "between":
                declarados.append(
                    {
                        "id": f"{filtro.parametro}_final",
                        "titulo": f"{filtro.coluna} (ate)",
                        "tipo": tipo,
                        "obrigatorio": True,
                        "origem": ["digitacao"],
                    }
                )

        return declarados

    def conferir(self) -> list[str]:
        """
        Problemas que impedem publicar, em linguagem de quem montou.

        Devolve lista em vez de levantar no primeiro: quem esta montando
        prefere ver os tres problemas de uma vez a corrigir um, salvar, e
        descobrir o proximo.
        """
        problemas: list[str] = []

        if not self.fontes:
            problemas.append("Nenhuma tabela escolhida.")

        ids = [f.parametro for f in self.filtros if f.parametro]
        repetidos = sorted({i for i in ids if ids.count(i) > 1})

        if repetidos:
            problemas.append(
                f"Dois filtros usam o mesmo nome de parametro: {', '.join(repetidos)}. "
                f"Um sobrescreveria o outro na execucao."
            )

        for nome in ids:
            if not ID_VALIDO.match(nome or ""):
                problemas.append(
                    f"Nome de parametro invalido: {nome!r}. Use minusculas, "
                    f"numeros e sublinhado, comecando por letra."
                )

        try:
            self.sql()
        except Exception as erro:
            problemas.append(str(erro))

        return problemas

    # ---------- ida e volta para o YAML ----------

    def para_dicionario(self) -> dict[str, Any]:
        return {
            "distinto": self.distinto,
            "fontes": [
                {
                    "alias": f.alias,
                    "libref": f.libref,
                    "tabela": f.tabela,
                    "colunas": list(f.colunas),
                }
                for f in self.fontes.values()
            ],
            "ligacoes": [
                {
                    "esquerda": l.esquerda,
                    "direita": l.direita,
                    "tipo": l.tipo,
                    "cruzamento_total": l.cruzamento_total,
                    "pares": [list(p) for p in l.pares],
                }
                for l in self.ligacoes
            ],
            "filtros": [
                {
                    "alias": f.alias,
                    "coluna": f.coluna,
                    "tipo": f.tipo,
                    "operador": f.operador,
                    "valor": _para_yaml(f.valor),
                    "valor_final": _para_yaml(f.valor_final),
                    "parametro": f.parametro,
                }
                for f in self.filtros
            ],
        }


def de_dicionario(dados: dict[str, Any]) -> Rascunho:
    """Reconstroi o rascunho gravado no modelo.yaml."""
    dados = dados or {}

    fontes = {
        f["alias"]: Fonte(
            libref=f["libref"],
            tabela=f["tabela"],
            alias=f["alias"],
            colunas=list(f.get("colunas") or []),
        )
        for f in dados.get("fontes", [])
    }

    ligacoes = [
        Ligacao(
            esquerda=l["esquerda"],
            direita=l["direita"],
            pares=[tuple(p) for p in l.get("pares", [])],
            tipo=l.get("tipo", "interna"),
            cruzamento_total=bool(l.get("cruzamento_total", False)),
        )
        for l in dados.get("ligacoes", [])
    ]

    filtros = [
        Filtro(
            coluna=f["coluna"],
            tipo=f.get("tipo", "texto"),
            operador=f.get("operador", "igual a"),
            valor=_do_yaml(f.get("valor"), f.get("tipo", "texto")),
            valor_final=_do_yaml(f.get("valor_final"), f.get("tipo", "texto")),
            alias=f.get("alias", ""),
            parametro=f.get("parametro", ""),
        )
        for f in dados.get("filtros", [])
    ]

    usados = [int(a[1:]) for a in fontes if a[1:].isdigit()]

    return Rascunho(
        fontes=fontes,
        ligacoes=ligacoes,
        filtros=filtros,
        distinto=bool(dados.get("distinto", True)),
        sequencia=max(usados) if usados else 0,
    )


def _para_yaml(valor: Any) -> Any:
    """Data vira texto ISO; o resto passa como esta."""
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()[:10]

    return valor


def _do_yaml(valor: Any, tipo: str) -> Any:
    """
    Desfaz _para_yaml na leitura.

    Filtro de data guarda o valor como texto ISO, mas o gerador de SQL
    recusa data em texto de proposito - interpretar "01/02/2026" exigiria
    adivinhar entre dia/mes e mes/dia. Sem esta conversao, reabrir um
    modelo com filtro de data fixo falharia na hora de mostrar o SQL, e a
    culpa pareceria ser do filtro que o usuario acabou de ver na tela.
    """
    if tipo != "data" or valor in (None, ""):
        return valor

    if isinstance(valor, datetime):
        return valor.date()

    if isinstance(valor, date):
        return valor

    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return valor


# ============================================================
# PUBLICACAO
# ============================================================

def impressao_de(texto: str) -> str:
    """Digest curto do .sas, para detectar edicao manual depois."""
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


def descolou(modelo: Modelo) -> bool:
    """
    O .sas foi editado a mao depois de gerado?

    Modelo escrito a mao nunca descola: ele nao tem impressao registrada,
    porque nunca foi gerado.
    """
    if modelo.origem != "tela" or not modelo.impressao:
        return False

    caminho = modelo.diretorio / PROGRAMA

    if not caminho.exists():
        return True

    return impressao_de(caminho.read_text(encoding="utf-8")) != modelo.impressao


def _cabecalho(nome: str, usuario: str, rascunho: Rascunho) -> str:
    fontes = ", ".join(
        f"{f.libref}.{f.tabela} ({a})" for a, f in rascunho.fontes.items()
    )

    return "\n".join(
        [
            "/* " + "=" * 69,
            f"   {nome}",
            "   " + "-" * 69,
            "   Gerado pela aba Criar modelo. A montagem que produziu este",
            "   arquivo esta em modelo.yaml, na secao consulta: - e de la que a",
            "   tela reabre o modelo para edicao.",
            "",
            "   Editar este arquivo a mao e legitimo, e o formato e o mesmo de",
            "   qualquer modelo escrito a mao. Mas a tela passa a avisar que ele",
            "   descolou do YAML, e salvar de novo pela tela desfaria a edicao.",
            "",
            f"   Fontes: {fontes}",
            f"   Por: {usuario or 'nao identificado'}",
            f"   Em: {datetime.now().isoformat(timespec='minutes')}",
            "",
            f"   Saida: work.{DATASET}",
            "   " + "=" * 69 + " */",
            "",
        ]
    )


def publicar(
    rascunho: Rascunho,
    id_modelo: str,
    nome: str,
    descricao: str = "",
    servidor: str = "ANL08",
    usuario: str = "",
    versao: str = "0.1.0",
    diretorio: Path | None = None,
    sobrescrever: bool = False,
) -> Path:
    """
    Grava modelo.yaml e o .sas gerado, e devolve o diretorio do modelo.

    Recusa sobrescrever por padrao. Um modelo publicado pode ja ter sido
    executado por outra pessoa, e trocar o conteudo por baixo de um id que
    alguem ja usa e o tipo de coisa que so se descobre depois.
    """
    if not ID_VALIDO.match(id_modelo or ""):
        raise RascunhoInvalido(
            f"Id invalido: {id_modelo!r}. Use minusculas, numeros e sublinhado, "
            f"comecando por letra - ele vira o nome da pasta em modelos/."
        )

    problemas = rascunho.conferir()

    if problemas:
        raise RascunhoInvalido(" ".join(problemas))

    alvo = (diretorio or DIRETORIO_MODELOS) / id_modelo

    if alvo.exists() and not sobrescrever:
        raise RascunhoInvalido(
            f"Ja existe um modelo com o id {id_modelo!r}. Escolha outro id, "
            f"ou confirme a substituicao."
        )

    programa = _cabecalho(nome, usuario, rascunho) + rascunho.sql() + "\n"

    contrato: dict[str, Any] = {
        "id": id_modelo,
        "nome": nome or id_modelo,
        "versao": versao,
        "servidor": servidor,
        "origem": "tela",
        "descricao": descricao or f"Consulta montada na tela por {usuario or 'usuario'}.",
        "parametros": rascunho.parametros(),
        "etapas": [
            {
                "id": "consulta",
                "programa": PROGRAMA,
                "descricao": "Consulta montada na tela",
            }
        ],
        "saidas": [
            {"dataset": DATASET, "rotulo": nome or id_modelo, "formatos": ["xlsx", "csv"]}
        ],
        "consulta": rascunho.para_dicionario(),
        "impressao": impressao_de(programa),
    }

    alvo.mkdir(parents=True, exist_ok=True)
    (alvo / PROGRAMA).write_text(programa, encoding="utf-8")
    (alvo / "modelo.yaml").write_text(
        yaml.safe_dump(contrato, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    return alvo


def amostrar(sas, rascunho: Rascunho, limite: int | None = 100):
    """
    Roda a consulta em construcao e devolve (dados, ignorados).

    Ver o resultado antes de publicar e o que separa um modelo conferido
    de um modelo plausivel. A aba Consultar dados ja fazia isso para uma
    tabela; aqui vale para a montagem inteira.

    Filtro promovido a parametro fica de FORA da amostra, e a lista deles
    volta junto para a tela dizer quais foram. O valor desses filtros so
    existe na execucao - referenciar &nome agora daria erro de macro
    variavel nao resolvida, e inventar um valor mostraria um resultado que
    nao corresponde a nada.
    """
    fixos = [f for f in rascunho.filtros if not f.parametro]
    ignorados = [f.coluna for f in rascunho.filtros if f.parametro]

    sql = juncao.montar_sql(
        rascunho.fontes,
        rascunho.ligacoes,
        fixos,
        destino=DATASET,
        distinto=rascunho.distinto,
        limite=limite,
    )

    log = sas.submit(sql, results="TEXT").get("LOG", "")

    if "ERROR:" in log.upper():
        primeira = next(
            (l.strip() for l in log.splitlines() if l.strip().upper().startswith("ERROR")),
            "erro sem linha ERROR identificavel",
        )
        raise RascunhoInvalido(primeira[:300])

    return sas.sasdata2dataframe(table=DATASET, libref="WORK"), ignorados


def excluir(modelo: Modelo) -> None:
    """
    Apaga um modelo criado pela tela.

    So os de origem tela. Um modelo escrito a mao pode ter etapas, dados
    de referencia e historico que a tela nao sabe reproduzir - apagar pela
    interface seria perda desproporcional a um clique.
    """
    if modelo.origem != "tela":
        raise RascunhoInvalido(
            f"{modelo.id} foi escrito a mao. Apague a pasta pelo Git, onde a "
            f"remocao fica registrada."
        )

    for arquivo in sorted(modelo.diretorio.iterdir()):
        arquivo.unlink()

    modelo.diretorio.rmdir()
