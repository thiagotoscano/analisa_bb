"""
Textos dos dominios que a base guarda so em codigo.

As tabelas de dominio destes codigos sao "Somente Logico" no dicionario do
COP (METADADOS, COP): existem no modelo, nao no banco. Por isso a lista
mora aqui, com a origem dita ao lado do valor.

Situacao da desclassificacao (DSCL_OPR.CD_EST_DSCL_OPR): o dicionario tem
dois dominios com o mesmo nome de coluna, EST_DSCL (1 a 9) e TIP_EST_DSCL
(01 a 05). Vale EST_DSCL: nas provas 0.5 e 0.6 todas as operacoes ainda a
reverter vieram com 4, "acatada"; em TIP_EST_DSCL o 4 seria "revertida
parcialmente (judicial)". TIP_EST_DSCL fica aqui para quando a prova
0.6.4 achar a coluna que o usa.
"""

from __future__ import annotations

import re

MOTIVO_DSCL = {
    "001": "Aplicação em finalidade diversa da prevista",
    "002": "Financiamento acima dos limites regulamentares",
    "003": "Financiamento em multiplicidade para o mesmo empreendimento",
    "004": "Orçamento incompatível com o custo do empreendimento",
    "005": "Financiamento por meio de interposta pessoa",
    "006": "Área imprópria ao empreendimento agropecuário",
    "007": "Pessoa não se enquadra como beneficiária do crédito rural",
    "008": "Acesso irregular à subvenção econômica ou Proagro indevido",
    "999": "Outros",
}

TIPO_DSCL = {
    "1": "Desclassificação total",
    "2": "Desclassificação parcial",
}

SITUACAO_DSCL = {
    "1": "Desclassificação solicitada",
    "2": "Desclassificação em processamento",
    "3": "Desclassificação enviada",
    "4": "Desclassificação acatada",
    "5": "Desclassificação recusada",
    "6": "Exclusão solicitada",
    "7": "Exclusão recusada",
    "8": "Desclassificação excluída",
    "9": "Desclassificação excluída via ofício",
}

TIPO_ESTADO_DSCL = {
    "1": "Valor desclassificado",
    "2": "Desclassificação revertida totalmente (judicial)",
    "3": "Desclassificação revertida totalmente (administrativa)",
    "4": "Desclassificação revertida parcialmente (judicial)",
    "5": "Desclassificação revertida parcialmente (administrativa)",
}

# campo do caso -> (dominio, de onde vem o texto, casas do codigo)
DO_CAMPO = {
    "desclassificacao_motivo": (MOTIVO_DSCL, "domínio Bacen MTV_DSCL, dicionário do COP", 3),
    "desclassificacao_tipo": (TIPO_DSCL, "domínio TIP_DSCL, dicionário do COP", 0),
    "desclassificacao_estado": (SITUACAO_DSCL, "domínio EST_DSCL, dicionário do COP", 0),
}

_SO_CODIGO = re.compile(r"^\s*(\d+)(?:\.0+)?\s*$")


def codigo(valor, casas: int = 0) -> str:
    """'4.0' -> '4'; '6' com 3 casas -> '006'. Vazio se nao for codigo."""
    achado = _SO_CODIGO.match(str(valor if valor is not None else ""))
    if not achado:
        return ""
    numero = achado.group(1).lstrip("0") or "0"
    return numero.zfill(casas) if casas else numero


def descrever(campo: str, valor) -> tuple[str, str]:
    """
    O valor com o texto do dominio ('999 - Outros') e a origem do texto.
    Se o campo nao tem dominio, ou o valor ja vem descrito, volta como
    esta, com origem vazia. Codigo fora da lista: 'codigo fora do dominio'.
    """
    if campo not in DO_CAMPO or valor in (None, ""):
        return ("" if valor is None else str(valor)), ""
    dominio, origem, casas = DO_CAMPO[campo]
    cod = codigo(valor, casas)
    if not cod:
        return str(valor), ""
    texto = dominio.get(cod)
    if texto is None:
        return cod, f"código fora do {origem.split(',')[0]}"
    return f"{cod} – {texto}", origem
