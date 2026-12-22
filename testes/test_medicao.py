"""
Testes do bloco 1.6: medição do caso real no portal e a prova que acha o
CAR pela operação. Caso inventado (o do test_envio).
"""

from __future__ import annotations

import http.client
import json
import re
import threading
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from contrato import caso as ct
from diagnostico.prova_gleba import mascarar
from nucleo import modelo as mod
from portal import armazem as arm
from portal import medicao, pdf, servidor
from portal.servico import EntradaInvalida, Servico
from testes.test_envio import OPERACAO, _montar

ANALISTA = "Fulana Analista Exemplo"
RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def servico(tmp_path, monkeypatch):
    monkeypatch.setenv("USERNAME", ANALISTA)
    return Servico(arm.Armazem(tmp_path))


@pytest.fixture
def aberto(servico):
    return servico.abrir_caso(ct.para_json(_montar()))["id"]


# ---- contagem ----

def test_sinal_soma_por_tela_e_ignora_o_que_chega_cedo():
    m = {}
    t0 = datetime(2026, 12, 22, 10, 0, 0)
    assert medicao.contar_sinal(m, "analise", t0)
    assert not medicao.contar_sinal(m, "analise", t0 + timedelta(seconds=10))  # outra aba
    assert medicao.contar_sinal(m, "analise", t0 + timedelta(seconds=30))
    assert medicao.contar_sinal(m, "parecer", t0 + timedelta(seconds=60))
    assert m["telas"] == {"analise": 60, "parecer": 30}
    assert medicao.ativo(m) == 90


@pytest.mark.parametrize("segundos,texto", [
    (None, "-"), (45, "45 s"), (60, "1 min"), (12 * 60 + 59, "12 min"), (3900, "1 h 05 min"),
])
def test_tempo(segundos, texto):
    assert medicao.tempo(segundos) == texto


def test_relogio_pelo_historico():
    h = [
        {"quando": "2026-12-22T10:00:00", "o_que": "criou a análise"},
        {"quando": "2026-12-22T10:40:00", "o_que": "PDF não saiu", "motivo": "sem Word"},
        {"quando": "2026-12-22T11:05:00", "o_que": "gerou o Word"},
        {"quando": "2026-12-22T11:06:00", "o_que": "gerou o Word"},
        {"quando": "2026-12-22T11:07:00", "o_que": "gerou o PDF", "conversor": "word"},
    ]
    r = medicao.relogio(h)
    assert r["primeiro_word_depois_s"] == 65 * 60
    assert r["words"] == 2 and r["pdfs"] == 1
    assert r["pdf_falhas"] == ["sem Word"] and r["conversores"] == ["word"]


# ---- serviço ----

def test_servico_sinal_e_painel(servico, aberto):
    assert servico.sinal(aberto, "analise")["contou"]
    assert not servico.sinal(aberto, "analise")["contou"]  # menos de 20 s depois
    m = servico.estado(aberto)["medicao"]
    assert m["ativo_s"] == medicao.PASSO
    assert [t["tela"] for t in m["telas"]] == ["analise", "mapa", "parecer"]
    assert m["relogio"]["aberto_em"]
    with pytest.raises(EntradaInvalida):
        servico.sinal(aberto, "lista")


def test_anotar_medicao_confere_a_entrada(servico, aberto):
    m = servico.anotar_medicao(aberto, estimativa_min="180", observacao="Faltou a matrícula.")["medicao"]
    assert m["estimativa_min"] == 180 and m["observacao"] == "Faltou a matrícula."
    assert servico.anotar_medicao(aberto, estimativa_min="")["medicao"]["estimativa_min"] is None
    for ruim in ("três horas", "0", "999999"):
        with pytest.raises(EntradaInvalida):
            servico.anotar_medicao(aberto, estimativa_min=ruim)
    with pytest.raises(EntradaInvalida):
        servico.anotar_medicao(aberto, observacao="x" * (medicao.MAX_OBSERVACAO + 1))


def test_pdf_que_nao_sai_fica_no_historico(servico, aberto, monkeypatch):
    def falha(docx):
        raise pdf.SemConversor("sem Word nem LibreOffice nesta máquina")

    monkeypatch.setattr(pdf, "converter", falha)
    with pytest.raises(pdf.SemConversor):
        servico.pdf(aberto)
    assert servico.estado(aberto)["medicao"]["relogio"]["pdf_falhas"] == [
        "sem Word nem LibreOffice nesta máquina"]


# ---- relatório ----

def test_relatorio_traz_tempo_e_contagens_sem_dado_de_cliente(servico, aberto):
    est = servico.estado(aberto)
    texto_id = next(t for t, x in est["textos"].items() if x["quem"] in ("analista", "adaptavel"))
    servico.escrever_texto(aberto, texto_id, "TEXTO SIGILOSO DO PARECER")
    servico.escolher_entendimento(aberto, "desfavoravel")
    servico.sinal(aberto, "parecer")
    servico.anotar_medicao(aberto, estimativa_min="120", observacao="Ajudou o mapa.")
    servico.documento(aberto)

    texto = servico.relatorio_caso_real(aberto)
    assert "Trabalho no portal: 30 s" in texto
    assert "Primeiro Word:" in texto and "ainda não" in texto  # o PDF não saiu
    assert "Do jeito de hoje, pelo analista: 2 h 00 min" in texto
    assert "Entendimento: Desfavorável à reversão" in texto
    assert "Ajudou o mapa." in texto
    assert "TEXTO SIGILOSO" not in texto
    assert ANALISTA not in texto
    # o QR mascara o número da operação
    assert OPERACAO not in mascarar(texto) and OPERACAO[-4:] in mascarar(texto)


# ---- servidor ----

@pytest.fixture
def no_ar(servico):
    http = servidor.criar(servico, porta=0)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield http.server_address[1]
    http.shutdown()
    http.server_close()


def _pedir(porta, metodo, caminho, corpo=None, portal=True):
    c = http.client.HTTPConnection("127.0.0.1", porta, timeout=20)
    c.request(metodo, caminho, body=corpo, headers={"X-Portal": "1"} if portal else {})
    r = c.getresponse()
    resposta = (r.status, dict(r.getheaders()), r.read())
    c.close()
    return resposta


def test_servidor_sinal_e_relatorio(no_ar, aberto):
    status, _, corpo = _pedir(no_ar, "POST", f"/api/analises/{aberto}/sinal", b'{"tela": "mapa"}')
    assert status == 200 and json.loads(corpo)["contou"]
    assert _pedir(no_ar, "POST", f"/api/analises/{aberto}/sinal", b'{"tela": "x"}')[0] == 422
    assert _pedir(no_ar, "POST", f"/api/analises/{aberto}/sinal", b'{"tela": "mapa"}', portal=False)[0] == 403

    status, cab, corpo = _pedir(no_ar, "GET", f"/api/analises/{aberto}/relatorio")
    assert status == 200 and "text/html" in cab["Content-Type"]
    assert "script-src" not in cab["Content-Security-Policy"]  # página sem script
    pagina = corpo.decode("utf-8")
    assert "Caso real" in pagina and OPERACAO not in pagina


# ---- prova 0.6.3: o CAR vem da operação ----

def test_prova_busca_mensagens_antes_das_versoes_do_car():
    m = mod.carregar(RAIZ / "modelos" / "prova_gleba")
    ordem = [e.id for e in mod.ordenar(m.etapas)]
    assert ordem.index("mensagens") < ordem.index("car_versoes") < ordem.index("geometrias")


def test_etapa_5_junta_car_digitado_da_operacao_e_das_mensagens():
    sas = (RAIZ / "modelos" / "prova_gleba" / "05_car_versoes.sas").read_text(encoding="utf-8")
    for fonte in ("work.p_cars", "work.prova_prt_bem", "work.prova_prt_cod"):
        assert re.search(rf"%prova_tem_coluna\({re.escape(fonte)},", sas)
    # todo código é normalizado e conferido pelo formato antes do Oracle
    assert "[A-Z]{2}[0-9]{7}[A-F0-9]{32}" in sas
