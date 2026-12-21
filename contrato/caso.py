"""
O caso: o que o ANALISA captura e o portal recebe.

Um arquivo JSON por operacao, com versao. Serve para enviar pela rede ou a
mao, e e o mesmo dos dois lados: o ANALISA monta (nucleo/envio.py) e o
portal le e confere.

So biblioteca padrao. A maquina do banco nao tem Pydantic, e o portal, que
tera (o FastAPI depende dele), usa estas mesmas classes. A conferencia e o
esquema JSON saem das anotacoes de tipo das dataclasses: uma fonte so.

Regras da PROPOSTA.md que moram aqui:
- todo campo guarda valor, fonte, situacao e data da captura;
- corrigir exige motivo e preserva o original;
- dado que nao veio e pendencia visivel, nunca campo em branco calado;
- todo percentual leva o denominador (Medida).
"""

from __future__ import annotations

import dataclasses
import json
import types
import typing
from dataclasses import dataclass, field
from typing import Any, Optional, Union

VERSAO = "1.1"

# 1.1 (21/12/2026): VersaoCar ganha id e geometria_wkt, para os mapas. Quem
# le a 1.0 continua lendo: os campos novos sao opcionais e vem no fim.

# capturado  veio da base, sem conta
# calculado  saiu de uma conta sobre dados capturados (area, percentual)
# manual     o analista informou (CAR novo da defesa, matricula)
# nao_veio   a captura procurou e nao achou: vira pendencia
# corrigido  o analista trocou o valor capturado, com motivo
SITUACOES = ("capturado", "calculado", "manual", "nao_veio", "corrigido")


class ContratoInvalido(ValueError):
    """O arquivo nao segue o contrato. A mensagem lista cada problema."""

    def __init__(self, problemas: list[str]):
        self.problemas = problemas
        super().__init__("; ".join(problemas))


# ============================================================
# AS PECAS
# ============================================================

@dataclass
class Fonte:
    """De onde veio o valor. Aparece ao lado do campo, em todas as telas."""

    sistema: str  # DB2RCO, ORASIG, SICAR, analista
    tabela: str = ""
    coluna: str = ""
    observacao: str = ""


@dataclass
class Medida:
    """Um percentual com o denominador: nenhum percentual anda sozinho."""

    dentro_ha: float
    total_ha: float

    @property
    def percentual(self) -> Optional[float]:
        return None if self.total_ha <= 0 else 100 * self.dentro_ha / self.total_ha


@dataclass
class Campo:
    valor: Union[str, float, bool, None]
    fonte: Fonte
    situacao: str = "capturado"
    capturado_em: str = ""  # ISO 8601
    original: Union[str, float, bool, None] = None
    motivo: str = ""


@dataclass
class Mensagem:
    """Uma mensagem do RCO: a inclusao ou uma alteracao (COR0005 e outras)."""

    codigo: str
    data_hora: str = ""  # do proprio codigo, AAAAMMDDHHMM
    tipo: str = ""
    estado: Optional[int] = None
    inclusao: bool = False
    cars: list[str] = field(default_factory=list)
    glebas_utilizadas: list[str] = field(default_factory=list)
    estado_texto: str = ""  # do dominio DB2RCO.TIP_EST_MSG


@dataclass
class VersaoCar:
    inicio: str = ""  # ISO 8601
    fim: str = ""  # vazio: ainda vale
    situacao: str = ""
    area_ha: Optional[float] = None
    id: str = ""  # CD_IDFR_CAR
    geometria_wkt: str = ""  # so as versoes que o parecer desenha


@dataclass
class Car:
    """Um CAR do caso e suas versoes no Oracle."""

    codigo: str
    papel: str  # contratacao, atual, novo
    versoes: list[VersaoCar] = field(default_factory=list)
    fonte: Fonte = field(default_factory=lambda: Fonte("ORASIG", "CAR_ORG_EXNO"))


@dataclass
class Gleba:
    """A gleba utilizada da operacao e quanto dela cai dentro de cada CAR."""

    utilizacao: str
    gleba: str = ""
    area_ha: Optional[float] = None
    vigente: bool = True  # False: so no historico, deixou de valer
    geometria_wkt: str = ""
    dentro_car_contratacao: Optional[Medida] = None
    dentro_car_hoje: Optional[Medida] = None
    dentro_car_novo: Optional[Medida] = None


@dataclass
class Captura:
    """Qual captura do ANALISA gerou o caso."""

    modelo: str
    versao: str
    executada_em: str  # ISO 8601
    servidor: str = ""


@dataclass
class Caso:
    versao_contrato: str
    modelo_analise: str
    captura: Captura
    campos: dict[str, Campo] = field(default_factory=dict)
    mensagens: list[Mensagem] = field(default_factory=list)
    glebas: list[Gleba] = field(default_factory=list)
    cars: list[Car] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    def pendencias(self) -> list[str]:
        """
        Os campos que nao vieram e os manuais ainda vazios. A tela e o
        parecer mostram cada um.
        """
        return [
            nome for nome, campo in self.campos.items()
            if campo.situacao == "nao_veio"
            or (campo.situacao == "manual" and campo.valor in (None, ""))
        ]


# ============================================================
# REGRAS ALEM DO TIPO
# ============================================================

def _regras(caso: Caso) -> list[str]:
    problemas = []

    if caso.versao_contrato.split(".")[0] != VERSAO.split(".")[0]:
        problemas.append(
            f"versao_contrato {caso.versao_contrato}: este programa le a {VERSAO}"
        )

    for nome, campo in caso.campos.items():
        onde = f"campos.{nome}"
        if campo.situacao not in SITUACOES:
            problemas.append(f"{onde}.situacao: '{campo.situacao}' não é uma de {SITUACOES}")
        if campo.situacao == "nao_veio" and campo.valor not in (None, ""):
            problemas.append(f"{onde}: não veio, mas tem valor")
        if campo.situacao == "corrigido":
            if not campo.motivo.strip():
                problemas.append(f"{onde}: corrigido sem motivo")
            if campo.original is None:
                problemas.append(f"{onde}: corrigido sem o valor original")
        if not campo.fonte.sistema.strip():
            problemas.append(f"{onde}.fonte.sistema: vazio")

    for i, car in enumerate(caso.cars):
        if car.papel not in ("contratacao", "atual", "novo"):
            problemas.append(f"cars[{i}].papel: '{car.papel}'")

    for i, gleba in enumerate(caso.glebas):
        for nome in ("dentro_car_contratacao", "dentro_car_hoje", "dentro_car_novo"):
            medida = getattr(gleba, nome)
            if medida is not None and not 0 <= medida.dentro_ha <= medida.total_ha + 0.005:
                problemas.append(f"glebas[{i}].{nome}: dentro maior que o total")

    return problemas


# ============================================================
# CONFERENCIA E LEITURA, PELAS ANOTACOES DE TIPO
# ============================================================

_TIPOS = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
    type(None): "null",
}


def _dicas(classe) -> dict[str, Any]:
    return typing.get_type_hints(classe)


def _e_uniao(tipo) -> bool:
    return typing.get_origin(tipo) in (Union, types.UnionType)


def _ler(tipo, valor, onde: str, problemas: list[str]):
    """Converte o valor do JSON para o tipo; anota problema e devolve None."""
    if _e_uniao(tipo):
        opcoes = typing.get_args(tipo)
        if valor is None and type(None) in opcoes:
            return None
        for opcao in opcoes:
            if opcao is type(None):
                continue
            tentativa: list[str] = []
            lido = _ler(opcao, valor, onde, tentativa)
            if not tentativa:
                return lido
        nomes = " ou ".join(_TIPOS.get(o, getattr(o, "__name__", str(o))) for o in opcoes)
        problemas.append(f"{onde}: esperava {nomes}")
        return None

    origem = typing.get_origin(tipo)

    if origem is list:
        if not isinstance(valor, list):
            problemas.append(f"{onde}: esperava lista")
            return []
        (item,) = typing.get_args(tipo)
        return [_ler(item, v, f"{onde}[{i}]", problemas) for i, v in enumerate(valor)]

    if origem is dict:
        if not isinstance(valor, dict):
            problemas.append(f"{onde}: esperava objeto")
            return {}
        _, item = typing.get_args(tipo)
        return {str(k): _ler(item, v, f"{onde}.{k}", problemas) for k, v in valor.items()}

    if dataclasses.is_dataclass(tipo):
        if not isinstance(valor, dict):
            problemas.append(f"{onde}: esperava objeto")
            return None
        dicas = _dicas(tipo)
        conhecidos = {f.name for f in dataclasses.fields(tipo)}
        for sobra in sorted(set(valor) - conhecidos):
            problemas.append(f"{onde}.{sobra}: campo desconhecido")
        argumentos = {}
        for f in dataclasses.fields(tipo):
            obrigatorio = (
                f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
            )
            if f.name not in valor:
                if obrigatorio:
                    problemas.append(f"{onde}.{f.name}: obrigatório")
                continue
            argumentos[f.name] = _ler(dicas[f.name], valor[f.name], f"{onde}.{f.name}", problemas)
        if any(p.startswith(f"{onde}.") and "obrigatório" in p for p in problemas):
            return None
        return tipo(**argumentos)

    if tipo is float:
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            problemas.append(f"{onde}: esperava número")
            return None
        return float(valor)

    if tipo is int:
        if isinstance(valor, bool) or not isinstance(valor, int):
            problemas.append(f"{onde}: esperava inteiro")
            return None
        return valor

    if tipo in (str, bool):
        if not isinstance(valor, tipo):
            problemas.append(f"{onde}: esperava {_TIPOS[tipo]}")
            return None
        return valor

    if tipo is Any:
        return valor

    raise TypeError(f"tipo sem leitura: {tipo!r}")


def de_dict(dados: dict) -> Caso:
    """Le e confere. Levanta ContratoInvalido com todos os problemas."""
    problemas: list[str] = []
    caso = _ler(Caso, dados, "caso", problemas)

    if caso is not None and not problemas:
        problemas += _regras(caso)

    if problemas:
        raise ContratoInvalido(problemas)

    return caso


def de_json(texto: str) -> Caso:
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as erro:
        raise ContratoInvalido([f"JSON inválido: {erro}"]) from erro
    return de_dict(dados)


def para_dict(caso: Caso) -> dict:
    problemas = _regras(caso)
    if problemas:
        raise ContratoInvalido(problemas)
    return dataclasses.asdict(caso)


def para_json(caso: Caso) -> str:
    return json.dumps(para_dict(caso), ensure_ascii=False, indent=2)


# ============================================================
# ESQUEMA JSON (para o portal e para quem quiser conferir fora do Python)
# ============================================================

def _esquema_do_tipo(tipo, definicoes: dict) -> dict:
    if _e_uniao(tipo):
        return {"anyOf": [_esquema_do_tipo(o, definicoes) for o in typing.get_args(tipo)]}

    origem = typing.get_origin(tipo)
    if origem is list:
        (item,) = typing.get_args(tipo)
        return {"type": "array", "items": _esquema_do_tipo(item, definicoes)}
    if origem is dict:
        _, item = typing.get_args(tipo)
        return {"type": "object", "additionalProperties": _esquema_do_tipo(item, definicoes)}

    if dataclasses.is_dataclass(tipo):
        nome = tipo.__name__
        if nome not in definicoes:
            definicoes[nome] = {}  # reserva, contra recursao
            dicas = _dicas(tipo)
            propriedades, obrigatorios = {}, []
            for f in dataclasses.fields(tipo):
                propriedades[f.name] = _esquema_do_tipo(dicas[f.name], definicoes)
                if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING:
                    obrigatorios.append(f.name)
            definicoes[nome] = {
                "type": "object",
                "properties": propriedades,
                "required": obrigatorios,
                "additionalProperties": False,
            }
        return {"$ref": f"#/$defs/{nome}"}

    if tipo in _TIPOS:
        return {"type": _TIPOS[tipo]}

    raise TypeError(f"tipo sem esquema: {tipo!r}")


def esquema() -> dict:
    definicoes: dict = {}
    raiz = _esquema_do_tipo(Caso, definicoes)
    definicoes["Campo"]["properties"]["situacao"]["enum"] = list(SITUACOES)
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": f"Caso do ANALISA Pareceres, contrato {VERSAO}",
        **raiz,
        "$defs": definicoes,
    }
