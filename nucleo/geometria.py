"""
Conferencia de geometria em WKT, antes de baixar.

O RISCO QUE ISTO EXISTE PARA PEGAR

A conversao no Oracle e DBMS_LOB.SUBSTR(SDO_UTIL.TO_WKTGEOMETRY(...),
32767, 1): ela pega os primeiros 32.767 caracteres do texto. Um poligono
grande passa disso, e o que chega e um WKT CORTADO NO MEIO - texto
plausivel, que abre em qualquer editor, e que nenhuma ferramenta aceita
como geometria.

Nao ha erro em lugar nenhum: nem no Oracle, que fez o que foi pedido, nem
no SAS, que recebeu texto. O arquivo baixa, o CSV abre, a coluna esta
preenchida. So no QGIS, dias depois, a feicao nao carrega.

Por isso a conferencia acontece ANTES do download, sobre o que esta na
tela.

O QUE SE CONFERE, E COM O QUE

Sem dependencia nova. Shapely faria validacao topologica de verdade -
auto-intersecao, orientacao de anel - mas nao esta no projeto, e a maior
parte do estrago aqui nao e topologica: e texto truncado. Parenteses
desbalanceados denunciam isso com certeza, e sao de graca.

O que se afirma, portanto, e modesto e verificavel: o texto esta inteiro,
o tipo e o que se espera, o anel fecha, as coordenadas caem no Brasil.
Nada aqui diz que o poligono e topologicamente valido - e a tela nao deve
dizer que diz.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd


# O corte usado na conversao. Um WKT com exatamente este tamanho quase
# certamente foi truncado - a coincidencia de um poligono terminar no
# caractere 32.767 e remota.
CORTE = 32767

TIPOS = (
    "POINT", "LINESTRING", "POLYGON",
    "MULTIPOINT", "MULTILINESTRING", "MULTIPOLYGON",
    "GEOMETRYCOLLECTION",
)

# Envelope generoso do territorio brasileiro, com folga para as ilhas
# oceanicas. Serve para pegar troca de eixo - lat no lugar de lon - e
# coordenada projetada onde se esperava grau, nao para validar limite.
LON_MIN, LON_MAX = -74.5, -28.0
LAT_MIN, LAT_MAX = -34.5, 6.0

NUMERO = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


@dataclass
class Diagnostico:
    """O que se sabe sobre uma geometria."""

    tipo: str = ""
    vertices: int = 0
    caracteres: int = 0
    problemas: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problemas

    @property
    def resumo(self) -> str:
        return "; ".join(self.problemas) if self.problemas else "ok"


def parece_wkt(valor) -> bool:
    """Se o texto comeca como uma geometria WKT."""
    texto = str(valor or "").strip().upper()

    return texto.startswith(TIPOS)


def tipo_de(texto: str) -> str:
    achado = re.match(r"\s*([A-Z]+)", str(texto or "").upper())

    return achado.group(1) if achado and achado.group(1) in TIPOS else ""


def _coordenadas(texto: str) -> list[tuple[float, float]]:
    """
    Os pares (x, y) do WKT, na ordem em que aparecem.

    Le so os dois primeiros numeros de cada par: geometria com Z ou M tem
    tres ou quatro por vertice, e altitude nao interessa a nenhuma das
    conferencias aqui.
    """
    corpo = texto[texto.find("(") :] if "(" in texto else ""
    pares: list[tuple[float, float]] = []

    for trecho in re.split(r"[(),]", corpo):
        numeros = NUMERO.findall(trecho)

        if len(numeros) >= 2:
            try:
                pares.append((float(numeros[0]), float(numeros[1])))
            except ValueError:
                continue

    return pares


def _aneis_fechados(texto: str) -> bool:
    """
    Todo anel de poligono comeca e termina no mesmo ponto.

    Conferido por anel, e nao so no primeiro: um multipoligono pode ter o
    primeiro perfeito e o terceiro cortado.
    """
    aneis = re.findall(r"\(([^()]*)\)", texto)

    for anel in aneis:
        pontos = [p.strip() for p in anel.split(",") if p.strip()]

        if len(pontos) < 4:
            return False

        primeiro = NUMERO.findall(pontos[0])[:2]
        ultimo = NUMERO.findall(pontos[-1])[:2]

        if primeiro != ultimo:
            return False

    return True


def diagnosticar(valor) -> Diagnostico:
    """Confere uma geometria e diz o que ha de errado com ela."""
    texto = str(valor or "").strip()
    achado = Diagnostico(caracteres=len(texto))

    if not texto:
        achado.problemas.append("vazio")
        return achado

    achado.tipo = tipo_de(texto)

    if not achado.tipo:
        achado.problemas.append("não parece WKT")
        return achado

    # Truncamento, que e o defeito mais provavel e o mais silencioso.
    # Parentese desbalanceado e prova; o tamanho no corte e indicio forte.
    if texto.count("(") != texto.count(")"):
        achado.problemas.append("truncado (parênteses não fecham)")
    elif len(texto) >= CORTE:
        achado.problemas.append(f"suspeito de truncamento (exatamente {CORTE} caracteres)")

    coordenadas = _coordenadas(texto)
    achado.vertices = len(coordenadas)

    if not coordenadas:
        achado.problemas.append("sem coordenadas")
        return achado

    if achado.tipo in ("POLYGON", "MULTIPOLYGON") and not achado.problemas:
        if not _aneis_fechados(texto):
            achado.problemas.append("anel não fecha")

    fora = [
        (x, y)
        for x, y in coordenadas
        if not (LON_MIN <= x <= LON_MAX and LAT_MIN <= y <= LAT_MAX)
    ]

    if fora:
        x, y = fora[0]
        achado.problemas.append(
            f"{len(fora)} coordenada(s) fora do Brasil, ex.: ({x}, {y}) — "
            f"pode ser eixo trocado ou coordenada projetada"
        )

    return achado


def colunas_wkt(dados: pd.DataFrame) -> list[str]:
    """
    As colunas que contem geometria em texto.

    Detecta pelo conteudo, e nao pelo nome: a conversao gera _WKT por
    convencao, mas uma coluna renomeada a mao continua sendo geometria.
    """
    achadas: list[str] = []

    for coluna in dados.columns:
        amostra = dados[coluna].dropna().head(20)

        if len(amostra) and amostra.map(parece_wkt).any():
            achadas.append(str(coluna))

    return achadas


def conferir(dados: pd.DataFrame, coluna: str) -> pd.DataFrame:
    """
    Uma linha por geometria, com o diagnostico de cada uma.

    Devolve o quadro inteiro, e nao so os problemas: a tela precisa poder
    dizer quantas estao boas, e "nenhum problema" so significa alguma
    coisa quando se sabe quantas foram olhadas.
    """
    achados = [diagnosticar(v) for v in dados[coluna]]

    return pd.DataFrame(
        {
            "linha": range(1, len(achados) + 1),
            "tipo": [a.tipo for a in achados],
            "vertices": [a.vertices for a in achados],
            "caracteres": [a.caracteres for a in achados],
            "situacao": ["ok" if a.ok else "problema" for a in achados],
            "detalhe": [a.resumo for a in achados],
        }
    )


def resumir(conferencia: pd.DataFrame) -> dict[str, int]:
    """Contagens para a tela, sem obrigar a ler linha a linha."""
    if conferencia.empty:
        return {"total": 0, "ok": 0, "problemas": 0, "truncadas": 0}

    detalhe = conferencia["detalhe"].astype(str)

    return {
        "total": len(conferencia),
        "ok": int((conferencia["situacao"] == "ok").sum()),
        "problemas": int((conferencia["situacao"] != "ok").sum()),
        "truncadas": int(detalhe.str.contains("truncad").sum()),
    }
