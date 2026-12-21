from nucleo import animacao


def test_sao_cem_palavras_sem_repetir():
    todas = [p for fase in animacao.FASES.values() for p in fase]
    assert len(todas) == 100
    assert len(set(todas)) == 100


def test_fase_da_etapa_pelas_pistas():
    assert animacao.fase_da_etapa("sobreposicao", "Gleba dentro do CAR") == "geo"
    assert animacao.fase_da_etapa("rota_rco", "Cédula e mensagens") == "captura"
    assert animacao.fase_da_etapa("") == "captura"


def test_palavras_da_fase_com_tempero_e_ordem_estavel():
    lista = animacao.palavras("geo", "etapa 6")
    assert len(lista) == animacao.PALAVRAS_POR_VOLTA
    assert sum(p in animacao.FASES["geo"] for p in lista) == animacao.PALAVRAS_POR_VOLTA - 4
    assert lista == animacao.palavras("geo", "etapa 6")


def test_html_traz_o_estado_real_escapado_e_respeita_menos_animacao():
    pedaco = animacao.html_espera("captura", "Etapa 3 de 11: <rota_rco>")
    assert "Etapa 3 de 11: &lt;rota_rco&gt;" in pedaco
    assert "prefers-reduced-motion" in pedaco
    assert 'role="status"' in pedaco
    assert pedaco.count("animation-delay") == animacao.PALAVRAS_POR_VOLTA
