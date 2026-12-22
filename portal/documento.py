"""
O parecer em Word (bloco 1.5), só com a biblioteca padrão.

A máquina do banco não tem python-docx nem docxtpl, e pacote novo só
chega por pendrive. Um .docx é um zip de XML: este módulo escreve esse
XML direto, com estilos próprios (título, seções, legenda), cabeçalho
com o logo e a classificação, e rodapé com "Minuta" e a página.

O conteúdo é o mesmo da folha na tela: vem do estado() do serviço, que
já traz o título pelo entendimento, os dados da operação, as seções na
ordem do modelo, as medidas e as figuras com legenda.

Nome de quem gerou não entra em lugar nenhum: as propriedades do
arquivo (docProps/core.xml) saem sem autor e sem "modificado por", e o
settings.xml pede ao Word que tire os dados pessoais ao salvar, para o
analista que abrir, editar e salvar não deixar o nome dele no arquivo.
"""

from __future__ import annotations

import re
import struct
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

LOGO = Path(__file__).resolve().parent / "estatico" / "logo_bb.png"

# Classificação da informação no cabeçalho, como nos pareceres da área.
CLASSIFICACAO = "#interna"
RODAPE = "Minuta, ainda sem validação da Diretoria."
DIRETORIA = "A Diretoria escreve na validação."

# Os dados da operação no alto da folha (os mesmos da tela).
DADOS_DA_FOLHA = (
    "numero_unico", "operacao", "dependencia", "ref_bacen", "data_emissao", "desclassificacao_data",
    "car_contratacao", "gleba_utilizada",
)
# As figuras entram no fim desta seção; sem ela, numa seção própria.
SECAO_DAS_FIGURAS = "geografica"
SECAO_DAS_MEDIDAS = "geografica"

AZUL = "262DA7"
CINZA = "5F5F5F"
LINHA = "D9DDE6"

# Página A4 retrato, margens dos pareceres da área (em twips: 1 cm = 567).
PAGINA = (11906, 16838)
MARGENS = {"top": 1417, "right": 849, "bottom": 1417, "left": 1701, "header": 709, "footer": 708}
LARGURA_UTIL = PAGINA[0] - MARGENS["left"] - MARGENS["right"]  # 9356 twips, 16,5 cm
EMU_POR_TWIP = 635
EMU_POR_PIXEL = 9525  # a 96 dpi
MAX_LARGURA_EMU = LARGURA_UTIL * EMU_POR_TWIP
MAX_ALTURA_EMU = 11500 * EMU_POR_TWIP  # cabe com a legenda numa página

# A prancha do mapa é A4 deitado (297 x 210): imagem bem mais larga que alta
# vai numa página deitada só dela, e não espremida na largura do retrato.
PAISAGEM = (PAGINA[1], PAGINA[0])
MARGENS_PAISAGEM = {"top": 1134, "right": 1134, "bottom": 1134, "left": 1134, "header": 567, "footer": 567}
RAZAO_PAISAGEM = 1.3
MAX_LARGURA_PAISAGEM_EMU = (PAISAGEM[0] - 2 * 1134) * EMU_POR_TWIP
MAX_ALTURA_PAISAGEM_EMU = 9000 * EMU_POR_TWIP  # cabe com a legenda e o cabeçalho
LOGO_EMU = 330000  # 0,92 cm

FALTA = re.compile(r"(\[falta:[^\]]*\])")
INVALIDO_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
}
XMLNS = " ".join(f'xmlns:{k}="{v}"' for k, v in NS.items())
CABECALHO_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
TIPO_IMAGEM = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif"}


class ImagemInvalida(ValueError):
    pass


@dataclass
class Imagem:
    conteudo: bytes
    extensao: str  # png, jpg, gif, webp
    legenda: str = ""


# ============================================================
# Textos que a tela e o Word dividem
# ============================================================

def numero(x) -> str:
    """2 casas, no formato brasileiro (1.234,56)."""
    if x is None:
        return ""
    return f"{float(x):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def medidas(glebas: list[dict]) -> list[str]:
    """A frase de cada gleba com cálculo, a mesma na tela e no Word."""
    frases = []
    for g in glebas:
        if not (g.get("contratacao") or g.get("hoje")):
            continue

        def quanto(m):
            if not m:
                return "área não calculada"
            return f"{numero(m['percentual'])}% ({numero(m['dentro_ha'])} ha)"

        frases.append(
            f"A gleba da utilização {g['utilizacao']}, com {numero(g['area_ha'])} ha, tinha "
            f"{quanto(g.get('contratacao'))} dentro do CAR na contratação. "
            f"Hoje tem {quanto(g.get('hoje'))}."
        )
    return frases


def nome_do_arquivo(operacao: str, extensao: str) -> str:
    """parecer_<operação>.docx, só com letras, números, ponto e hífen."""
    limpo = re.sub(r"[^0-9A-Za-z.-]+", "", operacao or "")[:40]
    return f"parecer_{limpo or 'sem_operacao'}.{extensao}"


# ============================================================
# Imagens
# ============================================================

def tamanho_em_pixels(conteudo: bytes, extensao: str) -> tuple[int, int]:
    """Largura e altura lidas do cabeçalho do arquivo (PNG, JPEG, GIF)."""
    if extensao == "png":
        if conteudo[:8] != b"\x89PNG\r\n\x1a\n" or conteudo[12:16] != b"IHDR":
            raise ImagemInvalida("PNG sem cabeçalho")
        return struct.unpack(">II", conteudo[16:24])
    if extensao == "gif":
        if conteudo[:4] != b"GIF8":
            raise ImagemInvalida("GIF sem cabeçalho")
        return struct.unpack("<HH", conteudo[6:10])
    if extensao in ("jpg", "jpeg"):
        i = 2
        if conteudo[:2] != b"\xff\xd8":
            raise ImagemInvalida("JPEG sem cabeçalho")
        while i + 9 < len(conteudo):
            if conteudo[i] != 0xFF:
                i += 1
                continue
            marca = conteudo[i + 1]
            if marca in (0xD8, 0x01) or 0xD0 <= marca <= 0xD7 or marca == 0xFF:
                i += 1 if marca == 0xFF else 2
                continue
            (tam,) = struct.unpack(">H", conteudo[i + 2:i + 4])
            if 0xC0 <= marca <= 0xCF and marca not in (0xC4, 0xC8, 0xCC):
                altura, largura = struct.unpack(">HH", conteudo[i + 5:i + 9])
                return largura, altura
            i += 2 + tam
        raise ImagemInvalida("JPEG sem tamanho")
    raise ImagemInvalida(f"formato {extensao} não entra no Word")


def deitada(largura_px: int, altura_px: int) -> bool:
    """A imagem pede página deitada (a prancha A4 do mapa)."""
    return altura_px > 0 and largura_px / altura_px >= RAZAO_PAISAGEM


def caber(largura_px: int, altura_px: int, paisagem: bool = False) -> tuple[int, int]:
    """Tamanho em EMU: o natural a 96 dpi, reduzido para caber na página."""
    if largura_px <= 0 or altura_px <= 0:
        raise ImagemInvalida("imagem sem tamanho")
    cx, cy = largura_px * EMU_POR_PIXEL, altura_px * EMU_POR_PIXEL
    if paisagem:
        fator = min(1.0, MAX_LARGURA_PAISAGEM_EMU / cx, MAX_ALTURA_PAISAGEM_EMU / cy)
    else:
        fator = min(1.0, MAX_LARGURA_EMU / cx, MAX_ALTURA_EMU / cy)
    return int(cx * fator), int(cy * fator)


def _secao_pr(paisagem: bool) -> str:
    """As propriedades de uma seção: A4 retrato ou deitado, com cabeçalho e rodapé."""
    (w, h), m = (PAISAGEM, MARGENS_PAISAGEM) if paisagem else (PAGINA, MARGENS)
    orientacao = ' w:orient="landscape"' if paisagem else ""
    n = "2" if paisagem else ""
    return (
        f'<w:sectPr><w:headerReference w:type="default" r:id="rIdCab{n}"/>'
        f'<w:footerReference w:type="default" r:id="rIdRod{n}"/>'
        f'<w:pgSz w:w="{w}" w:h="{h}"{orientacao}/>'
        f'<w:pgMar w:top="{m["top"]}" w:right="{m["right"]}" w:bottom="{m["bottom"]}" '
        f'w:left="{m["left"]}" w:header="{m["header"]}" w:footer="{m["footer"]}" w:gutter="0"/>'
        '<w:cols w:space="708"/><w:docGrid w:linePitch="360"/></w:sectPr>'
    )


def _em_secoes(blocos: list[tuple[str, bool]]) -> str:
    """
    O corpo com a quebra de seção onde a orientação muda. No Word a seção
    termina no parágrafo que leva o sectPr; a última vai no fim do body.
    """
    saida, atual = [], False
    for xml, paisagem in blocos:
        if paisagem != atual:
            saida.append(f"<w:p><w:pPr>{_secao_pr(atual)}</w:pPr></w:p>")
            atual = paisagem
        saida.append(xml)
    return "".join(saida) + _secao_pr(atual)


# ============================================================
# Pedaços de WordprocessingML
# ============================================================

def _limpo(texto: str) -> str:
    return escape(INVALIDO_XML.sub("", str(texto)))


def _run(texto: str, *, negrito=False, italico=False, cor="", tam=0, marca=False) -> str:
    props = ""
    if negrito:
        props += "<w:b/>"
    if italico:
        props += "<w:i/>"
    if cor:
        props += f'<w:color w:val="{cor}"/>'
    if tam:
        props += f'<w:sz w:val="{tam}"/><w:szCs w:val="{tam}"/>'
    if marca:
        props += '<w:highlight w:val="yellow"/>'
    partes = str(texto).split("\t")
    corpo = "<w:tab/>".join(f'<w:t xml:space="preserve">{_limpo(p)}</w:t>' for p in partes)
    return f"<w:r>{f'<w:rPr>{props}</w:rPr>' if props else ''}{corpo}</w:r>"


def _com_faltas(texto: str, **kw) -> str:
    """Os "[falta: ...]" saem marcados em amarelo: o dado não veio."""
    return "".join(
        _run(pedaco, **{**kw, "marca": True}) if FALTA.fullmatch(pedaco) else _run(pedaco, **kw)
        for pedaco in FALTA.split(texto) if pedaco
    )


def _p(runs: str, estilo: str = "", extra: str = "") -> str:
    ppr = (f'<w:pStyle w:val="{estilo}"/>' if estilo else "") + extra
    return f"<w:p>{f'<w:pPr>{ppr}</w:pPr>' if ppr else ''}{runs}</w:p>"


def _paragrafos(texto: str, estilo: str = "", prefixo: str = "") -> list[str]:
    """Uma linha do texto, um parágrafo; linha em branco não vira parágrafo vazio."""
    linhas = [l.rstrip() for l in str(texto).replace("\r\n", "\n").split("\n")]
    linhas = [l for l in linhas if l.strip()] or [""]
    saida = []
    for n, linha in enumerate(linhas):
        saida.append(_p((prefixo if n == 0 else "") + _com_faltas(linha), estilo))
    return saida


def _desenho(rid: str, cx: int, cy: int, id_: int, nome: str, descricao: str) -> str:
    return (
        f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
        f'<wp:docPr id="{id_}" name="{_limpo(nome)}" descr="{_limpo(descricao)}"/>'
        f'<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        f'<a:graphic><a:graphicData uri="{NS["pic"]}"><pic:pic>'
        f'<pic:nvPicPr><pic:cNvPr id="{id_}" name="{_limpo(nome)}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        f"</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
    )


def _tabela_dados(dados: list[dict]) -> str:
    """Rótulo e valor, dois pares por linha, como o quadro da tela."""
    rot, val = 1500, (LARGURA_UTIL - 2 * 1500) // 2
    larguras = [rot, val, rot, LARGURA_UTIL - 2 * rot - val]
    borda = f'w:val="single" w:sz="4" w:space="0" w:color="{LINHA}"'
    pr = (
        f'<w:tblPr><w:tblW w:w="{LARGURA_UTIL}" w:type="dxa"/>'
        f"<w:tblBorders><w:top {borda}/><w:bottom {borda}/><w:insideH {borda}/></w:tblBorders>"
        f'<w:tblLayout w:type="fixed"/>'
        f'<w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:left w:w="80" w:type="dxa"/>'
        f'<w:bottom w:w="40" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tblCellMar>'
        f'<w:tblLook w:val="0000"/></w:tblPr>'
    )
    grade = "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{l}"/>' for l in larguras) + "</w:tblGrid>"

    def celula(largura, conteudo, rotulo):
        sombra = '<w:shd w:val="clear" w:color="auto" w:fill="F2F4F8"/>' if rotulo else ""
        return (f'<w:tc><w:tcPr><w:tcW w:w="{largura}" w:type="dxa"/>{sombra}</w:tcPr>'
                f'{_p(conteudo, "Dado")}</w:tc>')

    linhas = []
    for i in range(0, len(dados), 2):
        par = dados[i:i + 2] + [None] * (2 - len(dados[i:i + 2]))
        celulas = []
        for n, d in enumerate(par):
            if d is None:
                celulas += [celula(larguras[2 * n], "", True), celula(larguras[2 * n + 1], "", False)]
                continue
            valor = (_run(d["valor"], negrito=True) if d["valor"]
                     else _run("não veio", marca=True))
            celulas += [celula(larguras[2 * n], _run(d["rotulo"], cor=CINZA), True),
                        celula(larguras[2 * n + 1], valor, False)]
        linhas.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + "".join(celulas) + "</w:tr>")
    return f"<w:tbl>{pr}{grade}{''.join(linhas)}</w:tbl>"


def _trecho(t: dict) -> list[str]:
    if t["tipo"] == "item":
        cabeca = t["titulo"] + (f" ({t['situacao']})" if t.get("situacao") else "") + ": "
        return _paragrafos(t["conteudo"], prefixo=_run(cabeca, negrito=True))
    if t.get("quem") == "diretoria":
        return [_p(_run(DIRETORIA, italico=True, cor=CINZA))]
    if not str(t.get("conteudo") or "").strip():
        return [_p(_run("[A preencher]", marca=True))]
    return _paragrafos(t["conteudo"])


# ============================================================
# As partes do pacote
# ============================================================

ESTILOS = f"""<w:styles {XMLNS}>
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" w:cs="Calibri"/>
<w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="pt-BR" w:eastAsia="pt-BR" w:bidi="ar-SA"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/><w:pPr><w:jc w:val="both"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:keepNext/><w:spacing w:after="40"/><w:jc w:val="left"/></w:pPr><w:rPr><w:b/><w:color w:val="{AZUL}"/><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Subtitle"><w:name w:val="Subtitle"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:keepNext/><w:spacing w:after="200"/><w:jc w:val="left"/></w:pPr><w:rPr><w:color w:val="{CINZA}"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:keepNext/><w:keepLines/><w:spacing w:before="280" w:after="100"/><w:jc w:val="left"/><w:outlineLvl w:val="0"/></w:pPr>
<w:rPr><w:b/><w:color w:val="{AZUL}"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Dado"><w:name w:val="Dado da operação"/><w:basedOn w:val="Normal"/><w:qFormat/>
<w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="left"/></w:pPr><w:rPr><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Figura"><w:name w:val="Figura"/><w:basedOn w:val="Normal"/><w:next w:val="Caption"/>
<w:pPr><w:keepNext/><w:spacing w:before="120" w:after="60"/><w:jc w:val="center"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Caption"><w:name w:val="caption"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:spacing w:after="200"/><w:jc w:val="center"/></w:pPr><w:rPr><w:i/><w:color w:val="{CINZA}"/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Header"><w:name w:val="header"/><w:basedOn w:val="Normal"/>
<w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="left"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Footer"><w:name w:val="footer"/><w:basedOn w:val="Normal"/>
<w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="left"/></w:pPr><w:rPr><w:color w:val="{CINZA}"/><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr></w:style>
<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:semiHidden/>
<w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/>
<w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>
</w:styles>"""

# removePersonalInformation: o Word tira autor e revisor ao salvar.
CONFIGURACOES = f"""<w:settings {XMLNS}>
<w:removePersonalInformation/><w:removeDateAndTime/>
<w:defaultTabStop w:val="708"/><w:hyphenationZone w:val="425"/>
<w:characterSpacingControl w:val="doNotCompress"/>
<w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat>
</w:settings>"""

def _cabecalho(largura: int) -> str:
    return (
        f"<w:hdr {XMLNS}>"
        f'<w:p><w:pPr><w:pStyle w:val="Header"/>'
        f'<w:pBdr><w:bottom w:val="single" w:sz="18" w:space="4" w:color="{AZUL}"/></w:pBdr>'
        f'<w:tabs><w:tab w:val="right" w:pos="{largura}"/></w:tabs></w:pPr>'
        + _desenho("rIdLogo", LOGO_EMU, LOGO_EMU, 1000, "Logo do Banco do Brasil", "Banco do Brasil")
        + _run("  Banco do Brasil", negrito=True, cor=AZUL, tam=22)
        + _run("\t" + CLASSIFICACAO, cor=CINZA, tam=18)
        + "</w:p></w:hdr>"
    )


def _rodape(largura: int) -> str:
    return (
        f"<w:ftr {XMLNS}>"
        f'<w:p><w:pPr><w:pStyle w:val="Footer"/>'
        f'<w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="{LINHA}"/></w:pBdr>'
        f'<w:tabs><w:tab w:val="right" w:pos="{largura}"/></w:tabs></w:pPr>'
        + _run(RODAPE + "\tPágina ")
        + '<w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
        + _run(" de ")
        + '<w:fldSimple w:instr=" NUMPAGES "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
        + "</w:p></w:ftr>"
    )


# Retrato (1) e deitada (2): o "#interna" e o número da página vão à margem direita de cada uma.
LARGURA_PAISAGEM = PAISAGEM[0] - MARGENS_PAISAGEM["left"] - MARGENS_PAISAGEM["right"]
CABECALHO, CABECALHO_PAISAGEM = _cabecalho(LARGURA_UTIL), _cabecalho(LARGURA_PAISAGEM)
RODAPE_XML, RODAPE_PAISAGEM = _rodape(LARGURA_UTIL), _rodape(LARGURA_PAISAGEM)


def _tipos(extensoes: set[str]) -> str:
    padroes = "".join(
        f'<Default Extension="{e}" ContentType="{TIPO_IMAGEM[e]}"/>' for e in sorted(extensoes)
    )
    base = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    return (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>' + padroes +
        f'<Override PartName="/word/document.xml" ContentType="{base}.document.main+xml"/>'
        f'<Override PartName="/word/styles.xml" ContentType="{base}.styles+xml"/>'
        f'<Override PartName="/word/settings.xml" ContentType="{base}.settings+xml"/>'
        f'<Override PartName="/word/header1.xml" ContentType="{base}.header+xml"/>'
        f'<Override PartName="/word/footer1.xml" ContentType="{base}.footer+xml"/>'
        f'<Override PartName="/word/header2.xml" ContentType="{base}.header+xml"/>'
        f'<Override PartName="/word/footer2.xml" ContentType="{base}.footer+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
        "</Types>"
    )


def _rels(itens: list[tuple[str, str, str]]) -> str:
    return (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(f'<Relationship Id="{i}" Type="{t}" Target="{alvo}"/>' for i, t, alvo in itens)
        + "</Relationships>"
    )


def _propriedades(titulo: str, agora: datetime) -> str:
    """Sem dc:creator nem cp:lastModifiedBy: o arquivo não diz quem o fez."""
    quando = agora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{_limpo(titulo)}</dc:title>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{quando}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{quando}</dcterms:modified>'
        "</cp:coreProperties>"
    )


APLICATIVO = (
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
    "<Application>ANALISA Pareceres</Application></Properties>"
)


# ============================================================
# O documento
# ============================================================

def parecer_docx(estado: dict, imagens: list[Imagem], agora: datetime | None = None) -> bytes:
    """
    O .docx do parecer. estado é o de Servico.estado(); imagens, as
    figuras da análise na ordem dela, já lidas do disco.
    """
    agora = agora or datetime.now(timezone.utc)
    corpo: list = [
        _p(_run(estado["titulo"]), "Title"),
        _p(_run(estado["modelo"]["nome"]), "Subtitle"),
        _tabela_dados(estado["folha"]["dados"]),
    ]

    relacoes = [
        ("rIdEstilos", f"{REL}/styles", "styles.xml"),
        ("rIdConfig", f"{REL}/settings", "settings.xml"),
        ("rIdCab", f"{REL}/header", "header1.xml"),
        ("rIdRod", f"{REL}/footer", "footer1.xml"),
        ("rIdCab2", f"{REL}/header", "header2.xml"),
        ("rIdRod2", f"{REL}/footer", "footer2.xml"),
    ]
    midia: dict[str, bytes] = {}

    def figuras() -> list:
        saida: list = []
        for n, img in enumerate(imagens, start=1):
            legenda = img.legenda.strip()
            extensao = "jpg" if img.extensao == "jpeg" else img.extensao
            try:
                tamanho = tamanho_em_pixels(img.conteudo, extensao)
                paisagem = deitada(*tamanho)
                cx, cy = caber(*tamanho, paisagem=paisagem)
            except ImagemInvalida as erro:
                saida.append(_p(_run(f"Figura {n}: {erro}. Inclua de novo como PNG ou JPEG.",
                                     marca=True), "Caption"))
                continue
            nome = f"figura{n}.{extensao}"
            midia[nome] = img.conteudo
            rid = f"rIdFig{n}"
            relacoes.append((rid, f"{REL}/image", f"media/{nome}"))
            desenho = _p(_desenho(rid, cx, cy, n, f"Figura {n}", legenda or f"Figura {n}"), "Figura")
            texto = _run(f"Figura {n}." + (f" {legenda}" if legenda else ""))
            if not legenda:
                texto += _run(" [sem legenda]", marca=True)
            saida.append((desenho + _p(texto, "Caption"), paisagem))
        return saida

    figuras_postas = False
    for secao in estado["parecer"]:
        corpo.append(_p(_run(secao["titulo"]), "Heading1"))
        if secao["id"] == SECAO_DAS_MEDIDAS:
            corpo += [_p(_run(f)) for f in estado["folha"]["medidas"]]
        for t in secao["trechos"]:
            corpo += _trecho(t)
        vazia = not secao["trechos"] and not (
            secao["id"] == SECAO_DAS_MEDIDAS and estado["folha"]["medidas"])
        if secao["id"] == SECAO_DAS_FIGURAS and imagens:
            corpo += figuras()
            figuras_postas = True
        elif vazia:
            texto = "Nenhuma pendência." if secao["id"] == "pendencias" else "Sem conteúdo."
            corpo.append(_p(_run(texto, italico=True, cor=CINZA)))
    if imagens and not figuras_postas:
        corpo.append(_p(_run("Figuras"), "Heading1"))
        corpo += figuras()

    blocos = [b if isinstance(b, tuple) else (b, False) for b in corpo]
    documento = f"<w:document {XMLNS}><w:body>{_em_secoes(blocos)}</w:body></w:document>"

    extensoes = {n.rsplit(".", 1)[1] for n in midia} | {"png"}
    partes = {
        "[Content_Types].xml": _tipos(extensoes),
        "_rels/.rels": _rels([
            ("rId1", f"{REL}/officeDocument", "word/document.xml"),
            ("rId2", "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties",
             "docProps/core.xml"),
            ("rId3", f"{REL}/extended-properties", "docProps/app.xml"),
        ]),
        "docProps/core.xml": _propriedades(estado["titulo"], agora),
        "docProps/app.xml": APLICATIVO,
        "word/document.xml": documento,
        "word/_rels/document.xml.rels": _rels(relacoes),
        "word/styles.xml": ESTILOS,
        "word/settings.xml": CONFIGURACOES,
        "word/header1.xml": CABECALHO,
        "word/_rels/header1.xml.rels": _rels([("rIdLogo", f"{REL}/image", "media/logo.png")]),
        "word/footer1.xml": RODAPE_XML,
        "word/header2.xml": CABECALHO_PAISAGEM,
        "word/_rels/header2.xml.rels": _rels([("rIdLogo", f"{REL}/image", "media/logo.png")]),
        "word/footer2.xml": RODAPE_PAISAGEM,
    }

    saida = BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        def gravar(nome: str, dados: bytes) -> None:
            info = zipfile.ZipInfo(nome, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, dados)

        for nome, xml in partes.items():
            gravar(nome, (CABECALHO_XML + xml).encode("utf-8"))
        gravar("word/media/logo.png", LOGO.read_bytes())
        for nome, dados in midia.items():
            gravar(f"word/media/{nome}", dados)
    return saida.getvalue()
