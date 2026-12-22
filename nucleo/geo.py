"""
Geometria plana para os mapas do parecer, so com a biblioteca padrao.

POR QUE SEM SHAPELY

A maquina do banco nao tem shapely nem pyproj, e o mapa do parecer nao
precisa deles: as medidas que vao para o texto (area da gleba, area dentro
do CAR, percentual) ja vem calculadas pelo Oracle, sobre a geometria
inteira. Aqui so se desenha e se mede o que o Oracle nao mediu: a
distancia entre a gleba e o CAR, e o deslocamento entre versoes do CAR.

A PROJECAO

As coordenadas do Oracle sao graus (SIRGAS 2000, SRID 4674). Para desenhar
e medir em metros, cada figura usa um plano local: a partir de um ponto de
origem, o grau de longitude e o de latitude viram metros pelos raios do
elipsoide GRS80 naquela latitude. Numa area do tamanho de um imovel rural
o erro fica bem abaixo de 0,1%: serve para distancia e escala de mapa, e
por isso a tela diz que a distancia e "aproximacao plana".

O QUE SE LE

POLYGON, MULTIPOLYGON e GEOMETRYCOLLECTION com poligonos, com ou sem
"SRID=...;" na frente e com ou sem Z (que se descarta). Outro tipo e
recusado com GeometriaInvalida, sem tentar adivinhar.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Iterable, Optional

import pandas as pd

Ponto = tuple[float, float]
Anel = list[Ponto]
Poligono = list[Anel]  # o primeiro anel e o externo; os outros, buracos

# GRS80, o elipsoide do SIRGAS 2000
_A = 6378137.0
_E2 = 0.00669438002290


class GeometriaInvalida(ValueError):
    """O WKT nao e um poligono que se saiba ler."""


# ============================================================
# WKT
# ============================================================

_NUMERO = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def _aneis_de(texto: str) -> list[Anel]:
    aneis = []
    for bruto in re.findall(r"\(([^()]*)\)", texto):
        anel = []
        for par in bruto.split(","):
            numeros = re.findall(_NUMERO, par)
            if len(numeros) < 2:
                raise GeometriaInvalida(f"coordenada incompleta: {par.strip()[:40]!r}")
            anel.append((float(numeros[0]), float(numeros[1])))
        if len(anel) < 3:
            raise GeometriaInvalida("anel com menos de três pontos")
        aneis.append(anel)
    return aneis


def _grupos(texto: str, nivel: int) -> list[tuple[int, int]]:
    """Inicio e fim de cada grupo de parenteses que abre no nivel dado."""
    grupos, profundidade, inicio = [], 0, None
    for i, letra in enumerate(texto):
        if letra == "(":
            profundidade += 1
            if profundidade == nivel:
                inicio = i
        elif letra == ")":
            if profundidade == nivel and inicio is not None:
                grupos.append((inicio, i + 1))
                inicio = None
            profundidade -= 1
    return grupos


def ler_wkt(texto: str) -> list[Poligono]:
    """Lista de poligonos, cada um com o anel externo e os buracos."""
    texto = (texto or "").strip()
    if texto.upper().startswith("SRID=") and ";" in texto:
        texto = texto.split(";", 1)[1].strip()
    if not texto:
        raise GeometriaInvalida("WKT vazio")
    if texto.count("(") != texto.count(")"):
        raise GeometriaInvalida("parênteses desbalanceados: o WKT veio cortado")

    tipo = re.match(r"[A-Za-z]+", texto)
    tipo = tipo.group(0).upper() if tipo else ""

    if tipo == "POLYGON":
        return [_aneis_de(texto)]
    if tipo == "MULTIPOLYGON":
        poligonos = [_aneis_de(texto[a:b]) for a, b in _grupos(texto, 2)]
    elif tipo == "GEOMETRYCOLLECTION":
        poligonos = []
        corpo_ini = texto.index("(")
        corpo = texto[corpo_ini:]
        anterior = 0
        for a, b in _grupos(corpo, 2):
            # o nome do membro esta entre o fim do anterior e este grupo
            nome = re.findall(r"[A-Za-z]+", corpo[anterior:a])
            membro = nome[-1].upper() if nome else ""
            if membro not in ("POLYGON", "MULTIPOLYGON"):
                raise GeometriaInvalida(f"coleção com {membro or 'membro sem tipo'}")
            poligonos += ler_wkt(membro + " " + corpo[a:b])
            anterior = b
    else:
        raise GeometriaInvalida(f"tipo {tipo or 'desconhecido'}: só polígono se desenha")
    if not poligonos:
        raise GeometriaInvalida("nenhum polígono na geometria")
    return poligonos


# ============================================================
# FATIAS DA CAPTURA
# ============================================================

@dataclass
class Geometria:
    tipo: str  # GLEBA ou CAR
    id: str
    versao: str
    inicio: object
    fim: object
    srid: str
    wkt: str
    completa: bool  # o tamanho bate com o do Oracle


def juntar_fatias(quadro: Optional[pd.DataFrame]) -> list[Geometria]:
    """
    Junta as fatias de prova_geo (uma linha por fatia de 4.000 caracteres)
    pela ordem de PARTE. Se o total nao bate com TAM_WKT, a geometria fica
    marcada como incompleta: melhor nao desenhar do que desenhar errado.
    """
    if quadro is None or quadro.empty:
        return []
    q = quadro.rename(columns=lambda c: str(c).strip().upper())
    for coluna in ("VERSAO", "DT_INC_VGC", "DT_FIM_VGC", "SRID", "TAM_WKT"):
        if coluna not in q.columns:
            q[coluna] = None
    q["_V"] = q["VERSAO"].map(id_versao)
    q["PARTE"] = pd.to_numeric(q["PARTE"], errors="coerce")

    resultado = []
    for (tipo, id_, versao), grupo in q.groupby(
        [q["TIPO"].map(_texto), q["ID"].map(_texto), "_V"], sort=False
    ):
        grupo = grupo.sort_values("PARTE")
        # A etapa 12 manda espaço como "_" (o SAS apaga espaço no fim da fatia).
        wkt = "".join(_texto(p, aparar=False) for p in grupo["WKT_PARTE"]).replace("_", " ").strip()
        tamanho = pd.to_numeric(grupo["TAM_WKT"].iloc[0], errors="coerce")
        partes = list(grupo["PARTE"].dropna().astype(int))
        sequencia = partes == list(range(1, len(partes) + 1))
        completa = sequencia and (pd.isna(tamanho) or int(tamanho) == len(wkt))
        resultado.append(Geometria(
            tipo=tipo.upper(), id=id_, versao=versao,
            inicio=grupo["DT_INC_VGC"].iloc[0], fim=grupo["DT_FIM_VGC"].iloc[0],
            srid=_texto(grupo["SRID"].iloc[0]), wkt=wkt, completa=bool(completa),
        ))
    return resultado


def id_versao(valor) -> str:
    """CD_IDFR_CAR como texto: 7, 7.0 e "7.0" sao a mesma versao."""
    return re.sub(r"\.0+$", "", _texto(valor))


def _texto(valor, aparar: bool = True) -> str:
    if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip() if aparar else str(valor)


# ============================================================
# PLANO LOCAL
# ============================================================

class Plano:
    """Graus para metros em torno de uma origem (lon0, lat0)."""

    def __init__(self, lon0: float, lat0: float):
        self.lon0, self.lat0 = lon0, lat0
        fi = math.radians(lat0)
        w = 1 - _E2 * math.sin(fi) ** 2
        self.mx = math.radians(1) * _A / math.sqrt(w) * math.cos(fi)  # metros por grau de lon
        self.my = math.radians(1) * _A * (1 - _E2) / w ** 1.5  # metros por grau de lat

    def metros(self, poligonos: list[Poligono]) -> list[Poligono]:
        return [
            [[((x - self.lon0) * self.mx, (y - self.lat0) * self.my) for x, y in anel] for anel in pol]
            for pol in poligonos
        ]

    @classmethod
    def para(cls, poligonos: Iterable[list[Poligono]]) -> "Plano":
        caixa = extensao([p for grupo in poligonos for p in grupo])
        return cls((caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2)


# ============================================================
# MEDIDAS NO PLANO (metros)
# ============================================================

def extensao(poligonos: list[Poligono]) -> tuple[float, float, float, float]:
    xs = [x for pol in poligonos for anel in pol for x, _ in anel]
    ys = [y for pol in poligonos for anel in pol for _, y in anel]
    if not xs:
        raise GeometriaInvalida("geometria sem pontos")
    return min(xs), min(ys), max(xs), max(ys)


def _area_assinada(anel: Anel) -> float:
    soma = 0.0
    for (x1, y1), (x2, y2) in zip(anel, anel[1:] + anel[:1]):
        soma += x1 * y2 - x2 * y1
    return soma / 2


def area(poligonos: list[Poligono]) -> float:
    """Area em m2: anel externo menos os buracos."""
    total = 0.0
    for pol in poligonos:
        total += abs(_area_assinada(pol[0])) - sum(abs(_area_assinada(b)) for b in pol[1:])
    return total


def centroide(poligonos: list[Poligono]) -> Ponto:
    ax = ay = soma = 0.0
    for pol in poligonos:
        for i, anel in enumerate(pol):
            a = _area_assinada(anel)
            if a == 0:
                continue
            sinal = 1 if i == 0 else -1
            cx = cy = 0.0
            for (x1, y1), (x2, y2) in zip(anel, anel[1:] + anel[:1]):
                f = x1 * y2 - x2 * y1
                cx += (x1 + x2) * f
                cy += (y1 + y2) * f
            peso = sinal * abs(a)
            ax += cx / (6 * a) * peso
            ay += cy / (6 * a) * peso
            soma += peso
    if soma == 0:
        x0, y0, x1, y1 = extensao(poligonos)
        return (x0 + x1) / 2, (y0 + y1) / 2
    return ax / soma, ay / soma


def dentro(ponto: Ponto, poligonos: list[Poligono]) -> bool:
    """O ponto esta dentro de algum poligono (fora dos buracos)."""
    x, y = ponto
    for pol in poligonos:
        cruzamentos = 0
        for anel in pol:
            for (x1, y1), (x2, y2) in zip(anel, anel[1:] + anel[:1]):
                if (y1 > y) != (y2 > y):
                    xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                    if xc > x:
                        cruzamentos += 1
        if cruzamentos % 2:
            return True
    return False


def _segmentos(poligonos: list[Poligono]):
    for pol in poligonos:
        for anel in pol:
            yield from zip(anel, anel[1:] + anel[:1])


def _projecao(p: Ponto, a: Ponto, b: Ponto) -> Ponto:
    """O ponto do segmento ab mais perto de p."""
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return ax + t * dx, ay + t * dy


def _dist_ponto_segmento(p: Ponto, a: Ponto, b: Ponto) -> float:
    q = _projecao(p, a, b)
    return math.hypot(p[0] - q[0], p[1] - q[1])


def _cruzam(a: Ponto, b: Ponto, c: Ponto, d: Ponto) -> bool:
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = lado(c, d, a), lado(c, d, b), lado(a, b, c), lado(a, b, d)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))


def mais_proximos(a: list[Poligono], b: list[Poligono]) -> tuple[float, Optional[Ponto], Optional[Ponto]]:
    """
    Menor distancia em metros entre duas geometrias e os dois pontos onde
    ela acontece (um em a, outro em b). (0, None, None) se elas se tocam ou
    uma esta dentro da outra. Forca bruta com corte por caixa: serve para
    as poucas geometrias de um parecer, nao para lote.
    """
    if not a or not b:
        raise GeometriaInvalida("geometria vazia")
    if dentro(a[0][0][0], b) or dentro(b[0][0][0], a):
        return 0.0, None, None
    seg_a, seg_b = list(_segmentos(a)), list(_segmentos(b))
    melhor, par = math.inf, (None, None)
    for p1, p2 in seg_a:
        ax0, ax1 = min(p1[0], p2[0]), max(p1[0], p2[0])
        ay0, ay1 = min(p1[1], p2[1]), max(p1[1], p2[1])
        for q1, q2 in seg_b:
            # caixa do segmento de b, afastada do de a mais que o melhor ate aqui
            if (min(q1[0], q2[0]) - ax1 > melhor or ax0 - max(q1[0], q2[0]) > melhor
                    or min(q1[1], q2[1]) - ay1 > melhor or ay0 - max(q1[1], q2[1]) > melhor):
                continue
            if _cruzam(p1, p2, q1, q2):
                return 0.0, None, None
            for de, segmento, de_a in ((p1, (q1, q2), True), (p2, (q1, q2), True),
                                       (q1, (p1, p2), False), (q2, (p1, p2), False)):
                ponto = _projecao(de, *segmento)
                d = math.hypot(de[0] - ponto[0], de[1] - ponto[1])
                if d < melhor:
                    melhor, par = d, ((de, ponto) if de_a else (ponto, de))
    return melhor, par[0], par[1]


def distancia(a: list[Poligono], b: list[Poligono]) -> float:
    """Menor distancia em metros entre duas geometrias; 0 se elas se tocam."""
    return mais_proximos(a, b)[0]
