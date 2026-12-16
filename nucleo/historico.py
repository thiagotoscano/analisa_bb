"""
Historico das consultas feitas na plataforma.

Uma linha JSON por consulta, em historico.jsonl, na mesma pasta local das
configuracoes (%LOCALAPPDATA%/ANALISA). Acrescentar uma linha nao reescreve
as outras, e uma linha estragada nao leva as demais.

GUARDA A CONSULTA, NUNCA O RESULTADO
O resultado pode ter dado de cliente e milhoes de linhas, e uma copia em
disco envelhece sem avisar. Rodar de novo traz o dado atual.

O filtro, porem, faz parte da consulta - e pode conter CPF ou numero de
operacao. O arquivo e texto puro: por isso fica no perfil do usuario, fora
do repositorio, e por isso a tela deixa apagar.

O codigo livre da aba Executar SAS nao entra: ali pode haver senha.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from nucleo import catalogo, configuracoes, hive, oracle, parametros, rascunho
from nucleo.modelo import Modelo


MAXIMO = 1000
"""Quantas consultas ficam guardadas; as mais antigas saem primeiro."""

ORIGENS = ("SAS", "Oracle", "Hive", "Modelo", "Amostra")


@dataclass
class Consulta:
    origem: str
    alvo: str
    usuario: str = ""
    servidor: str = ""
    colunas: list[str] = field(default_factory=list)
    filtros: str = ""
    limite: int | None = None
    sql: str = ""
    repetir: dict[str, Any] = field(default_factory=dict)
    """O que e preciso para rodar de novo; cada origem tem o seu."""

    linhas: int | None = None
    segundos: float = 0.0
    situacao: str = "interrompida"
    detalhe: str = ""
    quando: str = field(
        default_factory=lambda: datetime.now().isoformat(timespec="seconds")
    )
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    @property
    def data_hora(self) -> str:
        return datetime.fromisoformat(self.quando).strftime("%d/%m/%Y %H:%M")


# ============================================================
# DISCO
# ============================================================

def arquivo() -> Path:
    return configuracoes.pasta() / "historico.jsonl"


def _linha(consulta: Consulta) -> str:
    return json.dumps(asdict(consulta), ensure_ascii=False, default=str) + "\n"


def listar() -> list[Consulta]:
    """Da mais recente para a mais antiga. Linha ilegivel e pulada."""
    if not arquivo().exists():
        return []

    conhecidos = {f.name for f in fields(Consulta)}
    achadas: list[Consulta] = []

    with arquivo().open(encoding="utf-8", errors="replace") as fonte:
        for linha in fonte:
            try:
                dados = json.loads(linha)
                consulta = Consulta(
                    **{k: v for k, v in dados.items() if k in conhecidos}
                )
                datetime.fromisoformat(consulta.quando)
            except (ValueError, TypeError, AttributeError):
                continue

            achadas.append(consulta)

    return achadas[::-1]


def _regravar(recentes_primeiro: list[Consulta]) -> None:
    provisorio = arquivo().with_suffix(".tmp")
    provisorio.write_text(
        "".join(_linha(c) for c in reversed(recentes_primeiro)), encoding="utf-8"
    )
    provisorio.replace(arquivo())


def registrar(consulta: Consulta) -> None:
    arquivo().parent.mkdir(parents=True, exist_ok=True)

    with arquivo().open("a", encoding="utf-8") as destino:
        destino.write(_linha(consulta))

    todas = listar()

    if len(todas) > MAXIMO:
        _regravar(todas[:MAXIMO])


def apagar(id_: str) -> None:
    _regravar([c for c in listar() if c.id != id_])


def apagar_tudo() -> None:
    arquivo().unlink(missing_ok=True)


# ============================================================
# RODAR DE NOVO
# ============================================================

def valores_para_registro(modelo: Modelo, valores: dict[str, Any]) -> dict[str, Any]:
    """Os valores do formulario em forma que cabe em JSON."""
    guardados: dict[str, Any] = {}

    for parametro in modelo.parametros:
        valor = valores.get(parametro.id)

        if parametro.e_lista:
            guardados[parametro.id] = parametros._itens(valor)
        elif isinstance(valor, date):
            guardados[parametro.id] = valor.isoformat()[:10]
        else:
            guardados[parametro.id] = valor

    return guardados


def valores_do_registro(modelo: Modelo, guardados: dict[str, Any]) -> dict[str, Any]:
    """O caminho de volta: data volta a ser data, que e o que validar() exige."""
    valores = dict(guardados)

    for parametro in modelo.parametros:
        if parametro.tipo == "data" and valores.get(parametro.id):
            valores[parametro.id] = date.fromisoformat(valores[parametro.id])

    return valores


def repetir(sas, consulta: Consulta) -> pd.DataFrame:
    """
    Roda de novo uma consulta guardada. Modelo fica de fora: ele tem
    etapas e varias saidas, e passa pelo executor.
    """
    if consulta.origem == "SAS":
        return catalogo.extrair(sas, **consulta.repetir)

    if consulta.origem == "Oracle":
        return oracle.executar_sql(sas, consulta.sql)

    if consulta.origem == "Hive":
        return hive.executar_sql(sas, consulta.sql)

    if consulta.origem == "Amostra":
        montagem = rascunho.de_dicionario(consulta.repetir["consulta"])
        return rascunho.amostrar(sas, montagem, consulta.limite)[0]

    raise ValueError(f"nao sei repetir consulta de origem {consulta.origem!r}")
