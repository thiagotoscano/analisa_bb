"""
Leitura e validacao do contrato de um modelo.

Um modelo e um diretorio versionado, nao codigo da plataforma: para
acrescentar uma analise nova nao se altera o app, cria-se uma pasta em
modelos/ com um modelo.yaml e os arquivos .sas das etapas.

O contrato ja nasce com etapas encadeadas e parametro do tipo lista.
Nenhum dos dois e enfeite - o modelo Audit, que e o piloto, tem seis
etapas dependentes entre si e recebe como entrada uma lista de operacoes
(47 na execucao de referencia). Um contrato que so soubesse programa
unico e parametro escalar precisaria ser reescrito na primeira analise.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


RAIZ = Path(__file__).resolve().parent.parent
DIRETORIO_MODELOS = RAIZ / "modelos"

TIPOS_PARAMETRO = {"inteiro", "numero", "texto", "data", "lista_inteiros", "lista_texto"}
TIPOS_LISTA = {"lista_inteiros", "lista_texto"}


class ModeloInvalido(ValueError):
    """Contrato que nao pode ser executado com seguranca."""


@dataclass(frozen=True)
class Parametro:
    id: str
    titulo: str
    tipo: str
    obrigatorio: bool = False
    origem: tuple[str, ...] = ("digitacao",)
    coluna_planilha: str = ""
    max_itens: int = 5000
    ajuda: str = ""

    @property
    def e_lista(self) -> bool:
        return self.tipo in TIPOS_LISTA

    @property
    def dataset(self) -> str:
        """Nome do dataset em WORK onde a lista e materializada."""
        return f"p_{self.id}"[:32]


@dataclass(frozen=True)
class Etapa:
    id: str
    programa: str
    depende: tuple[str, ...] = ()
    descricao: str = ""


@dataclass(frozen=True)
class Saida:
    dataset: str
    rotulo: str
    formatos: tuple[str, ...] = ("csv",)


@dataclass(frozen=True)
class Modelo:
    id: str
    nome: str
    versao: str
    servidor: str
    descricao: str
    diretorio: Path
    parametros: tuple[Parametro, ...] = ()
    etapas: tuple[Etapa, ...] = ()
    saidas: tuple[Saida, ...] = ()
    max_registros: int = 500_000
    timeout_seg: int = 1800
    observacoes: str = ""
    avisos: tuple[str, ...] = field(default=())
    referencia: dict[str, int] = field(default_factory=dict)

    origem: str = "escrito"
    """
    Quem escreveu este modelo: "escrito" a mao, ou "tela" pela aba de
    criacao.

    Nao e etiqueta. So um modelo de origem tela pode ser reaberto para
    edicao visual, porque so ele tem a montagem em consulta:. O Audit,
    com seis etapas encadeadas, nunca sera reaberto assim - e continua
    sendo um modelo de primeira classe, executado pelo mesmo caminho.
    """

    consulta: dict[str, Any] = field(default_factory=dict)
    """A montagem que gerou o .sas: fontes, ligacoes e filtros."""

    impressao: dict[str, str] = field(default_factory=dict)
    """
    Digest de cada .sas gerado, por nome de arquivo.

    Serve para uma pergunta so: o arquivo foi editado a mao depois? Se
    foi, a tela avisa e nao sobrescreve sem ordem. Editar o .sas gerado e
    legitimo - e o formato de todos os modelos - mas perder essa edicao
    em silencio, ao salvar de novo pela tela, nao seria.

    Era um digest so, de quando todo modelo de tela tinha uma etapa. Um
    modelo com fonte Oracle tem duas, e um dicionario cobre as duas sem
    obrigar os modelos ja publicados a serem regravados - ver carregar().
    """

    def parametro(self, id_: str) -> Parametro | None:
        return next((p for p in self.parametros if p.id == id_), None)

    def sas_da_etapa(self, etapa: Etapa) -> str:
        caminho = self.diretorio / etapa.programa

        if not caminho.exists():
            raise ModeloInvalido(
                f"Etapa {etapa.id}: programa nao encontrado em {caminho}"
            )

        return caminho.read_text(encoding="utf-8")


# ============================================================
# LEITURA
# ============================================================

def _impressao(bruto: Any) -> dict[str, str]:
    """
    Aceita o formato novo e o antigo.

    Ate os modelos de duas etapas, impressao era um digest unico, do
    unico programa. Um modelo publicado naquele formato continua valido:
    o valor solto e lido como sendo do 01_consulta.sas.
    """
    if isinstance(bruto, dict):
        return {str(k): str(v) for k, v in bruto.items()}

    return {"01_consulta.sas": str(bruto)} if bruto else {}


def _obrigatorio(dados: dict[str, Any], chave: str, onde: str) -> Any:
    if chave not in dados:
        raise ModeloInvalido(f"{onde}: falta a chave obrigatoria {chave!r}")
    return dados[chave]


def carregar(diretorio: Path) -> Modelo:
    """Le e valida modelo.yaml."""
    arquivo = diretorio / "modelo.yaml"

    if not arquivo.exists():
        raise ModeloInvalido(f"modelo.yaml nao encontrado em {diretorio}")

    dados = yaml.safe_load(arquivo.read_text(encoding="utf-8")) or {}

    parametros = []

    for bruto in dados.get("parametros", []):
        tipo = _obrigatorio(bruto, "tipo", f"parametro {bruto.get('id')}")

        if tipo not in TIPOS_PARAMETRO:
            raise ModeloInvalido(
                f"parametro {bruto.get('id')!r}: tipo {tipo!r} desconhecido. "
                f"Validos: {', '.join(sorted(TIPOS_PARAMETRO))}"
            )

        parametros.append(
            Parametro(
                id=_obrigatorio(bruto, "id", "parametro"),
                titulo=bruto.get("titulo", bruto["id"]),
                tipo=tipo,
                obrigatorio=bool(bruto.get("obrigatorio", False)),
                origem=tuple(bruto.get("origem", ["digitacao"])),
                coluna_planilha=bruto.get("coluna_planilha", ""),
                max_itens=int(bruto.get("max_itens", 5000)),
                ajuda=bruto.get("ajuda", ""),
            )
        )

    etapas = [
        Etapa(
            id=_obrigatorio(b, "id", "etapa"),
            programa=_obrigatorio(b, "programa", f"etapa {b.get('id')}"),
            depende=tuple(b.get("depende", [])),
            descricao=b.get("descricao", ""),
        )
        for b in dados.get("etapas", [])
    ]

    saidas = [
        Saida(
            dataset=_obrigatorio(b, "dataset", "saida"),
            rotulo=b.get("rotulo", b["dataset"]),
            formatos=tuple(b.get("formatos", ["csv"])),
        )
        for b in dados.get("saidas", [])
    ]

    limites = dados.get("limites", {}) or {}

    modelo = Modelo(
        id=_obrigatorio(dados, "id", "modelo"),
        nome=dados.get("nome", dados["id"]),
        versao=str(dados.get("versao", "0.0.0")),
        servidor=dados.get("servidor", "ANL08"),
        descricao=dados.get("descricao", ""),
        diretorio=diretorio,
        parametros=tuple(parametros),
        etapas=tuple(etapas),
        saidas=tuple(saidas),
        max_registros=int(limites.get("max_registros", 500_000)),
        timeout_seg=int(limites.get("timeout_seg", 1800)),
        observacoes=dados.get("observacoes", ""),
        avisos=tuple(dados.get("avisos", [])),
        referencia={str(k): int(v) for k, v in (dados.get("referencia") or {}).items()},
        origem=str(dados.get("origem", "escrito")),
        consulta=dados.get("consulta") or {},
        impressao=_impressao(dados.get("impressao")),
    )

    validar(modelo)
    return modelo


def validar(modelo: Modelo) -> None:
    """Recusa contratos que nao dao para executar."""
    if not modelo.etapas:
        raise ModeloInvalido(f"{modelo.id}: nenhuma etapa declarada")

    ids = [e.id for e in modelo.etapas]
    repetidos = {i for i in ids if ids.count(i) > 1}

    if repetidos:
        raise ModeloInvalido(f"{modelo.id}: etapas repetidas: {sorted(repetidos)}")

    conhecidos = set(ids)

    for etapa in modelo.etapas:
        faltando = set(etapa.depende) - conhecidos

        if faltando:
            raise ModeloInvalido(
                f"{modelo.id}: etapa {etapa.id} depende de etapa inexistente: "
                f"{sorted(faltando)}"
            )

        modelo.sas_da_etapa(etapa)  # levanta se o .sas nao existir

    ordenar(modelo.etapas)  # levanta se houver ciclo


def ordenar(etapas: tuple[Etapa, ...]) -> list[Etapa]:
    """
    Ordem topologica das etapas.

    Empate e resolvido pela ordem de declaracao no YAML, para que duas
    execucoes do mesmo modelo rodem sempre na mesma sequencia - execucao
    reproduzivel e requisito de auditoria, nao conveniencia.
    """
    pendentes = list(etapas)
    prontas: list[Etapa] = []
    feitas: set[str] = set()

    while pendentes:
        liberadas = [e for e in pendentes if set(e.depende) <= feitas]

        if not liberadas:
            travadas = sorted(e.id for e in pendentes)
            raise ModeloInvalido(
                f"dependencia circular entre as etapas: {travadas}"
            )

        for etapa in liberadas:
            prontas.append(etapa)
            feitas.add(etapa.id)
            pendentes.remove(etapa)

    return prontas


def listar(diretorio: Path = DIRETORIO_MODELOS) -> list[Modelo]:
    """Todos os modelos publicados, ordenados por nome."""
    if not diretorio.exists():
        return []

    encontrados = []

    for pasta in sorted(diretorio.iterdir()):
        if pasta.is_dir() and (pasta / "modelo.yaml").exists():
            encontrados.append(carregar(pasta))

    return sorted(encontrados, key=lambda m: m.nome)
