"""
As figuras do parecer (bloco 1.4): a gleba e o CAR na contratação, hoje e
o CAR novo da defesa.

Tudo vem do caso: a geometria (WKT da etapa 12 da captura) e as medidas de
área, que o Oracle calculou sobre a geometria inteira. Aqui só se acrescenta
o que o Oracle não mediu, com a origem dita na tela:

- distância entre a gleba e o CAR, quando a gleba está fora dele;
- deslocamento do CAR (hoje e o novo) em relação à versão da contratação,
  de centroide a centroide;
- os pontos mais próximos entre gleba e CAR e entre dois CARs, para o mapa
  desenhar a distância (bloco 1.7).

Essas duas são "aproximação plana no portal" (nucleo/geo.py): boas para o
texto do parecer, que fala em metros, não para cartório.

As coordenadas vão para a tela já em metros, num plano local comum a todas
as figuras, com o norte para cima. A tela desenha sem conta de projeção.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from contrato import caso as ct
from nucleo import geo

# Papel da camada -> rótulo da legenda. A cor fica no CSS, pelo papel.
PAPEIS = {
    "gleba": "Gleba utilizada",
    "car_contratacao": "CAR informado, versão da contratação",
    "car_hoje": "CAR informado, versão de hoje",
    "car_atual": "CAR na operação hoje",
    "car_novo": "CAR novo da defesa",
}

FIGURAS = (
    ("contratacao", "Na contratação"),
    ("hoje", "Hoje"),
    ("novo", "CAR novo da defesa"),
)

# Camadas que dependem de captura ainda não combinada (PLANO, bloco 1.4).
CAMADAS_A_COMBINAR = ("CAR vizinhos", "Embargos", "Autos de infração")

FONTE_GEOMETRIA = "Oracle SIGRO: OBJ_ESPA_CPTD_GLBA (gleba) e CAR_ORG_EXNO (CAR)"
ORIGEM_ORACLE = "Oracle, na captura"
ORIGEM_PLANO = "aproximação plana no portal"


@dataclass
class Camada:
    id: str
    papel: str
    rotulo: str
    poligonos: list  # em graus, até a projeção
    detalhe: str = ""


@dataclass
class Figura:
    id: str
    titulo: str
    camadas: list[Camada] = field(default_factory=list)
    medidas: list[dict] = field(default_factory=list)
    faltas: list[str] = field(default_factory=list)
    # segmentos para desenhar: pontos mais próximos e centro a centro (no plano)
    ligacoes: list[dict] = field(default_factory=list)


def _data(texto: str) -> str:
    texto = texto or ""
    return f"{texto[8:10]}/{texto[5:7]}/{texto[:4]}" if len(texto) >= 10 and texto[4] == "-" else texto


def _ha(valor: float) -> str:
    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _metros(valor: float) -> str:
    if valor >= 1000:
        return f"{_ha(valor / 1000)} km"
    return f"{valor:,.0f} m".replace(",", ".")


def _campo(caso: ct.Caso, nome: str) -> str:
    c = caso.campos.get(nome)
    return "" if c is None or c.valor is None else str(c.valor)


def _ler(wkt: str, nome: str, faltas: list[str]):
    if not wkt:
        return None
    try:
        return geo.ler_wkt(wkt)
    except geo.GeometriaInvalida as erro:
        faltas.append(f"{nome}: {erro}")
        return None


def _vigente(car: ct.Car, dia: str, faltas: Optional[list] = None) -> Optional[ct.VersaoCar]:
    """
    A versão que valia no dia (AAAA-MM-DD), pela mesma regra da captura. Se
    o dia cai num intervalo sem versão, a anterior mais próxima, dito em
    faltas (a mesma regra do caso, em nucleo/envio.py).
    """
    for v in car.versoes:
        if v.inicio and v.inicio[:10] <= dia and (not v.fim or v.fim[:10] > dia):
            return v
    antes = [v for v in car.versoes if v.inicio and v.inicio[:10] <= dia]
    if not antes:
        return None
    v = max(antes, key=lambda x: x.inicio)
    if faltas is not None:
        faltas.append(
            f"CAR {car.codigo}: sem versão na data da formalização; desenhada a anterior mais próxima, "
            f"de {_data(v.inicio)}" + (f" a {_data(v.fim)}" if v.fim else "")
        )
    return v


def _ultima(car: ct.Car) -> Optional[ct.VersaoCar]:
    abertas = [v for v in car.versoes if not v.fim]
    candidatas = abertas or car.versoes
    return max(candidatas, key=lambda v: v.inicio) if candidatas else None


def _camada_car(car, versao, papel, faltas) -> Optional[Camada]:
    if not car.versoes:
        faltas.append(f"CAR {car.codigo}: não veio do Oracle na captura")
        return None
    if versao is None:
        faltas.append(f"CAR {car.codigo}: sem versão vigente nesta data")
        return None
    rotulo = f"CAR {car.codigo}, versão de {_data(versao.inicio)}"
    poligonos = _ler(versao.geometria_wkt, rotulo, faltas)
    if poligonos is None:
        if not versao.geometria_wkt:
            faltas.append(f"{rotulo}: a captura não trouxe a geometria")
        return None
    detalhe = f"{versao.situacao}" + (f", {_ha(versao.area_ha)} ha" if versao.area_ha else "")
    return Camada(f"{papel}:{car.codigo}:{versao.id}", papel, rotulo, poligonos, detalhe)


FALTA_CAR_NOVO = (
    "CAR novo da defesa não informado. Para trazer as versões e o desenho, use “Capturar de "
    "novo” na Análise individual e digite o CAR novo: o portal captura no SAS e abre uma "
    "análise nova. Informar só o código em Dados da operação não traz o desenho."
)

# Acima disto (vértices de um vezes vértices do outro), a distância entre dois
# CARs não é calculada no portal: levaria segundos para uma linha no mapa.
MAX_PARES_DE_VERTICES = 3_000_000


def _referencia(car: ct.Car, emissao: str) -> Optional[Camada]:
    """O CAR da contratação, de fundo, nas figuras de hoje e do CAR novo."""
    if not emissao:
        return None
    return _camada_car(car, _vigente(car, emissao), "car_contratacao", [])


def montar(caso: ct.Caso) -> list[Figura]:
    """As três figuras, ainda em graus."""
    faltas_gerais: list[str] = []
    glebas = []
    for g in caso.glebas:
        rotulo = f"Gleba {g.utilizacao}" + ("" if g.vigente else " (só no histórico)")
        poligonos = _ler(g.geometria_wkt, rotulo, faltas_gerais)
        if poligonos is None:
            if not g.geometria_wkt:
                faltas_gerais.append(f"{rotulo}: a captura não trouxe a geometria")
            continue
        detalhe = f"{_ha(g.area_ha)} ha" if g.area_ha else ""
        glebas.append((g, Camada(f"gleba:{g.utilizacao}", "gleba", rotulo, poligonos, detalhe)))

    por_papel = {c.papel: c for c in caso.cars}
    car_contr = por_papel.get("contratacao")
    car_atual = por_papel.get("atual")
    codigo_novo = _campo(caso, "car_novo")
    car_novo = next((c for c in caso.cars if codigo_novo and c.codigo == codigo_novo), None)
    emissao = _campo(caso, "data_emissao")[:10]

    figuras = []
    for id_, titulo in FIGURAS:
        f = Figura(id_, titulo, faltas=list(faltas_gerais))
        f.camadas += [c for _, c in glebas]
        medida_de = {"contratacao": "dentro_car_contratacao", "hoje": "dentro_car_hoje",
                     "novo": "dentro_car_novo"}[id_]

        if id_ == "contratacao":
            if car_contr is None:
                f.faltas.append("CAR informado na contratação não veio")
            elif not emissao:
                f.faltas.append("sem data de formalização para escolher a versão do CAR")
            else:
                c = _camada_car(car_contr, _vigente(car_contr, emissao, f.faltas), "car_contratacao", f.faltas)
                if c:
                    f.camadas.append(c)
        elif id_ == "hoje":
            if car_contr is None:
                f.faltas.append("CAR informado na contratação não veio")
            else:
                c = _camada_car(car_contr, _ultima(car_contr), "car_hoje", f.faltas)
                if c:
                    f.camadas.append(c)
                    ref = _referencia(car_contr, emissao)
                    if ref and ref.id.split(":")[-1] != c.id.split(":")[-1]:
                        f.camadas.append(ref)
            if car_atual is not None and car_atual is not car_contr:
                c = _camada_car(car_atual, _ultima(car_atual), "car_atual", f.faltas)
                if c:
                    f.camadas.append(c)
        else:
            if not codigo_novo:
                f.faltas.append(FALTA_CAR_NOVO)
            elif car_novo is None:
                f.faltas.append(
                    f"CAR {codigo_novo}: não veio na captura, então não há geometria. "
                    "Gere o caso de novo no ANALISA com este CAR em “CAR novo apresentado na defesa”."
                )
            else:
                c = _camada_car(car_novo, _ultima(car_novo), "car_novo", f.faltas)
                if c:
                    f.camadas.append(c)
            ref = _referencia(car_contr, emissao) if car_contr is not None else None
            if ref and (car_novo is None or car_novo.codigo != car_contr.codigo):
                f.camadas.append(ref)

        # Medidas do Oracle: percentual sempre com o denominador.
        qual = {"contratacao": "do CAR informado, versão da contratação",
                "hoje": "do CAR informado, versão de hoje", "novo": "do CAR novo"}[id_]
        for g in caso.glebas:
            m = getattr(g, medida_de)
            if m is not None:
                f.medidas.append({
                    "rotulo": f"Gleba {g.utilizacao} dentro {qual}",
                    "valor": f"{_ha(m.percentual)}% ({_ha(m.dentro_ha)} de {_ha(m.total_ha)} ha)",
                    "origem": ORIGEM_ORACLE,
                })
        figuras.append(f)
    return figuras


def _vertices(poligonos) -> int:
    return sum(len(anel) for pol in poligonos for anel in pol)


def _ligar(figura: Figura, a: Camada, b: Camada, plano: geo.Plano, rotulo: str, tipo: str) -> Optional[float]:
    ma, mb = plano.metros(a.poligonos), plano.metros(b.poligonos)
    if tipo == "car" and _vertices(ma) * _vertices(mb) > MAX_PARES_DE_VERTICES:
        return None
    d, p, q = geo.mais_proximos(ma, mb)
    if p is not None and d > 0:
        figura.ligacoes.append({
            "tipo": "proximos", "de": a.id, "para": b.id, "valor": _metros(d), "rotulo": rotulo,
            "p": [round(p[0], 2), round(p[1], 2)], "q": [round(q[0], 2), round(q[1], 2)],
        })
    return d


def _medidas_planas(figura: Figura, plano: geo.Plano) -> None:
    glebas = [c for c in figura.camadas if c.papel == "gleba"]
    cars = [c for c in figura.camadas if c.papel != "gleba"]
    for g in glebas:
        for c in cars:
            rotulo = f"Distância da {g.rotulo.lower()} ao {PAPEIS[c.papel]}"
            d = _ligar(figura, g, c, plano, rotulo, "gleba")
            figura.medidas.append({
                "rotulo": rotulo,
                "valor": "encosta ou está dentro" if d == 0 else _metros(d),
                "origem": ORIGEM_PLANO,
            })
    for i, a in enumerate(cars):
        for b in cars[i + 1:]:
            rotulo = f"Distância entre o {PAPEIS[a.papel]} e o {PAPEIS[b.papel]}"
            d = _ligar(figura, a, b, plano, rotulo, "car")
            if d:
                figura.medidas.append({"rotulo": rotulo, "valor": _metros(d), "origem": ORIGEM_PLANO})


def _deslocamento(figura: Figura, de: Camada, para: Camada, plano: geo.Plano, rotulo: str) -> None:
    (x1, y1) = geo.centroide(plano.metros(de.poligonos))
    (x2, y2) = geo.centroide(plano.metros(para.poligonos))
    d = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    figura.medidas.append({"rotulo": rotulo, "valor": _metros(d), "origem": ORIGEM_PLANO})
    if d > 0:
        figura.ligacoes.append({
            "tipo": "centro", "de": de.id, "para": para.id, "valor": _metros(d), "rotulo": rotulo,
            "p": [round(x1, 2), round(y1, 2)], "q": [round(x2, 2), round(y2, 2)],
        })


def para_tela(caso: ct.Caso) -> dict:
    """As figuras projetadas no plano local, com medidas e faltas."""
    figuras = montar(caso)
    todas = [c.poligonos for f in figuras for c in f.camadas]
    if not todas:
        plano = None
    else:
        so_glebas = [c.poligonos for f in figuras for c in f.camadas if c.papel == "gleba"]
        plano = geo.Plano.para(so_glebas or todas)

    saida = []
    for f in figuras:
        if plano is not None:
            _medidas_planas(f, plano)
            por_papel = {c.papel: c for c in f.camadas}
            base = por_papel.get("car_contratacao")
            for papel, rotulo in (
                ("car_hoje", "Deslocamento do CAR informado desde a contratação (centro a centro)"),
                ("car_novo", "Deslocamento do CAR novo em relação ao da contratação (centro a centro)"),
            ):
                if base is not None and papel in por_papel:
                    _deslocamento(f, base, por_papel[papel], plano, rotulo)
        saida.append(f)

    def camada(c: Camada) -> dict:
        aneis = [
            [[round(x, 2), round(y, 2)] for x, y in anel]
            for pol in plano.metros(c.poligonos) for anel in pol
        ]
        return {"id": c.id, "papel": c.papel, "rotulo": c.rotulo, "detalhe": c.detalhe,
                "legenda": PAPEIS[c.papel], "aneis": aneis}

    return {
        "origem": None if plano is None else {"lon": round(plano.lon0, 6), "lat": round(plano.lat0, 6)},
        "fonte": FONTE_GEOMETRIA,
        "a_combinar": list(CAMADAS_A_COMBINAR),
        "figuras": [
            {
                "id": f.id,
                "titulo": f.titulo,
                "camadas": [camada(c) for c in f.camadas] if plano else [],
                "medidas": f.medidas,
                "faltas": f.faltas,
                "ligacoes": f.ligacoes if plano else [],
            }
            for f in saida
        ],
    }
