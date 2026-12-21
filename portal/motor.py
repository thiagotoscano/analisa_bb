"""
O motor do modelo de análise (bloco 1.2 do PLANO).

Lê analises/<id>/analise.yaml e responde, para um caso (contrato/caso.py):
- quais itens e textos valem numa versão do modelo (com "de", "ate" e
  alterações por versão; nada é apagado);
- a situação SUGERIDA dos itens objetivos (só uma pessoa confirma);
- o texto de partida de cada texto, com os dados do caso;
- as travas do envio ("Antes de enviar" das telas);
- o parecer em seções, com o título tirado do entendimento.

Sem tela e sem banco: as telas (1.3), o Word (1.5) e o portal (2) usam
estas funções. Só biblioteca padrão e PyYAML.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Optional

import yaml

from contrato import caso as ct

RAIZ = Path(__file__).resolve().parent.parent
ANALISES = RAIZ / "analises"

PREENCHIMENTOS = ("automatico", "parcial", "analista", "falta_consulta")
QUEM = ("analista", "adaptavel", "fixo", "diretoria")
SITUACOES_ITEM = ("Conforme", "Não conforme", "Pendente", "Não se aplica")
PEDEM_EXPLICACAO = ("Não conforme", "Pendente")
TIPOS_DE_SUGESTAO = ("presentes", "medidas_das_glebas", "garantido_pelo_modelo")
PARTIDA_DO_ENTENDIMENTO = "conclusao_do_entendimento"
# O que uma versão nova pode mudar num item ou texto sem duplicá-lo.
ALTERAVEIS = ("preenchimento", "obrigatorio", "quem", "orientacao", "secao", "partida", "sugestao")

MARCADOR = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")


class ModeloInvalido(ValueError):
    def __init__(self, problemas: list[str]):
        self.problemas = problemas
        super().__init__("; ".join(problemas))


class AnaliseInvalida(ValueError):
    """O caso não serve a este modelo, ou a análise aponta outra versão."""


# ============================================================
# O MODELO
# ============================================================

def _chave(versao: str) -> tuple[int, ...]:
    return tuple(int(p) for p in str(versao).split("."))


@dataclass
class Versao:
    versao: str
    data: str
    motivo: str


@dataclass
class Secao:
    id: str
    titulo: str


@dataclass
class Entendimento:
    id: str
    titulo: str
    conclusao: str = ""
    aceita_pendencia: bool = True


@dataclass
class CampoDoCaso:
    id: str
    rotulo: str
    obrigatorio: bool = False


@dataclass
class Item:
    id: str
    nome: str
    grupo: str
    preenchimento: str
    secao: str
    de: str
    fonte: str = ""
    orientacao: str = ""
    sugestao: Optional[dict] = None
    ate: str = ""
    alteracoes: dict = field(default_factory=dict)


@dataclass
class Texto:
    id: str
    titulo: str
    secao: str
    quem: str
    de: str
    obrigatorio: bool = False
    orientacao: str = ""
    partida: str = ""
    ate: str = ""
    alteracoes: dict = field(default_factory=dict)


def _vale_em(elemento, versao: str) -> bool:
    return _chave(elemento.de) <= _chave(versao) and (
        not elemento.ate or _chave(versao) < _chave(elemento.ate)
    )


def _como_em(elemento, versao: str):
    """O elemento com as alterações publicadas até a versão."""
    vigente = copy.copy(elemento)
    for quando in sorted(elemento.alteracoes, key=_chave):
        if _chave(quando) <= _chave(versao):
            for nome, valor in elemento.alteracoes[quando].items():
                setattr(vigente, nome, valor)
    return vigente


@dataclass
class Vista:
    """O modelo como estava numa versão: o que a análise enxerga."""

    modelo: "ModeloAnalise"
    versao: str
    itens: list[Item]
    textos: list[Texto]

    @property
    def secoes(self) -> list[Secao]:
        return self.modelo.secoes

    @property
    def entendimentos(self) -> list[Entendimento]:
        return self.modelo.entendimentos

    def item(self, id_: str) -> Item:
        return next(i for i in self.itens if i.id == id_)

    def texto(self, id_: str) -> Texto:
        return next(t for t in self.textos if t.id == id_)

    def entendimento(self, id_: str) -> Optional[Entendimento]:
        return next((e for e in self.entendimentos if e.id == id_), None)


@dataclass
class ModeloAnalise:
    id: str
    nome: str
    contrato: str
    captura: str
    versoes: list[Versao]
    secoes: list[Secao]
    secao_das_pendencias: str
    entendimentos: list[Entendimento]
    campos_do_caso: list[CampoDoCaso]
    itens: list[Item]
    textos: list[Texto]

    @property
    def versao_atual(self) -> str:
        return self.versoes[-1].versao

    def na_versao(self, versao: str) -> Vista:
        if versao not in {v.versao for v in self.versoes}:
            raise AnaliseInvalida(f"o modelo {self.id} não tem a versão {versao}")
        return Vista(
            modelo=self,
            versao=versao,
            itens=[_como_em(i, versao) for i in self.itens if _vale_em(i, versao)],
            textos=[_como_em(t, versao) for t in self.textos if _vale_em(t, versao)],
        )

    def rotulo(self, campo: str) -> str:
        return next((c.rotulo for c in self.campos_do_caso if c.id == campo), campo)

    def diferencas(self, de: str, para: str) -> list[tuple[str, str, str]]:
        """(Incluído | Aposentado | Alterado, item | texto, nome), para o editor."""
        resultado = []
        for tipo, lista, nome in (("item", self.itens, "nome"), ("texto", self.textos, "titulo")):
            for elemento in lista:
                antes, depois = _vale_em(elemento, de), _vale_em(elemento, para)
                if depois and not antes:
                    resultado.append(("Incluído", tipo, getattr(elemento, nome)))
                elif antes and not depois:
                    resultado.append(("Aposentado", tipo, getattr(elemento, nome)))
                elif antes and depois:
                    a, b = _como_em(elemento, de), _como_em(elemento, para)
                    if any(getattr(a, c, None) != getattr(b, c, None) for c in ALTERAVEIS):
                        resultado.append(("Alterado", tipo, getattr(elemento, nome)))
        return resultado


# ============================================================
# LEITURA E CONFERÊNCIA DO YAML
# ============================================================

def _lista(dados, chave, problemas) -> list:
    valor = dados.get(chave)
    if not isinstance(valor, list) or not valor:
        problemas.append(f"{chave}: lista obrigatória")
        return []
    return valor


def _construir(classe, bruto, onde, problemas):
    if not isinstance(bruto, dict):
        problemas.append(f"{onde}: esperava um objeto")
        return None
    conhecidos = set(classe.__dataclass_fields__)
    for sobra in sorted(set(bruto) - conhecidos):
        problemas.append(f"{onde}.{sobra}: chave desconhecida")
    dados = {k: v for k, v in bruto.items() if k in conhecidos}
    for chave in ("de", "ate", "versao", "data"):
        if chave in dados and dados[chave] is not None:
            dados[chave] = str(dados[chave])
    if "alteracoes" in dados:
        dados["alteracoes"] = {str(k): v for k, v in (dados["alteracoes"] or {}).items()}
    try:
        return classe(**dados)
    except TypeError as erro:
        faltam = re.findall(r"'(\w+)'", str(erro))
        problemas.append(f"{onde}: falta {', '.join(faltam) or erro}")
        return None


def _unicos(lista, onde, problemas) -> None:
    vistos = set()
    for elemento in lista:
        if elemento.id in vistos:
            problemas.append(f"{onde}: id repetido '{elemento.id}'")
        vistos.add(elemento.id)


def _conferir(m: ModeloAnalise, problemas: list[str]) -> None:
    versoes = [v.versao for v in m.versoes]
    try:
        if [_chave(v) for v in versoes] != sorted(_chave(v) for v in versoes):
            problemas.append("versoes: fora de ordem")
    except ValueError:
        problemas.append("versoes: use números como 1.0, 1.1")
        return

    secoes = {s.id for s in m.secoes}
    campos = {c.id for c in m.campos_do_caso}
    for nome, lista in (("secoes", m.secoes), ("entendimentos", m.entendimentos),
                        ("campos_do_caso", m.campos_do_caso), ("itens", m.itens), ("textos", m.textos)):
        _unicos(lista, nome, problemas)

    if m.secao_das_pendencias not in secoes:
        problemas.append(f"secao_das_pendencias: seção '{m.secao_das_pendencias}' não existe")

    for tipo, lista in (("itens", m.itens), ("textos", m.textos)):
        for e in lista:
            onde = f"{tipo}.{e.id}"
            if e.de not in versoes:
                problemas.append(f"{onde}.de: versão '{e.de}' não publicada")
            if e.ate and (e.ate not in versoes or _chave(e.ate) <= _chave(e.de)):
                problemas.append(f"{onde}.ate: '{e.ate}' precisa ser versão publicada depois de '{e.de}'")
            for quando, mudancas in e.alteracoes.items():
                if quando not in versoes:
                    problemas.append(f"{onde}.alteracoes: versão '{quando}' não publicada")
                for chave in set(mudancas or {}) - set(ALTERAVEIS):
                    problemas.append(f"{onde}.alteracoes.{quando}.{chave}: não pode mudar por versão")
            # cada estado publicado do elemento precisa estar certo
            for versao in versoes:
                if _vale_em(e, versao):
                    _conferir_estado(_como_em(e, versao), f"{onde} (v{versao})", secoes, campos, problemas)


def _conferir_estado(e, onde, secoes, campos, problemas) -> None:
    if e.secao not in secoes:
        problemas.append(f"{onde}.secao: '{e.secao}' não existe")
    if isinstance(e, Item):
        if e.preenchimento not in PREENCHIMENTOS:
            problemas.append(f"{onde}.preenchimento: '{e.preenchimento}' não é um de {PREENCHIMENTOS}")
        if e.sugestao is not None:
            if not isinstance(e.sugestao, dict) or len(e.sugestao) != 1:
                problemas.append(f"{onde}.sugestao: uma regra só, como {{presentes: [...]}}")
            else:
                ((tipo, valor),) = e.sugestao.items()
                if tipo not in TIPOS_DE_SUGESTAO:
                    problemas.append(f"{onde}.sugestao: '{tipo}' não é um de {TIPOS_DE_SUGESTAO}")
                if tipo == "presentes":
                    for campo in set(valor or []) - campos:
                        problemas.append(f"{onde}.sugestao: campo '{campo}' fora de campos_do_caso")
            if e.preenchimento in ("analista", "falta_consulta"):
                problemas.append(f"{onde}.sugestao: item '{e.preenchimento}' não recebe sugestão")
    else:
        if e.quem not in QUEM:
            problemas.append(f"{onde}.quem: '{e.quem}' não é um de {QUEM}")
        if e.partida != PARTIDA_DO_ENTENDIMENTO:
            for campo in set(MARCADOR.findall(e.partida or "")) - campos:
                problemas.append(f"{onde}.partida: marcador '{{{{{campo}}}}}' fora de campos_do_caso")
        if e.quem == "fixo" and not (e.partida or "").strip():
            problemas.append(f"{onde}: texto fixo sem texto")


def ler(arquivo: Path) -> ModeloAnalise:
    try:
        dados = yaml.safe_load(Path(arquivo).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as erro:
        raise ModeloInvalido([f"{arquivo}: {erro}"]) from erro
    if not isinstance(dados, dict):
        raise ModeloInvalido([f"{arquivo}: o arquivo não descreve um modelo"])

    problemas: list[str] = []
    for chave in ("id", "nome", "contrato", "captura", "secao_das_pendencias"):
        if not str(dados.get(chave) or "").strip():
            problemas.append(f"{chave}: obrigatório")

    def lista_de(classe, chave):
        brutos = _lista(dados, chave, problemas)
        feitos = [_construir(classe, b, f"{chave}[{i}]", problemas) for i, b in enumerate(brutos)]
        return [f for f in feitos if f is not None]

    modelo = ModeloAnalise(
        id=str(dados.get("id", "")),
        nome=str(dados.get("nome", "")),
        contrato=str(dados.get("contrato", "")),
        captura=str(dados.get("captura", "")),
        versoes=lista_de(Versao, "versoes"),
        secoes=lista_de(Secao, "secoes"),
        secao_das_pendencias=str(dados.get("secao_das_pendencias", "")),
        entendimentos=lista_de(Entendimento, "entendimentos"),
        campos_do_caso=lista_de(CampoDoCaso, "campos_do_caso"),
        itens=lista_de(Item, "itens"),
        textos=lista_de(Texto, "textos"),
    )

    # Chave desconhecida nao impede conferir o resto; peca que nao se
    # construiu, sim. Assim o modelo volta com todos os problemas de uma vez.
    estruturais = [p for p in problemas if "chave desconhecida" not in p]
    if not estruturais:
        _conferir(modelo, problemas)
    if problemas:
        raise ModeloInvalido(problemas)
    return modelo


def carregar(id_: str, pasta: Path = ANALISES) -> ModeloAnalise:
    return ler(pasta / id_ / "analise.yaml")


def listar(pasta: Path = ANALISES) -> list[ModeloAnalise]:
    return [ler(a) for a in sorted(pasta.glob("*/analise.yaml"))]


# ============================================================
# A ANÁLISE DE UM CASO
# ============================================================

@dataclass
class AvaliacaoItem:
    situacao: str = ""  # vazio: não avaliado
    explicacao: str = ""
    levar_ao_parecer: bool = True


@dataclass
class EstadoTexto:
    valor: Optional[str] = None  # None: ainda o texto de partida
    revisado: bool = False  # editado e marcado como pronto, ou "está correto"


@dataclass
class Figura:
    arquivo: str
    legenda: str = ""


@dataclass
class Analise:
    modelo_versao: str  # parecer iniciado na 1.0 termina na 1.0
    caso: ct.Caso
    entendimento: str = ""
    itens: dict[str, AvaliacaoItem] = field(default_factory=dict)
    textos: dict[str, EstadoTexto] = field(default_factory=dict)
    figuras: list[Figura] = field(default_factory=list)
    # Prancha de cada figura do mapa (bloco 1.4): titulo, texto, marcacoes
    # do analista e camadas ocultas. Conferida em servico.gravar_prancha.
    pranchas: dict[str, dict] = field(default_factory=dict)

    def avaliacao(self, item_id: str) -> AvaliacaoItem:
        return self.itens.setdefault(item_id, AvaliacaoItem())

    def estado(self, texto_id: str) -> EstadoTexto:
        return self.textos.setdefault(texto_id, EstadoTexto())


def iniciar(modelo: ModeloAnalise, caso: ct.Caso) -> Analise:
    """Abre a análise na versão publicada mais recente do modelo."""
    if caso.modelo_analise != modelo.id:
        raise AnaliseInvalida(f"o caso é do modelo '{caso.modelo_analise}', não de '{modelo.id}'")
    if caso.versao_contrato.split(".")[0] != modelo.contrato.split(".")[0]:
        raise AnaliseInvalida(
            f"o caso segue o contrato {caso.versao_contrato}, e o modelo pede o {modelo.contrato}"
        )
    return Analise(modelo_versao=modelo.versao_atual, caso=caso)


# ---- sugestões ----

@dataclass
class Sugestao:
    situacao: str
    motivo: str


def _veio(caso: ct.Caso, campo: str) -> bool:
    valor = caso.campos.get(campo)
    return valor is not None and valor.situacao != "nao_veio" and valor.valor not in (None, "")


def sugestoes(vista: Vista, caso: ct.Caso) -> dict[str, Sugestao]:
    """A situação que o sistema propõe. Uma pessoa confirma ou muda."""
    resultado = {}
    for item in vista.itens:
        if not item.sugestao or item.preenchimento in ("analista", "falta_consulta"):
            continue
        ((tipo, valor),) = item.sugestao.items()

        if tipo == "presentes":
            faltam = [vista.modelo.rotulo(c) for c in valor if not _veio(caso, c)]
            resultado[item.id] = (
                Sugestao("Pendente", "Falta: " + "; ".join(faltam)) if faltam
                else Sugestao("Conforme", "Os dados vieram da captura.")
            )
        elif tipo == "medidas_das_glebas":
            sem = [
                g.utilizacao for g in caso.glebas
                if g.dentro_car_contratacao is None or g.dentro_car_hoje is None
            ]
            if not caso.glebas:
                resultado[item.id] = Sugestao("Pendente", "Nenhuma gleba no caso.")
            elif sem:
                resultado[item.id] = Sugestao(
                    "Pendente", "Sem área dentro do CAR nas duas datas: utilização " + ", ".join(sem)
                )
            else:
                resultado[item.id] = Sugestao("Conforme", "Área dentro do CAR nas duas datas, com a área da gleba.")
        elif tipo == "garantido_pelo_modelo":
            resultado[item.id] = Sugestao("Conforme", str(valor))
    return resultado


# ---- textos ----

def _formatar(valor) -> str:
    texto = str(valor)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
        return date.fromisoformat(texto).strftime("%d/%m/%Y")
    return texto


def texto_de_partida(vista: Vista, texto: Texto, caso: ct.Caso, entendimento: str = "") -> str:
    if texto.partida == PARTIDA_DO_ENTENDIMENTO:
        escolhido = vista.entendimento(entendimento)
        return escolhido.conclusao if escolhido else ""

    def troca(achado):
        campo = achado.group(1)
        if _veio(caso, campo):
            return _formatar(caso.campos[campo].valor)
        return f"[falta: {vista.modelo.rotulo(campo)}]"

    return MARCADOR.sub(troca, texto.partida or "")


def texto_atual(vista: Vista, analise: Analise, texto_id: str) -> str:
    texto = vista.texto(texto_id)
    estado = analise.textos.get(texto_id)
    if texto.quem == "fixo" or estado is None or estado.valor is None:
        return texto_de_partida(vista, texto, analise.caso, analise.entendimento)
    return estado.valor


def falta_no_texto(vista: Vista, analise: Analise, texto: Texto) -> str:
    """Vazio se o texto está pronto para o envio; senão, o que falta."""
    if texto.quem in ("fixo", "diretoria"):
        return ""
    conteudo = texto_atual(vista, analise, texto.id).strip()
    if texto.obrigatorio and not conteudo:
        return "escrever"
    if "[falta:" in conteudo:
        return "completar o dado que faltou"
    estado = analise.textos.get(texto.id)
    if texto.quem == "analista" and conteudo and not (estado and estado.revisado):
        return "revisar"
    return ""


# ---- travas ----

@dataclass
class Trava:
    ok: bool
    texto: str


def _pede_explicacao(avaliacao: AvaliacaoItem) -> bool:
    return avaliacao.situacao in PEDEM_EXPLICACAO and not avaliacao.explicacao.strip()


def travas(vista: Vista, analise: Analise) -> list[Trava]:
    """O que impede o envio. Valem também para quem valida e reedita."""
    if analise.modelo_versao != vista.versao:
        return [Trava(False, f"A análise é da versão {analise.modelo_versao} do modelo, não da {vista.versao}")]

    avaliacoes = {i.id: analise.itens.get(i.id, AvaliacaoItem()) for i in vista.itens}
    sem_situacao = [i.nome for i in vista.itens if not avaliacoes[i.id].situacao]
    sem_explicacao = [i.nome for i in vista.itens if _pede_explicacao(avaliacoes[i.id])]
    pendentes = [i.nome for i in vista.itens if avaliacoes[i.id].situacao == "Pendente"]
    textos = [
        f"{t.titulo} ({falta})" for t in vista.textos
        if (falta := falta_no_texto(vista, analise, t))
    ]
    obrigatorios = {c.id: c.rotulo for c in vista.modelo.campos_do_caso if c.obrigatorio}
    dados = [rotulo for campo, rotulo in obrigatorios.items() if not _veio(analise.caso, campo)]
    sem_legenda = [f.arquivo for f in analise.figuras if not f.legenda.strip()]
    escolhido = vista.entendimento(analise.entendimento)
    incoerente = bool(escolhido and not escolhido.aceita_pendencia and pendentes)

    def plural(n, um, varios):
        return um if n == 1 else varios

    return [
        Trava(not dados, "Dados obrigatórios do caso: " + "; ".join(dados) if dados
              else "Dados obrigatórios do caso presentes"),
        Trava(not sem_situacao, f"{len(sem_situacao)} {plural(len(sem_situacao), 'item', 'itens')} "
              "do checklist sem avaliação" if sem_situacao else "Checklist completo"),
        Trava(not sem_explicacao, f"{len(sem_explicacao)} "
              f"{plural(len(sem_explicacao), 'item pendente ou não conforme', 'itens pendentes ou não conformes')}"
              " sem explicação" if sem_explicacao else "Itens pendentes explicados"),
        Trava(not textos, "Escrever ou revisar: " + "; ".join(textos) if textos
              else "Textos escritos e revisados"),
        Trava(escolhido is not None, "Entendimento escolhido" if escolhido else "Escolher o entendimento"),
        Trava(not incoerente, f"Há pendência aberta e o entendimento é “{escolhido.titulo}”" if incoerente
              else "Entendimento coerente com as pendências"),
        Trava(not sem_legenda, f"Imagens sem legenda: {len(sem_legenda)}" if sem_legenda
              else "Figuras com legenda"),
    ]


def pode_enviar(vista: Vista, analise: Analise) -> bool:
    return all(t.ok for t in travas(vista, analise))


# ---- o parecer em seções ----

@dataclass
class Trecho:
    tipo: str  # texto | item
    id: str
    titulo: str
    conteudo: str
    quem: str  # analista, adaptavel, fixo, diretoria, checklist
    situacao: str = ""


def titulo(vista: Vista, analise: Analise) -> str:
    """Do entendimento, nunca digitado: um desfavorável não sai como favorável."""
    escolhido = vista.entendimento(analise.entendimento)
    return f"Parecer técnico: {escolhido.titulo.lower()}" if escolhido else "Parecer técnico"


def montar(vista: Vista, analise: Analise) -> list[tuple[Secao, list[Trecho]]]:
    """
    As seções do parecer, na ordem do modelo. Cada seção traz os seus
    textos e as explicações do checklist levadas a ela. Item pendente vai
    para a seção das pendências, qualquer que seja a dele.
    """
    por_secao: dict[str, list[Trecho]] = {s.id: [] for s in vista.secoes}

    for texto in vista.textos:
        por_secao[texto.secao].append(Trecho(
            "texto", texto.id, texto.titulo, texto_atual(vista, analise, texto.id), texto.quem,
        ))

    for item in vista.itens:
        avaliacao = analise.itens.get(item.id)
        if avaliacao is None or not avaliacao.explicacao.strip():
            continue
        if avaliacao.situacao == "Pendente":
            destino = vista.modelo.secao_das_pendencias
        elif avaliacao.levar_ao_parecer:
            destino = item.secao
        else:
            continue
        por_secao[destino].append(Trecho(
            "item", item.id, item.nome, avaliacao.explicacao.strip(), "checklist", avaliacao.situacao,
        ))

    return [(s, por_secao[s.id]) for s in vista.secoes]
