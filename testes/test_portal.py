"""
Testes do portal da etapa 1 (bloco 1.3): armazém, ações e servidor local.
Casos inventados (o do test_envio). Nada aqui toca portal_dados/.
"""

from __future__ import annotations

import http.client
import json
import threading

import pytest

from contrato import caso as ct
from portal import armazem as arm
from portal import servidor
from portal.servico import EntradaInvalida, Servico
from testes.test_envio import OPERACAO, _montar

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
       b"\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


@pytest.fixture
def servico(tmp_path):
    return Servico(arm.Armazem(tmp_path))


@pytest.fixture
def aberto(servico):
    return servico.abrir_caso(ct.para_json(_montar()))["id"]


# ---- abrir ----

def test_abrir_caso_e_estado_inicial(servico, aberto):
    e = servico.estado(aberto)

    assert e["operacao"] == OPERACAO
    assert e["progresso"] == {"avaliados": 0, "total": 28}
    assert e["titulo"] == "Parecer técnico"
    assert [s["id"] for s in e["parecer"]][0] == "abertura"
    assert not e["pode_enviar"]
    ident = next(i for i in e["itens"] if i["id"] == "identificadores")
    assert ident["sugestao"]["situacao"] == "Conforme" and ident["situacao"] == ""
    car = next(c for c in e["campos"] if c["id"] == "car_contratacao")
    assert car["fonte"] == "DB2RCO · PRT_BEM_RLCD_MSG.NR_CAR" and car["situacao"] == "capturado"
    assert e["mensagens"][0]["data_hora"] == "18/02/2025 10:15"
    assert e["glebas"][0]["contratacao"]["percentual"] == 100.0


def test_mesma_operacao_e_avisada(servico, aberto):
    segunda = servico.abrir_caso(ct.para_json(_montar()))
    assert segunda["mesma_operacao"] == [aberto] and segunda["id"] != aberto


def test_arquivo_que_nao_e_caso_e_recusado(servico):
    with pytest.raises(EntradaInvalida, match="não é um caso válido"):
        servico.abrir_caso('{"qualquer": 1}')


def test_id_aleatorio_e_nao_sequencial(servico):
    ids = {servico.abrir_caso(ct.para_json(_montar()))["id"] for _ in range(3)}
    assert len(ids) == 3 and all(arm.ID_VALIDO.match(i) for i in ids)


# ---- checklist ----

def test_avaliar_item_e_gravado_no_disco(servico, aberto):
    servico.avaliar_item(aberto, "matricula", situacao="Pendente", explicacao="Pedida à agência.")
    e = Servico(servico.armazem).estado(aberto)  # relido do disco
    item = next(i for i in e["itens"] if i["id"] == "matricula")
    assert (item["situacao"], item["explicacao"], item["secao"]) == (
        "Pendente", "Pedida à agência.", "5. Pendências e diligências")
    assert e["historico"][-1]["o_que"] == "avaliou item"


def test_situacao_inventada_e_item_inexistente(servico, aberto):
    with pytest.raises(EntradaInvalida):
        servico.avaliar_item(aberto, "matricula", situacao="Talvez")
    with pytest.raises(EntradaInvalida):
        servico.avaliar_item(aberto, "nao_existe", situacao="Conforme")


def test_confirmar_automaticos_so_aceita_conforme_de_item_automatico(servico, aberto):
    e = servico.confirmar_sugestoes(aberto)
    por_id = {i["id"]: i for i in e["itens"]}
    assert por_id["identificadores"]["situacao"] == "Conforme"
    assert por_id["percentuais"]["situacao"] == ""  # sugestão era Pendente
    assert por_id["objeto_motivo"]["situacao"] == ""  # parcial: a pessoa decide


# ---- textos e entendimento ----

def test_escrever_texto_pronto_revisa(servico, aberto):
    e = servico.escrever_texto(aberto, "motivo_entendimento", "O CAR mudou depois.", pronto=True)
    assert e["textos"]["motivo_entendimento"]["revisado"] is True
    e = servico.escrever_texto(aberto, "motivo_entendimento", "Outra versão.")
    assert e["textos"]["motivo_entendimento"]["revisado"] is False


def test_texto_fixo_e_da_diretoria_nao_se_escrevem(servico, aberto):
    with pytest.raises(EntradaInvalida, match="fixo"):
        servico.escrever_texto(aberto, "ressalva", "outra")
    with pytest.raises(EntradaInvalida, match="Diretoria"):
        servico.escrever_texto(aberto, "manifestacao", "de acordo")


def test_entendimento_da_titulo_e_conclusao(servico, aberto):
    servico.marcar_correto(aberto, "conclusao")
    e = servico.escolher_entendimento(aberto, "inconclusivo")
    assert e["titulo"] == "Parecer técnico: inconclusivo"
    assert e["textos"]["conclusao"]["conteudo"].startswith("As evidências reunidas")
    assert e["textos"]["conclusao"]["revisado"] is False  # mudou a partida: revisar de novo
    with pytest.raises(EntradaInvalida):
        servico.escolher_entendimento(aberto, "talvez")


def test_voltar_ao_texto_de_partida(servico, aberto):
    servico.escrever_texto(aberto, "objeto", "Objeto adaptado.")
    e = servico.voltar_a_partida(aberto, "objeto")
    assert e["textos"]["objeto"]["conteudo"].startswith("Análise do pedido de reversão")
    assert e["textos"]["objeto"]["editado"] is False


# ---- dados do caso ----

def test_corrigir_dado_capturado_exige_motivo_e_guarda_original(servico, aberto):
    with pytest.raises(EntradaInvalida, match="motivo"):
        servico.corrigir_campo(aberto, "ref_bacen", "20990000002")

    e = servico.corrigir_campo(aberto, "ref_bacen", "20990000002", "Conferido no Sicor")
    ref = next(c for c in e["campos"] if c["id"] == "ref_bacen")
    assert (ref["valor"], ref["original"], ref["situacao"]) == ("20990000002", "20990000001", "corrigido")

    e = servico.corrigir_campo(aberto, "ref_bacen", "20990000003", "De novo")
    ref = next(c for c in e["campos"] if c["id"] == "ref_bacen")
    assert ref["original"] == "20990000001"  # o original é o capturado, não o da 1ª correção

    e = servico.restaurar_campo(aberto, "ref_bacen")
    ref = next(c for c in e["campos"] if c["id"] == "ref_bacen")
    assert (ref["valor"], ref["situacao"]) == ("20990000001", "capturado")


def test_informar_dado_manual_tira_a_trava(servico, aberto):
    antes = {t["texto"] for t in servico.estado(aberto)["travas"] if not t["ok"]}
    assert any("supervisão" in t for t in antes)
    e = servico.corrigir_campo(aberto, "desclassificacao_supervisao", "Não", "Requisição do Bacen")
    assert not any("supervisão" in t["texto"] for t in e["travas"] if not t["ok"])
    sup = next(c for c in e["campos"] if c["id"] == "desclassificacao_supervisao")
    assert sup["situacao"] == "manual"


# ---- imagens ----

def test_imagem_com_legenda_e_remocao(servico, aberto):
    with pytest.raises(EntradaInvalida, match="só imagens"):
        servico.incluir_figura(aberto, b"%PDF", "application/pdf")

    e = servico.incluir_figura(aberto, PNG, "image/png")
    arquivo = e["figuras"][0]["arquivo"]
    assert any(t["texto"] == "Imagens sem legenda: 1" for t in e["travas"])

    e = servico.incluir_figura(aberto, PNG, "image/png")  # mesma imagem: não duplica
    assert len(e["figuras"]) == 1

    e = servico.legendar_figura(aberto, arquivo, "Tela do SICAR em 21/12/2026")
    assert any(t["texto"] == "Figuras com legenda" for t in e["travas"])
    assert servico.armazem.caminho_da_figura(aberto, arquivo).read_bytes() == PNG

    assert servico.remover_figura(aberto, arquivo)["figuras"] == []


def test_armazem_recusa_id_e_arquivo_forjados(servico, aberto):
    with pytest.raises(arm.NaoEncontrada):
        servico.armazem.ler("../../etc")
    with pytest.raises(arm.NaoEncontrada):
        servico.armazem.caminho_da_figura(aberto, "../analise.json")


def test_lista(servico, aberto):
    servico.escolher_entendimento(aberto, "desfavoravel")
    (a,) = servico.listar()
    assert (a["operacao"], a["entendimento"], a["itens"], a["pode_enviar"]) == (
        OPERACAO, "Desfavorável à reversão", 28, False)


# ---- servidor ----

@pytest.fixture
def no_ar(servico):
    http = servidor.criar(servico, porta=0)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield http.server_address[1]
    http.shutdown()
    http.server_close()


def _pedir(porta, metodo, caminho, corpo=None, cabecalhos=None):
    c = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
    c.request(metodo, caminho, body=corpo, headers={"X-Portal": "1", **(cabecalhos or {})})
    r = c.getresponse()
    dados = r.read()
    c.close()
    return r.status, r.getheader("Content-Type", ""), dados


def test_servidor_pagina_e_estaticos(no_ar):
    status, tipo, corpo = _pedir(no_ar, "GET", "/")
    assert status == 200 and "text/html" in tipo and b"ANALISA Pareceres" in corpo
    assert _pedir(no_ar, "GET", "/estatico/portal.js")[0] == 200
    assert _pedir(no_ar, "GET", "/estatico/..%2Fservidor.py")[0] == 404


def test_servidor_fluxo_completo(no_ar):
    status, _, corpo = _pedir(no_ar, "POST", "/api/analises", ct.para_json(_montar()).encode("utf-8"))
    assert status == 201
    id_ = json.loads(corpo)["id"]

    status, _, corpo = _pedir(no_ar, "POST", f"/api/analises/{id_}/avaliar_item",
                              json.dumps({"item": "matricula", "situacao": "Conforme"}).encode())
    assert status == 200
    assert next(i for i in json.loads(corpo)["itens"] if i["id"] == "matricula")["situacao"] == "Conforme"

    status, _, corpo = _pedir(no_ar, "POST", f"/api/analises/{id_}/figuras", PNG, {"Content-Type": "image/png"})
    arquivo = json.loads(corpo)["figuras"][0]["arquivo"]
    status, tipo, corpo = _pedir(no_ar, "GET", f"/api/analises/{id_}/figuras/{arquivo}")
    assert status == 200 and tipo == "image/png" and corpo == PNG

    assert json.loads(_pedir(no_ar, "GET", "/api/analises")[2])[0]["id"] == id_


def test_servidor_erros(no_ar):
    status, _, corpo = _pedir(no_ar, "POST", "/api/analises", b'{"x": 1}')
    assert status == 422 and "não é um caso válido" in json.loads(corpo)["erro"]
    assert _pedir(no_ar, "GET", "/api/analises/0123456789abcdef")[0] == 404
    assert _pedir(no_ar, "POST", "/api/analises/0123456789abcdef/apagar_tudo", b"{}")[0] == 404


def test_servidor_recusa_gravacao_sem_cabecalho_e_host_estranho(no_ar):
    c = http.client.HTTPConnection("127.0.0.1", no_ar, timeout=10)
    c.request("POST", "/api/analises", body=b"{}")  # sem X-Portal
    assert c.getresponse().status == 403
    c.close()
    status, _, _ = _pedir(no_ar, "GET", "/", cabecalhos={"Host": "site-malicioso.example"})
    assert status == 403


# ---- mapas (bloco 1.4) ----

@pytest.fixture
def com_mapa(servico):
    from testes.test_envio import _com_geometria, _quadros
    return servico.abrir_caso(ct.para_json(_montar(_com_geometria(_quadros()))))["id"]


def test_mapa_tem_as_tres_figuras_com_origem_das_medidas(servico, com_mapa):
    m = servico.mapa(com_mapa)

    assert [f["id"] for f in m["figuras"]] == ["contratacao", "hoje", "novo"]
    contr = m["figuras"][0]
    assert [c["papel"] for c in contr["camadas"]] == ["gleba", "car_contratacao"]
    # em metros, perto da origem do plano local
    assert all(abs(x) < 5000 and abs(y) < 5000 for c in contr["camadas"] for a in c["aneis"] for x, y in a)
    origens = {m_["origem"] for m_ in contr["medidas"]}
    assert origens == {"Oracle, na captura", "aproximação plana no portal"}
    assert any("100,00% (10,00 de 10,00 ha)" in m_["valor"] for m_ in contr["medidas"])
    # a versão de hoje do CAR não veio com geometria: dito, não escondido
    assert any("não trouxe a geometria" in f for f in m["figuras"][1]["faltas"])
    assert any(f.startswith("CAR novo da defesa não informado. Ele é apontado no ANALISA")
               for f in m["figuras"][2]["faltas"])
    assert m["pranchas"] == {} and m["a_combinar"]


def test_caso_sem_geometria_nao_quebra_o_mapa(servico, aberto):
    m = servico.mapa(aberto)
    assert m["origem"] is None and all(not f["camadas"] for f in m["figuras"])
    assert all(f["faltas"] for f in m["figuras"])


def test_prancha_gravada_e_lida_de_novo(servico, com_mapa):
    servico.gravar_prancha(com_mapa, "contratacao", titulo="Na contratação", texto="A gleba estava dentro.",
                           marcacoes=[{"x": 10, "y": -20.456, "tipo": "ponto", "rotulo": "Sede"}],
                           ocultas=["car_contratacao:x"])
    outro = Servico(servico.armazem)  # relê do disco
    p = outro.mapa(com_mapa)["pranchas"]["contratacao"]
    assert p == {"titulo": "Na contratação", "texto": "A gleba estava dentro.",
                 "marcacoes": [{"x": 10.0, "y": -20.46, "tipo": "ponto", "rotulo": "Sede"}],
                 "ocultas": ["car_contratacao:x"]}


@pytest.mark.parametrize("argumentos, trecho", [
    ({"figura": "satelite"}, "não existe"),
    ({"figura": "hoje", "marcacoes": [{"x": "a", "y": 1}]}, "sem posição"),
    ({"figura": "hoje", "marcacoes": [{"x": 1e9, "y": 1}]}, "fora do mapa"),
    ({"figura": "hoje", "marcacoes": [{"x": 1, "y": 1, "tipo": "seta"}]}, "não existe"),
    ({"figura": "hoje", "marcacoes": [{"x": 1, "y": 1}] * 61}, "no máximo"),
    ({"figura": "hoje", "marcacoes": ["texto solto"]}, "sem formato"),
])
def test_prancha_recusa_o_que_nao_cabe(servico, com_mapa, argumentos, trecho):
    with pytest.raises(EntradaInvalida, match=trecho):
        servico.gravar_prancha(com_mapa, **argumentos)


def test_servidor_mapa_e_prancha(no_ar):
    from testes.test_envio import _com_geometria, _quadros
    corpo = ct.para_json(_montar(_com_geometria(_quadros()))).encode("utf-8")
    id_ = json.loads(_pedir(no_ar, "POST", "/api/analises", corpo)[2])["id"]

    status, _, dados = _pedir(no_ar, "GET", f"/api/analises/{id_}/mapa")
    assert status == 200 and len(json.loads(dados)["figuras"]) == 3
    status, _, dados = _pedir(no_ar, "POST", f"/api/analises/{id_}/gravar_prancha",
                              json.dumps({"figura": "hoje", "titulo": "T", "apagar": 1}).encode())
    assert status == 200 and json.loads(dados)["pranchas"]["hoje"]["titulo"] == "T"
    assert _pedir(no_ar, "GET", "/estatico/mapa.js")[0] == 200


def test_mapa_usa_a_versao_anterior_quando_a_data_cai_num_buraco(servico):
    from testes.test_envio import _com_geometria, _quadros
    import pandas as pd
    quadros = _com_geometria(_quadros())
    quadros["prova_car"] = quadros["prova_car"].assign(DT_FIM_VGC=pd.to_datetime(["2025-01-10", None]))
    id_ = servico.abrir_caso(ct.para_json(_montar(quadros)))["id"]
    contr = servico.mapa(id_)["figuras"][0]
    assert [c["papel"] for c in contr["camadas"]] == ["gleba", "car_contratacao"]
    assert any("desenhada a anterior mais próxima, de 01/01/2020 a 10/01/2025" in f for f in contr["faltas"])


# ---- distâncias desenhadas (bloco 1.7) ----

def _quadrado(x0, y0, lado):
    return (f"POLYGON(({x0} {y0}, {x0 + lado} {y0}, {x0 + lado} {y0 + lado}, "
            f"{x0} {y0 + lado}, {x0} {y0}))")


def test_mapa_liga_os_pontos_mais_proximos_e_os_centros():
    from portal import mapas
    car_a, car_b = "GO-1234567-" + "AB12" * 8, "GO-1234567-" + "CD34" * 8
    campo = lambda v: ct.Campo(v, ct.Fonte("x"))
    caso = ct.Caso(
        "1.1", "reversao_gleba_fora_car", ct.Captura("prova_gleba", "0.6.4", "2026-12-22T10:00:00"),
        campos={"data_emissao": campo("2025-02-18"), "car_novo": campo(car_b)},
        glebas=[ct.Gleba("1", "2", 1.0, geometria_wkt=_quadrado(-45.0, -12.0, 0.001))],
        cars=[
            ct.Car(car_a, "contratacao", [ct.VersaoCar("2020-01-01", "", "Ativo", 1.0, "1",
                                                          _quadrado(-44.99, -12.0, 0.002))]),
            ct.Car(car_b, "novo", [ct.VersaoCar("2026-01-01", "", "Ativo", 1.0, "2",
                                                   _quadrado(-44.98, -12.0, 0.002))]),
        ],
    )
    figuras = {f["id"]: f for f in mapas.para_tela(caso)["figuras"]}
    novo = figuras["novo"]
    # o CAR da contratação entra de fundo na figura do CAR novo
    assert {c["papel"] for c in novo["camadas"]} == {"gleba", "car_novo", "car_contratacao"}
    proximos = [l for l in novo["ligacoes"] if l["tipo"] == "proximos"]
    assert len(proximos) == 3   # gleba-novo, gleba-contratação, novo-contratação
    gleba_novo = next(l for l in proximos if l["de"].startswith("gleba") and "car_novo" in l["para"])
    # a gleba termina em -44.999 e o CAR novo começa em -44.98: ~2 km a leste, na mesma latitude
    assert gleba_novo["q"][0] - gleba_novo["p"][0] > 1900 and abs(gleba_novo["q"][1] - gleba_novo["p"][1]) < 1
    assert any(l["tipo"] == "centro" for l in novo["ligacoes"])
    assert any(m["rotulo"].startswith("Deslocamento do CAR novo") for m in novo["medidas"])
