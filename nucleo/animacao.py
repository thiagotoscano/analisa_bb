"""
A animacao das esperas longas: um asterisco girando e palavras que trocam
sozinhas ("Garimpando...", "Sobrepondo...", "Matutando...").

Tudo roda no navegador, so com CSS. Enquanto o SAS responde, o Python
fica parado esperando e nao redesenha nada; uma animacao feita no Python
congelaria justamente na espera longa, que e quando ela serve.

A palavra e brincadeira, o estado e real: embaixo dela vai sempre o que
esta acontecendo de fato (etapa, tabela). A palavra nunca esconde erro.

Quem pediu menos animacao no Windows ve as palavras trocarem sem
movimento e o asterisco parado.
"""

from __future__ import annotations

import html
import random

FASES: dict[str, tuple[str, ...]] = {
    "conexao": (
        "Conectando", "Autenticando", "Abrindo a porteira", "Chamando o SAS",
        "Acordando o servidor", "Pedindo licença", "Batendo na porta do DB2",
        "Afinando a conexão", "Sincronizando", "Aquecendo os motores",
    ),
    "captura": (
        "Capturando", "Consultando", "Buscando", "Garimpando", "Peneirando",
        "Filtrando", "Minerando", "Escavando", "Desenterrando", "Rastreando",
        "Varrendo", "Puxando os dados", "Colhendo", "Debulhando", "Ensacando",
    ),
    "geo": (
        "Georreferenciando", "Mapeando", "Cartografando", "Sobrepondo", "Recortando",
        "Interseccionando", "Poligonizando", "Vetorizando", "Projetando", "Triangulando",
        "Delimitando", "Demarcando", "Contornando glebas", "Medindo hectares",
        "Calculando áreas", "Orientando o norte", "Escalonando", "Localizando",
        "Sobrevoando", "Fotointerpretando",
    ),
    "campo": (
        "Lavrando", "Arando", "Semeando", "Adubando", "Irrigando", "Cultivando",
        "Germinando", "Brotando", "Florescendo", "Pastoreando", "Aboiando",
        "Tropeando", "Laçando", "Ruminando", "Rodando o trator",
    ),
    "analise": (
        "Pensando", "Analisando", "Matutando", "Ponderando", "Deliberando",
        "Refletindo", "Raciocinando", "Deduzindo", "Inferindo", "Investigando",
        "Averiguando", "Apurando", "Destrinchando", "Decifrando", "Desvendando",
        "Esmiuçando", "Escrutinando", "Examinando", "Conferindo", "Comparando",
    ),
    "elaboracao": (
        "Confabulando", "Maquinando", "Elucubrando", "Cogitando", "Engendrando",
        "Arquitetando", "Orquestrando", "Tramando", "Tecendo", "Costurando",
        "Alinhavando", "Compilando",
    ),
    "fechamento": (
        "Produzindo", "Trabalhando", "Redigindo", "Lapidando", "Polindo",
        "Carimbando", "Consolidando", "Quase lá",
    ),
}

# Fases de verdade, ligadas ao que acontece. As outras sao tempero.
TEMPERO = ("campo", "analise", "elaboracao")

# Pistas no nome ou na descricao de uma etapa de modelo.
PISTAS_GEO = (
    "car", "gleba", "sobrep", "oracle", "geo", "mapa", "utzo", "obj", "poligono",
    "area", "área", "sicar", "sigro",
)

SEGUNDOS_POR_PALAVRA = 2.2
PALAVRAS_POR_VOLTA = 12


def fase_da_etapa(*textos: str) -> str:
    """captura ou geo, pelo nome e pela descricao da etapa."""
    junto = " ".join(t for t in textos if t).lower()
    return "geo" if any(p in junto for p in PISTAS_GEO) else "captura"


def palavras(fase: str, semente: str = "") -> list[str]:
    """
    As palavras de uma volta: a maior parte da fase, com tempero.

    A semente deixa a ordem fixa para o mesmo texto (etapa), para a tela
    nao embaralhar de novo a cada redesenho, e varia de uma etapa a outra.
    """
    sorteio = random.Random(f"{fase}|{semente}")
    proprias = list(FASES.get(fase, FASES["captura"]))
    sorteio.shuffle(proprias)

    tempero = [p for f in TEMPERO if f != fase for p in FASES[f]]
    sorteio.shuffle(tempero)

    n_proprias = min(len(proprias), PALAVRAS_POR_VOLTA - 4)
    escolha = proprias[:n_proprias] + tempero[:PALAVRAS_POR_VOLTA - n_proprias]
    sorteio.shuffle(escolha)
    return escolha


def html_espera(fase: str, estado: str = "", semente: str = "") -> str:
    """
    O bloco HTML/CSS da espera. `estado` e o texto real (etapa, tabela),
    mostrado sempre, embaixo da palavra.
    """
    lista = palavras(fase, semente or estado)
    n = len(lista)
    volta = n * SEGUNDOS_POR_PALAVRA
    # Cada palavra fica visivel na sua fatia da volta, com uma pequena
    # entrada e saida. As porcentagens dependem de quantas palavras ha.
    fatia = 100 / n
    entrada = min(fatia * 0.15, 2.0)

    spans = "".join(
        f'<span style="animation-delay:{i * SEGUNDOS_POR_PALAVRA:.2f}s">'
        f"{html.escape(p)}…</span>"
        for i, p in enumerate(lista)
    )

    return f"""
<div class="anl-espera" role="status" aria-live="polite">
  <style>
    .anl-espera {{ display:flex; align-items:center; gap:14px; padding:10px 4px; }}
    .anl-asterisco {{ font-size:1.9rem; line-height:1; color:#262DA7;
      animation: anl-gira 2.4s linear infinite, anl-cor 4.8s ease-in-out infinite; }}
    .anl-palavras {{ position:relative; height:1.6em; min-width:18em; font-size:1.15rem;
      font-weight:600; }}
    .anl-palavras span {{ position:absolute; left:0; top:0; opacity:0; white-space:nowrap;
      animation: anl-troca {volta:.2f}s infinite; }}
    .anl-estado {{ font-size:.85rem; opacity:.75; margin-top:2px; }}
    @keyframes anl-gira {{ to {{ transform: rotate(360deg); }} }}
    @keyframes anl-cor {{ 0%,100% {{ color:#262DA7; }} 50% {{ color:#C9A800; }} }}
    @keyframes anl-troca {{
      0% {{ opacity:0; transform:translateY(.35em); }}
      {entrada:.3f}% {{ opacity:1; transform:none; }}
      {fatia - entrada:.3f}% {{ opacity:1; transform:none; }}
      {fatia:.3f}% {{ opacity:0; transform:translateY(-.35em); }}
      100% {{ opacity:0; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .anl-asterisco {{ animation:none; }}
      .anl-palavras span {{ animation-timing-function: steps(1, end); transform:none; }}
    }}
  </style>
  <span class="anl-asterisco" aria-hidden="true">✻</span>
  <div>
    <div class="anl-palavras">{spans}</div>
    <div class="anl-estado">{html.escape(estado)}</div>
  </div>
</div>
"""
