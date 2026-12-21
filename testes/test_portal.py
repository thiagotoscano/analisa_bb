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
