"""
O relatorio de uma execucao de modelo, para sair da maquina do banco por QR.

Leva so o que diz se a execucao foi bem: modelo, versao, tempo, cada etapa
com situacao, segundos e linhas, a contagem de cada saida ao lado da
referencia do modelo e, nas colunas de situacao (SITUACAO, STATUS...),
quantas linhas tem cada codigo. Nenhum valor de linha de dado vai junto:
nem numero de operacao, nem CAR, nem nome. O gerador do QR ainda mascara
numero longo e CAR, por garantia.
"""

from __future__ import annotations

import re

import pandas as pd

# Colunas cujo valor e um codigo de situacao, nao dado de cliente.
COLUNA_DE_SITUACAO = re.compile(r"^(SITUACAO|STATUS|CONTROLE)(_\w+)?$", re.I)
CODIGO = re.compile(r"^[A-Z][A-Z0-9_]{2,39}$")
MAX_CODIGOS = 10
MAX_DETALHE = 160


def _situacoes(dados: pd.DataFrame) -> list[str]:
    linhas = []
    for coluna in dados.columns:
        if not COLUNA_DE_SITUACAO.match(str(coluna)):
            continue
        valores = dados[coluna].dropna().astype(str).str.strip()
        valores = valores[valores != ""]
        contagem = valores.value_counts()
        if contagem.empty or len(contagem) > MAX_CODIGOS:
            continue
        if not all(CODIGO.match(v) for v in contagem.index):
            continue
        partes = ", ".join(f"{v} {n}" for v, n in sorted(contagem.items()))
        linhas.append(f"    {coluna}: {partes}")
    return linhas


def _curto(texto: str) -> str:
    texto = " ".join(str(texto or "").split())
    return texto if len(texto) <= MAX_DETALHE else texto[: MAX_DETALHE - 1] + "…"


def texto(execucao, modelo, versao_app: str = "") -> str:
    """O texto do QR. `modelo` da os rotulos, datasets e a referencia."""
    titulo = getattr(modelo, "nome", "") or execucao.modelo_id
    linhas = [
        f"EXECUÇÃO DO MODELO {execucao.modelo_id} {execucao.modelo_versao}".strip(),
        f"  {titulo}",
    ]
    if versao_app:
        linhas.append(f"  ANALISA {versao_app}")
    linhas += [
        f"  em {execucao.inicio:%d/%m/%Y %H:%M}",
        f"  situação {execucao.situacao}, {len(execucao.etapas)} etapas, {execucao.segundos:.1f} s",
    ]
    if execucao.detalhe:
        linhas.append(f"  detalhe: {_curto(execucao.detalhe)}")

    linhas += ["", "ETAPAS"]
    for e in execucao.etapas:
        partes = [f"  {e.etapa}", e.situacao, f"{e.segundos:.1f} s"]
        if e.linhas is not None:
            partes.append(f"{e.linhas} linhas")
        linha = " · ".join(partes)
        if e.detalhe:
            linha += f" · {_curto(e.detalhe)}"
        linhas.append(linha)

    if execucao.saidas:
        referencia = getattr(modelo, "referencia", {}) or {}
        por_rotulo = {s.rotulo: s.dataset for s in getattr(modelo, "saidas", [])}
        linhas += ["", "SAÍDAS"]
        for rotulo, dados in execucao.saidas.items():
            dataset = por_rotulo.get(rotulo, rotulo)
            esperado = referencia.get(dataset)
            linha = f"  {rotulo}: {len(dados)} linhas"
            if esperado is not None:
                igual = "confere" if len(dados) == esperado else "difere"
                linha += f" (referência {esperado}, {igual})"
            linhas.append(linha)
            linhas += _situacoes(dados)

    return "\n".join(linhas) + "\n"
