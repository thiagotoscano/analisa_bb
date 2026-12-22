"""Geometria plana dos mapas do parecer (nucleo/geo.py)."""

import math

import pandas as pd
import pytest

from nucleo import geo

QUADRADO = "POLYGON ((0 0, 10 0, 10 10, 0 10, 0 0))"


def test_le_poligono_multipoligono_e_colecao():
    assert len(geo.ler_wkt(QUADRADO)) == 1
    multi = geo.ler_wkt(
        "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)), ((5 5, 6 5, 6 6, 5 5), (5.1 5.1, 5.2 5.1, 5.2 5.2, 5.1 5.1)))"
    )
    assert len(multi) == 2 and len(multi[1]) == 2  # o segundo tem um buraco
    colecao = geo.ler_wkt(
        "GEOMETRYCOLLECTION (POLYGON ((0 0, 1 0, 1 1, 0 0)), "
        "MULTIPOLYGON (((5 5, 6 5, 6 6, 5 5)), ((7 7, 8 7, 8 8, 7 7))))"
    )
    assert len(colecao) == 3


def test_le_com_srid_e_z_e_notacao_cientifica():
    pol = geo.ler_wkt("SRID=4674;POLYGON Z ((-4.8E1 -1.5E1 0, -47.9 -15 0, -47.9 -14.9 0, -48 -15 0))")
    assert pol[0][0][0] == (-48.0, -15.0)


@pytest.mark.parametrize("wkt, trecho", [
    ("", "vazio"),
    ("POLYGON ((0 0, 1 0, 1 1, 0 0)", "cortado"),
    ("POINT (1 2)", "só polígono"),
    ("GEOMETRYCOLLECTION (POINT (1 2), POLYGON ((0 0, 1 0, 1 1, 0 0)))", "POINT"),
    ("POLYGON ((0 0, 1 0))", "menos de três"),
])
def test_recusa_o_que_nao_e_poligono_inteiro(wkt, trecho):
    with pytest.raises(geo.GeometriaInvalida, match=trecho):
        geo.ler_wkt(wkt)


def test_area_com_buraco_e_centroide():
    pol = geo.ler_wkt("POLYGON ((0 0, 10 0, 10 10, 0 10, 0 0), (2 2, 4 2, 4 4, 2 4, 2 2))")
    assert geo.area(pol) == pytest.approx(96)
    x, y = geo.centroide(geo.ler_wkt(QUADRADO))
    assert (x, y) == (pytest.approx(5), pytest.approx(5))


def test_distancia_zero_quando_toca_ou_contem():
    grande = geo.ler_wkt(QUADRADO)
    dentro = geo.ler_wkt("POLYGON ((2 2, 3 2, 3 3, 2 2))")
    cruza = geo.ler_wkt("POLYGON ((5 5, 15 5, 15 15, 5 5))")
    assert geo.distancia(grande, dentro) == 0
    assert geo.distancia(dentro, grande) == 0
    assert geo.distancia(grande, cruza) == 0


def test_distancia_entre_separados():
    a = geo.ler_wkt(QUADRADO)
    b = geo.ler_wkt("POLYGON ((13 0, 20 0, 20 10, 13 10, 13 0))")
    assert geo.distancia(a, b) == pytest.approx(3)
    c = geo.ler_wkt("POLYGON ((13 14, 20 14, 20 20, 13 14))")  # na diagonal
    assert geo.distancia(a, c) == pytest.approx(5)


def test_plano_local_da_metros_proximos_do_real():
    # 0,01 grau em Brasilia: ~1.106 m de latitude e ~1.075 m de longitude
    plano = geo.Plano(-47.9, -15.8)
    pol = plano.metros([[[(-47.9, -15.8), (-47.89, -15.8), (-47.89, -15.79), (-47.9, -15.8)]]])
    (_, _), (x, _), (_, y) = pol[0][0][:3]
    assert x == pytest.approx(1071.6, rel=2e-3)
    assert y == pytest.approx(1106.0, rel=2e-3)
    # um hectare desenhado em graus volta como ~10.000 m2
    lado_lon, lado_lat = 100 / plano.mx, 100 / plano.my
    ha = [[[(0, 0), (lado_lon, 0), (lado_lon, lado_lat), (0, lado_lat), (0, 0)]]]
    plano0 = geo.Plano(0, 0)
    plano.lon0, plano.lat0 = 0, 0
    assert geo.area(plano.metros(ha)) == pytest.approx(10000, rel=1e-9)
    assert plano0.mx > plano.mx  # no equador o grau de longitude e maior


def test_juntar_fatias_pela_ordem_e_confere_tamanho():
    wkt = "POLYGON ((0 0, 10 0, 10 10, 0 10, 0 0))"
    partes = [wkt[:15], wkt[15:30], wkt[30:]]
    quadro = pd.DataFrame({
        "tipo": ["CAR"] * 3 + ["GLEBA", "GLEBA"],
        "id": ["GO-1"] * 3 + ["123", "123"],
        "versao": ["7.0"] * 3 + [None, None],
        "DT_INC_VGC": [pd.Timestamp("2024-01-01")] * 3 + [None, None],
        "DT_FIM_VGC": [None] * 5,
        "SRID": [4674.0] * 5,
        "TAM_WKT": [len(wkt)] * 3 + [len(wkt), len(wkt)],
        "PARTE": [3, 1, 2, 1, 3],  # fora de ordem; a gleba perdeu a fatia 2
        "WKT_PARTE": [partes[2], partes[0], partes[1], partes[0], partes[2]],
    })
    car, gleba = geo.juntar_fatias(quadro)
    assert (car.tipo, car.id, car.versao, car.srid) == ("CAR", "GO-1", "7", "4674")
    assert car.wkt == wkt and car.completa
    assert gleba.versao == "" and not gleba.completa


def test_fatia_com_espaco_na_emenda_nao_perde_o_espaco():
    wkt = "POLYGON ((0 0, 10 0, 10 10, 0 0))"
    corte = wkt.index(" 10 0")  # a segunda fatia comeca com espaco
    quadro = pd.DataFrame({
        "TIPO": ["GLEBA", "GLEBA"], "ID": ["1", "1"], "PARTE": [1, 2],
        "TAM_WKT": [len(wkt)] * 2, "WKT_PARTE": [wkt[:corte], wkt[corte:]],
    })
    (g,) = geo.juntar_fatias(quadro)
    assert g.wkt == wkt and g.completa
    assert math.isclose(geo.area(geo.ler_wkt(g.wkt)), 50)


def test_juntar_fatias_destroca_o_espaco_que_vem_como_sublinhado():
    # A etapa 12 (0.6.2) manda espaço como "_": o SAS apagaria o espaço
    # no fim da fatia ("0 0, 10" + " 0" viraria "0 0, 100").
    wkt = "POLYGON ((0 0, 10 0, 10 10, 0 10, 0 0))"
    corte = wkt.index(" 0,", 12) + 1  # a primeira fatia termina num espaço
    fatias = [wkt[:corte].replace(" ", "_").rstrip(), wkt[corte:].replace(" ", "_")]
    assert fatias[0].endswith("_")
    quadro = pd.DataFrame({
        "TIPO": ["CAR", "CAR"], "ID": ["GO-1", "GO-1"], "VERSAO": ["7", "7"],
        "TAM_WKT": [len(wkt)] * 2, "PARTE": [1, 2], "WKT_PARTE": fatias,
    })
    (car,) = geo.juntar_fatias(quadro)
    assert car.wkt == wkt and car.completa
