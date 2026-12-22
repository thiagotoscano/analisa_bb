"""
Testes do parecer em Word e PDF (bloco 1.5). Caso inventado (o do
test_envio); o PDF de verdade depende do Word e não roda aqui: a
conversão é trocada por uma falsa onde precisa.
"""

from __future__ import annotations

import http.client
import io
import json
import struct
import threading
import xml.etree.ElementTree as ET
import zipfile

import pytest

from contrato import caso as ct
from portal import armazem as arm
from portal import documento, pdf, servidor
from portal.servico import Servico
from testes.test_envio import _montar
from testes.test_portal import PNG

ANALISTA = "Fulana Analista Exemplo"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


@pytest.fixture
def servico(tmp_path, monkeypatch):
    # O nome de quem usa a máquina: não pode aparecer no arquivo.
    monkeypatch.setenv("USERNAME", ANALISTA)
    return Servico(arm.Armazem(tmp_path))


@pytest.fixture
def aberto(servico):
    return servico.abrir_caso(ct.para_json(_montar()))["id"]


def _partes(conteudo: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        return {n: z.read(n) for n in z.namelist()}


def _texto(xml: bytes) -> str:
    return "".join(t.text or "" for t in ET.fromstring(xml).iter(W + "t"))


# ---- o pacote ----

def test_docx_tem_as_partes_e_todo_xml_abre(servico, aberto):
    nome, conteudo = servico.documento(aberto)
    partes = _partes(conteudo)
    assert nome.startswith("parecer_") and nome.endswith(".docx")
    for parte in ("[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/styles.xml",
                  "word/settings.xml", "word/header1.xml", "word/footer1.xml",
                  "docProps/core.xml", "docProps/app.xml", "word/media/logo.png"):
        assert parte in partes
    for nome_parte, dados in partes.items():
        if nome_parte.endswith((".xml", ".rels")):
            ET.fromstring(dados)  # bem formado


def test_docx_sem_nome_de_quem_gerou_nem_nas_propriedades(servico, aberto):
    servico.escolher_entendimento(aberto, "favoravel")
    partes = _partes(servico.documento(aberto)[1])
    for dados in partes.values():
        assert ANALISTA.encode() not in dados
    core = partes["docProps/core.xml"].decode()
    assert "creator" not in core and "lastModifiedBy" not in core
    assert "Company" not in partes["docProps/app.xml"].decode()
    # e o Word tira os dados pessoais se o analista salvar depois
    assert b"removePersonalInformation" in partes["word/settings.xml"]
    # o histórico, que guarda quem fez, fica no portal
    assert servico.estado(aberto)["historico"][-1]["o_que"] == "gerou o Word"


def test_docx_traz_titulo_pelo_entendimento_dados_e_secoes(servico, aberto):
    servico.escolher_entendimento(aberto, "desfavoravel")
    est = servico.estado(aberto)
    texto = _texto(_partes(servico.documento(aberto)[1])["word/document.xml"])
    assert texto.startswith("Parecer técnico: desfavorável à reversão")
    for secao in est["parecer"]:
        assert secao["titulo"] in texto
    for dado in est["folha"]["dados"]:
        assert dado["rotulo"] in texto
    assert "A Diretoria escreve na validação." in texto
    rodape = _texto(_partes(servico.documento(aberto)[1])["word/footer1.xml"])
    assert "Minuta" in rodape


def test_docx_marca_o_que_falta_em_amarelo(servico, aberto):
    est = servico.estado(aberto)
    texto_id = next(t for t, x in est["textos"].items() if x["quem"] in ("analista", "adaptavel"))
    servico.escrever_texto(aberto, texto_id, "Valor: [falta: Data da emissão] conferido.")
    doc = ET.fromstring(_partes(servico.documento(aberto)[1])["word/document.xml"])
    marcados = ["".join(t.text for t in r.iter(W + "t")) for r in doc.iter(W + "r")
                if r.find(f"{W}rPr/{W}highlight") is not None]
    assert "[falta: Data da emissão]" in marcados


def test_docx_leva_as_figuras_com_legenda(servico, aberto):
    servico.incluir_figura(aberto, PNG, "image/png")
    arquivo = servico.estado(aberto)["figuras"][0]["arquivo"]
    servico.legendar_figura(aberto, arquivo, "Prancha na contratação")
    partes = _partes(servico.documento(aberto)[1])
    assert partes["word/media/figura1.png"] == PNG
    texto = _texto(partes["word/document.xml"])
    assert "Figura 1. Prancha na contratação" in texto
    assert b'Target="media/figura1.png"' in partes["word/_rels/document.xml.rels"]


def test_figura_webp_vira_aviso_e_o_documento_sai():
    est = {
        "titulo": "Parecer técnico", "modelo": {"nome": "Modelo"},
        "folha": {"dados": [], "medidas": []},
        "parecer": [{"id": "geografica", "titulo": "2. Análise geográfica", "trechos": []}],
    }
    partes = _partes(documento.parecer_docx(est, [documento.Imagem(b"RIFF....WEBP", "webp", "x")]))
    assert "Inclua de novo como PNG ou JPEG" in _texto(partes["word/document.xml"])
    assert not any(n.startswith("word/media/figura") for n in partes)


# ---- pedaços ----

def test_tamanho_das_imagens():
    assert documento.tamanho_em_pixels(PNG, "png") == (1, 1)
    gif = b"GIF89a" + struct.pack("<HH", 30, 20) + b"\x00" * 10
    assert documento.tamanho_em_pixels(gif, "gif") == (30, 20)
    jpeg = (b"\xff\xd8" + b"\xff\xe0" + struct.pack(">H", 4) + b"\x00\x00"
            + b"\xff\xc0" + struct.pack(">HBHH", 11, 8, 480, 640) + b"\x03" + b"\x00" * 9)
    assert documento.tamanho_em_pixels(jpeg, "jpg") == (640, 480)
    with pytest.raises(documento.ImagemInvalida):
        documento.tamanho_em_pixels(b"nada", "png")


def test_imagem_grande_cabe_na_pagina_e_pequena_fica_como_esta():
    cx, cy = documento.caber(2339, 1654)
    assert cx == documento.MAX_LARGURA_EMU
    assert abs(cx / cy - 2339 / 1654) < 0.001
    assert documento.caber(100, 50) == (100 * 9525, 50 * 9525)


def test_numero_medidas_e_nome_do_arquivo():
    assert documento.numero(1234.5) == "1.234,50"
    assert documento.numero(None) == ""
    frases = documento.medidas([
        {"utilizacao": "11", "area_ha": 10, "contratacao": {"percentual": 100, "dentro_ha": 10},
         "hoje": None},
        {"utilizacao": "12", "area_ha": 5, "contratacao": None, "hoje": None},
    ])
    assert frases == ["A gleba da utilização 11, com 10,00 ha, tinha 100,00% (10,00 ha) dentro do "
                      "CAR na contratação. Hoje tem área não calculada."]
    assert documento.nome_do_arquivo("2099/00 1", "docx") == "parecer_2099001.docx"
    assert documento.nome_do_arquivo("", "pdf") == "parecer_sem_operacao.pdf"


def test_estado_traz_a_folha_que_a_tela_e_o_word_dividem(servico, aberto):
    folha = servico.estado(aberto)["folha"]
    assert [d["id"] for d in folha["dados"]] == [
        d for d in documento.DADOS_DA_FOLHA if d in {c["id"] for c in servico.estado(aberto)["campos"]}]
    assert all(isinstance(m, str) for m in folha["medidas"])


# ---- PDF ----

def test_pdf_sem_conversor_avisa(monkeypatch):
    monkeypatch.setattr(pdf, "conversor", lambda: "")
    with pytest.raises(pdf.SemConversor):
        pdf.converter(b"docx")


def test_pdf_motivo_do_erro_do_powershell():
    clixml = ('#< CLIXML\r\n<Objs><S S="Error">O arquivo est&#225; corrompido._x000D__x000A_</S>'
              '<S S="Error">At line:5_x000D__x000A_</S></Objs>')
    assert pdf._motivo(clixml) == "O arquivo está corrompido."
    assert pdf._motivo("linha simples\noutra") == "linha simples"


def test_pdf_comando_do_word_vai_codificado_e_com_aspas_escapadas(tmp_path):
    import base64

    entrada = tmp_path / "d'oc.docx"
    comando = pdf._comando_word(entrada, tmp_path / "s.pdf", tmp_path / "w.pid")
    assert comando[:4] == ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand"]
    script = base64.b64decode(comando[4]).decode("utf-16-le")
    assert str(entrada).replace("'", "''") in script
    assert "$false, $true, 1" in script  # IncludeDocProps desligado: PDF sem autor


def test_servico_pdf_converte_o_mesmo_docx(servico, aberto, monkeypatch):
    recebido = {}

    def falso(docx):
        recebido["docx"] = docx
        return b"%PDF-1.7 falso"

    monkeypatch.setattr(pdf, "converter", falso)
    monkeypatch.setattr(pdf, "conversor", lambda: "word")
    nome, conteudo = servico.pdf(aberto)
    assert nome.endswith(".pdf") and conteudo.startswith(b"%PDF")
    assert "word/document.xml" in _partes(recebido["docx"])
    assert servico.estado(aberto)["historico"][-1]["o_que"] == "gerou o PDF"


# ---- servidor ----

@pytest.fixture
def no_ar(servico):
    http = servidor.criar(servico, porta=0)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield http.server_address[1]
    http.shutdown()
    http.server_close()


def _post(porta, caminho, portal=True):
    c = http.client.HTTPConnection("127.0.0.1", porta, timeout=20)
    c.request("POST", caminho, body=b"", headers={"X-Portal": "1"} if portal else {})
    r = c.getresponse()
    resposta = (r.status, r.getheader("Content-Type", ""), r.getheader("Content-Disposition", ""), r.read())
    c.close()
    return resposta


def test_servidor_baixa_word_e_pdf(no_ar, aberto, monkeypatch):
    status, tipo, disposicao, corpo = _post(no_ar, f"/api/analises/{aberto}/documento/docx")
    assert status == 200 and "wordprocessingml" in tipo
    assert disposicao.startswith('attachment; filename="parecer_') and corpo[:2] == b"PK"

    monkeypatch.setattr(pdf, "converter", lambda docx: (_ for _ in ()).throw(pdf.SemConversor("sem Word")))
    status, _, _, corpo = _post(no_ar, f"/api/analises/{aberto}/documento/pdf")
    assert status == 503 and json.loads(corpo)["erro"] == "sem Word"

    monkeypatch.setattr(pdf, "converter", lambda docx: (_ for _ in ()).throw(pdf.FalhaNaConversao("travou")))
    status, _, _, corpo = _post(no_ar, f"/api/analises/{aberto}/documento/pdf")
    assert status == 502 and "travou" in json.loads(corpo)["erro"]


def test_servidor_documento_so_com_cabecalho_do_portal(no_ar, aberto):
    assert _post(no_ar, f"/api/analises/{aberto}/documento/docx", portal=False)[0] == 403
    assert _post(no_ar, f"/api/analises/{aberto}/documento/odt")[0] == 404


# ---- prancha deitada (bloco 1.7) ----

def _png_de(largura, altura):
    import zlib
    linha = b"\x00" + b"\xff\xff\xff" * largura
    dados = zlib.compress(linha * altura)
    pedaco = lambda tipo, d: struct.pack(">I", len(d)) + tipo + d + struct.pack(">I", zlib.crc32(tipo + d))
    return (b"\x89PNG\r\n\x1a\n" + pedaco(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0))
            + pedaco(b"IDAT", dados) + pedaco(b"IEND", b""))


def test_prancha_deitada_vai_numa_pagina_deitada():
    est = {
        "titulo": "Parecer técnico", "modelo": {"nome": "Modelo"},
        "folha": {"dados": [], "medidas": []},
        "parecer": [{"id": "geografica", "titulo": "2. Análise geográfica", "trechos": []},
                    {"id": "conclusao", "titulo": "3. Conclusão", "trechos": []}],
    }
    imagens = [documento.Imagem(_png_de(2339, 1654), "png", "Prancha"),
               documento.Imagem(_png_de(400, 600), "png", "Recorte")]
    xml = _partes(documento.parecer_docx(est, imagens))["word/document.xml"]
    corpo = ET.fromstring(xml).find(W + "body")
    secoes = [s for s in corpo.iter(W + "sectPr")]
    orient = [s.find(W + "pgSz").get(W + "orient") for s in secoes]
    # retrato até a prancha, deitada só para ela, retrato de novo para o recorte e a conclusão
    assert orient == [None, "landscape", None]
    larg = int(secoes[1].find(W + "pgSz").get(W + "w"))
    assert larg > int(secoes[0].find(W + "pgSz").get(W + "w"))
    assert corpo[-1].tag == W + "sectPr"


def test_deitada_e_caber_na_paisagem():
    assert documento.deitada(297, 210) and not documento.deitada(400, 600)
    retrato = documento.caber(2339, 1654)
    deitado = documento.caber(2339, 1654, paisagem=True)
    assert deitado[0] > retrato[0] * 1.3
