"""
Execucao de um modelo, etapa a etapa.

E o unico modulo que submete o SAS de um modelo. A interface nao monta
codigo e nao decide ordem; ela coleta parametros, chama executar() e
mostra o que voltou.

Tres garantias que o Enterprise Guide nao dava:

1. Ordem explicita. As etapas rodam na ordem topologica declarada no
   contrato, nao na ordem em que alguem clicou.
2. Parada no primeiro erro. Uma etapa cujo log tenha ERROR interrompe a
   execucao. Continuar produziria saida silenciosamente incompleta, que e
   pior do que nao produzir nada.
3. Registro. Cada etapa devolve duracao, linhas produzidas e log, o que
   torna a execucao auditavel e comparavel entre rodadas.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

import pandas as pd

from nucleo import modelo as mod
from nucleo.catalogo import validar_nome
from nucleo.modelo import Etapa, Modelo
from nucleo.parametros import Materializacao, materializar

MARCA_LINHAS = "ANALISA_LINHAS"

# Comandos que nao tem lugar em um modelo publicado. A saida de um modelo
# vai para WORK e de la para arquivo; escrever em library corporativa e
# apagar dados nao fazem parte do contrato de uma consulta.
#
# O QUE A REGRA MIRA E O ESCOPO, NAO O COMANDO
#
# Apagar tabela temporaria em WORK e trabalho normal de um programa que
# processa em lotes - o Baixar Glebas faz isso seis vezes, entre um lote
# e o seguinte, e estava sendo recusado por causa disso. WORK morre com a
# sessao e pertence a quem executa; nao ha o que proteger la.
#
# Entao o padrao exige que a library esteja NOMEADA e seja diferente das
# de trabalho. PROC DATASETS sem library= tambem passa: sem ela o default
# e WORK. Quem quiser mexer em library corporativa continua barrado, e
# quem esquecer de dizer a library nao cria um buraco por descuido.
#
# ANLTRAB entra na lista porque e a area persistente da plataforma - o
# lugar certo para checkpoint de retomada e para arquivo de exportacao.
# Sem um lugar certo, cada programa escolheria uma pasta, e a regra
# viraria obstaculo a ser contornado em vez de limite a ser respeitado.
# Ver nucleo/area.py.
LIBREFS_DE_TRABALHO = r"work|anltrab"

PROIBIDOS = [
    (rf"(?i)\bproc\s+datasets\b[^;]*\blib(?:rary)?\s*=\s*(?!(?:{LIBREFS_DE_TRABALHO})\b)\w+",
     "PROC DATASETS fora da area de trabalho"),
    (rf"(?i)\bdrop\s+table\s+(?!(?:{LIBREFS_DE_TRABALHO})\.)(\w+)\.",
     "DROP TABLE fora da area de trabalho"),
    (rf"(?i)\bdelete\s+from\s+(?!(?:{LIBREFS_DE_TRABALHO})\.)(\w+)\.",
     "DELETE FROM fora da area de trabalho"),
    (r"(?i)\btruncate\b", "TRUNCATE"),
    (r"(?i)\bproc\s+sql\b.*\balter\s+table\b", "ALTER TABLE"),
    (r"(?i)^\s*x\s+[\"']", "comando de sistema operacional (X)"),
    (r"(?i)\bsystask\b", "SYSTASK"),
    (r"(?i)\bfilename\s+\w+\s+pipe\b", "FILENAME PIPE"),
]


class ExecucaoInterrompida(RuntimeError):
    """Uma etapa falhou; a execucao parou."""


@dataclass
class ResultadoEtapa:
    etapa: str
    situacao: str          # "ok" | "erro"
    segundos: float
    linhas: int | None
    detalhe: str = ""
    log: str = ""


@dataclass
class Execucao:
    modelo_id: str
    modelo_versao: str
    usuario: str
    inicio: datetime
    parametros: str
    etapas: list[ResultadoEtapa] = field(default_factory=list)
    saidas: dict[str, pd.DataFrame] = field(default_factory=dict)
    situacao: str = "em andamento"
    detalhe: str = ""

    @property
    def segundos(self) -> float:
        return sum(e.segundos for e in self.etapas)

    def para_registro(self) -> dict[str, Any]:
        """
        Linha do historico de execucoes.

        Guarda o resumo dos parametros, nunca senha - o resumo vem de
        Materializacao.resumo(), que so conhece nomes e contagens.
        """
        return {
            "modelo": self.modelo_id,
            "versao": self.modelo_versao,
            "usuario": self.usuario,
            "inicio": self.inicio.isoformat(timespec="seconds"),
            "parametros": self.parametros,
            "etapas": len(self.etapas),
            "segundos": round(self.segundos, 1),
            "situacao": self.situacao,
            "detalhe": self.detalhe[:300],
        }


# ============================================================
# VERIFICACAO DO SAS DO MODELO
# ============================================================

def verificar_programa(codigo: str, etapa: str) -> None:
    """
    Recusa comandos destrutivos antes de submeter.

    Nao e uma sandbox - quem publica um modelo poderia contornar isso. E
    uma rede de seguranca contra o erro honesto: um PROC DATASETS deixado
    num programa colado do Enterprise Guide, onde ele era inofensivo
    porque rodava sobre WORK de uma sessao pessoal.
    """
    for padrao, nome in PROIBIDOS:
        if re.search(padrao, codigo, flags=re.MULTILINE):
            raise ExecucaoInterrompida(
                f"Etapa {etapa}: o programa contem {nome}, que nao e "
                f"permitido em modelo publicado."
            )


def _erro_do_log(log: str) -> str:
    for linha in log.splitlines():
        despido = linha.strip()
        if despido.upper().startswith("ERROR"):
            return despido[:300]
    return "erro sem linha ERROR identificavel"


# ============================================================
# EXECUCAO
# ============================================================

def _contar(sas, dataset: str) -> int | None:
    """Linhas de um dataset em WORK, ou None se ele nao existe."""
    try:
        nome = validar_nome(dataset, "dataset")
    except ValueError:
        return None

    codigo = f"""
    %let analisa_n = .;
    %if %sysfunc(exist(WORK.{nome})) %then %do;
        proc sql noprint;
            select count(*) into :analisa_n trimmed from WORK.{nome};
        quit;
    %end;
    %put {MARCA_LINHAS}=&analisa_n;
    """

    log = sas.submit(codigo, results="TEXT").get("LOG", "")
    achado = re.search(rf"{MARCA_LINHAS}=(\d+)", log)

    return int(achado.group(1)) if achado else None


def _dataset_da_etapa(etapa: Etapa, codigo: str) -> str | None:
    """
    Descobre o dataset principal produzido pela etapa.

    Pega o ultimo CREATE TABLE do programa, que por convencao e o
    resultado da etapa. Serve so para contar linhas e mostrar progresso;
    se nao achar, a etapa roda igual.
    """
    achados = re.findall(r"(?i)create\s+table\s+(?:work\.)?(\w+)", codigo)
    return achados[-1] if achados else None


def executar(
    sas,
    modelo: Modelo,
    preparado: Materializacao,
    usuario: str = "",
    progresso: Callable[[int, int, str], None] | None = None,
) -> Execucao:
    """
    Roda o modelo inteiro e devolve o resultado.

    Para na primeira etapa com erro. As saidas ja produzidas ate ali sao
    devolvidas assim mesmo, porque ajudam a diagnosticar onde quebrou.
    """
    ordem = mod.ordenar(modelo.etapas)

    execucao = Execucao(
        modelo_id=modelo.id,
        modelo_versao=modelo.versao,
        usuario=usuario,
        inicio=datetime.now(),
        parametros=preparado.resumo(),
    )

    # parametros antes de tudo: uma etapa que referencia &p_x ou
    # WORK.p_operacoes precisa encontra-los ja no lugar
    materializar(sas, preparado)

    total = len(ordem)

    for indice, etapa in enumerate(ordem, start=1):
        if progresso is not None:
            progresso(indice, total, etapa.id)

        codigo = modelo.sas_da_etapa(etapa)

        try:
            verificar_programa(codigo, etapa.id)
        except ExecucaoInterrompida as erro:
            execucao.etapas.append(ResultadoEtapa(etapa.id, "erro", 0.0, None, str(erro)))
            execucao.situacao = "erro"
            execucao.detalhe = str(erro)
            return execucao

        comeco = time.monotonic()

        try:
            log = sas.submit(codigo, results="TEXT").get("LOG", "")
        except Exception as erro:
            decorrido = time.monotonic() - comeco
            detalhe = f"{type(erro).__name__}: {erro}"
            execucao.etapas.append(ResultadoEtapa(etapa.id, "erro", decorrido, None, detalhe))
            execucao.situacao = "erro"
            execucao.detalhe = detalhe
            return execucao

        decorrido = time.monotonic() - comeco

        if "ERROR:" in log.upper():
            detalhe = _erro_do_log(log)
            execucao.etapas.append(
                ResultadoEtapa(etapa.id, "erro", decorrido, None, detalhe, log)
            )
            execucao.situacao = "erro"
            execucao.detalhe = f"etapa {etapa.id}: {detalhe}"
            return execucao

        alvo = _dataset_da_etapa(etapa, codigo)
        linhas = _contar(sas, alvo) if alvo else None

        execucao.etapas.append(
            ResultadoEtapa(etapa.id, "ok", decorrido, linhas, "", log)
        )

    execucao.saidas = colher_saidas(sas, modelo, execucao)
    execucao.situacao = "ok"

    return execucao


def colher_saidas(sas, modelo: Modelo, execucao: Execucao) -> dict[str, pd.DataFrame]:
    """
    Traz os datasets de saida para o Python.

    Uma saida declarada que nao existe no fim da execucao nao derruba a
    rodada, mas fica anotada: e exatamente o sintoma de um join que nao
    casou, e o usuario precisa ver isso em vez de receber um arquivo
    vazio sem explicacao.
    """
    colhidas: dict[str, pd.DataFrame] = {}
    ausentes: list[str] = []

    for saida in modelo.saidas:
        linhas = _contar(sas, saida.dataset)

        if linhas is None:
            ausentes.append(saida.dataset)
            continue

        if linhas > modelo.max_registros:
            ausentes.append(
                f"{saida.dataset} ({linhas} linhas, acima do limite de "
                f"{modelo.max_registros})"
            )
            continue

        colhidas[saida.rotulo] = sas.sasdata2dataframe(
            table=validar_nome(saida.dataset, "dataset"),
            libref="WORK",
        )

    if ausentes:
        execucao.detalhe = "saidas nao produzidas: " + ", ".join(ausentes)

    return colhidas
