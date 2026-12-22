"""
A medição do caso real (bloco 1.6): quanto tempo o analista trabalhou em
cada tela, e um relatório sem dado de cliente para voltar por QR code.

O tempo vem de um sinal que a tela manda a cada 30 s, só quando a aba
está visível, com foco e o analista mexeu nela nos últimos 2 minutos.
Cada sinal aceito conta 30 s para a tela de onde veio. Dois sinais com
menos de 20 s entre si (duas abas abertas) contam uma vez. É tempo de
trabalho, não de relógio: o relógio sai do histórico (do caso aberto ao
primeiro Word).

O relatório leva contagens, rótulos do modelo, ids de campo e o tempo.
Não leva texto do parecer, nome, CPF nem o nome de quem trabalhou. As
anotações do analista vão, e o QR mascara número longo e CAR, como no
relatório da prova; o painel pede para não escrever nome de cliente.
"""

from __future__ import annotations

from datetime import datetime

PASSO = 30  # segundos por sinal, o intervalo da tela
INTERVALO_MINIMO = 20  # sinais mais próximos que isso contam uma vez
TELAS = {"analise": "Análise individual", "mapa": "Mapas", "parecer": "Parecer"}
MAX_ESTIMATIVA = 6000  # minutos, 100 horas
MAX_OBSERVACAO = 2000


def contar_sinal(medicao: dict, tela: str, agora: datetime) -> bool:
    """Soma um passo à tela. Falso se o sinal veio cedo demais."""
    ultimo = medicao.get("ultimo_sinal")
    if ultimo:
        try:
            if (agora - datetime.fromisoformat(ultimo)).total_seconds() < INTERVALO_MINIMO:
                return False
        except ValueError:
            pass
    telas = medicao.setdefault("telas", {})
    telas[tela] = int(telas.get(tela, 0)) + PASSO
    medicao["ultimo_sinal"] = agora.isoformat(timespec="seconds")
    medicao.setdefault("primeiro_sinal", medicao["ultimo_sinal"])
    return True


def ativo(medicao: dict) -> int:
    return sum(int(v) for v in medicao.get("telas", {}).values())


def tempo(segundos) -> str:
    """'45 s', '12 min', '1 h 05 min'."""
    if segundos is None:
        return "-"
    s = int(round(segundos))
    if s < 60:
        return f"{s} s"
    minutos = s // 60
    if minutos < 60:
        return f"{minutos} min"
    return f"{minutos // 60} h {minutos % 60:02d} min"


def _quando(texto: str):
    try:
        return datetime.fromisoformat(texto)
    except (TypeError, ValueError):
        return None


def relogio(historico: list[dict]) -> dict:
    """Do histórico: quando o caso abriu e quando saíram o primeiro Word e PDF."""
    def primeiro(o_que):
        return next((h["quando"] for h in historico if h.get("o_que") == o_que), "")

    marcos = {
        "aberto_em": primeiro("criou a análise"),
        "primeiro_word": primeiro("gerou o Word"),
        "primeiro_pdf": primeiro("gerou o PDF"),
    }
    inicio = _quando(marcos["aberto_em"])
    for chave in ("primeiro_word", "primeiro_pdf"):
        fim = _quando(marcos[chave])
        marcos[chave + "_depois_s"] = (fim - inicio).total_seconds() if inicio and fim else None
    marcos["words"] = sum(1 for h in historico if h.get("o_que") == "gerou o Word")
    marcos["pdfs"] = sum(1 for h in historico if h.get("o_que") == "gerou o PDF")
    marcos["pdf_falhas"] = [h.get("motivo", "") for h in historico if h.get("o_que") == "PDF não saiu"]
    marcos["conversores"] = sorted({h.get("conversor", "") for h in historico
                                    if h.get("o_que") == "gerou o PDF"} - {""})
    return marcos


def para_tela(medicao: dict, historico: list[dict]) -> dict:
    """O que o painel mostra."""
    telas = medicao.get("telas", {})
    return {
        "ativo_s": ativo(medicao),
        "ativo": tempo(ativo(medicao)),
        "telas": [{"tela": t, "rotulo": r, "tempo": tempo(telas.get(t, 0))} for t, r in TELAS.items()],
        "estimativa_min": medicao.get("estimativa_min"),
        "observacao": medicao.get("observacao", ""),
        "relogio": relogio(historico),
    }


def _hora(texto: str) -> str:
    q = _quando(texto)
    return q.strftime("%d/%m %H:%M") if q else "-"


def relatorio(est: dict, medicao: dict, historico: list[dict], versao_app: str,
              n_pranchas: int = 0) -> str:
    """
    O texto que volta por QR. est é o Servico.estado(); nada dele entra
    inteiro: só contagens, rótulos do modelo e ids de campo.
    """
    telas = medicao.get("telas", {})
    r = relogio(historico)
    linhas = [
        "CASO REAL (bloco 1.6)",
        f"ANALISA {versao_app} · modelo {est['modelo']['id']} {est['modelo']['versao']}",
        f"Operação: {est['operacao'] or '-'}",
        "",
        "TEMPO",
        f"  Trabalho no portal: {tempo(ativo(medicao))}",
    ]
    linhas += [f"    {rotulo}: {tempo(telas.get(t, 0))}" for t, rotulo in TELAS.items()]
    linhas.append(f"  Caso aberto: {_hora(r['aberto_em'])}")
    for chave, nome in (("primeiro_word", "Primeiro Word"), ("primeiro_pdf", "Primeiro PDF")):
        if r[chave]:
            linhas.append(f"  {nome}: {_hora(r[chave])}, {tempo(r[chave + '_depois_s'])} depois de aberto")
        else:
            linhas.append(f"  {nome}: ainda não")
    estimativa = medicao.get("estimativa_min")
    linhas.append("  Do jeito de hoje, pelo analista: "
                  + (tempo(int(estimativa) * 60) if estimativa not in (None, "") else "não informado"))

    itens = est["itens"]
    com = [i for i in itens if i.get("sugestao")]
    aceitas = sum(1 for i in com if i["situacao"] and i["situacao"] == i["sugestao"]["situacao"])
    mudadas = sum(1 for i in com if i["situacao"] and i["situacao"] != i["sugestao"]["situacao"])
    avaliados = sum(1 for i in itens if i["situacao"])
    pendentes = sum(1 for i in itens if i["situacao"] == "Pendente")
    entendimento = next((e["titulo"] for e in est["entendimentos"] if e["id"] == est["entendimento"]),
                        "não escolhido")
    linhas += [
        "",
        "PARECER",
        f"  Entendimento: {entendimento}",
        f"  Checklist: {len(itens)} itens, {avaliados} avaliados, {pendentes} pendentes",
        f"    com sugestão: {len(com)} ({aceitas} aceitas como vieram, {mudadas} mudadas, "
        f"{len(com) - aceitas - mudadas} sem avaliação)",
    ]
    if mudadas:
        linhas.append("    sugestões mudadas: " + ", ".join(
            f"{i['id']} ({i['sugestao']['situacao']} > {i['situacao']})"
            for i in com if i["situacao"] and i["situacao"] != i["sugestao"]["situacao"]))

    por_situacao: dict[str, list[str]] = {}
    for c in est["campos"]:
        por_situacao.setdefault(c["situacao"], []).append(c["id"])
    linhas.append(f"  Campos do caso: {len(est['campos'])}; " + ", ".join(
        f"{len(ids)} {situacao}" for situacao, ids in sorted(por_situacao.items())))
    for situacao in ("corrigido", "manual", "nao_veio"):
        if por_situacao.get(situacao):
            linhas.append(f"    {situacao}: {', '.join(por_situacao[situacao])}")
    linhas.append(f"  Pendências do caso: {len(est['pendencias'])}")

    textos = list(est["textos"].values())
    editaveis = [t for t in textos if t["quem"] in ("analista", "adaptavel")]
    linhas.append(
        f"  Textos: {len(textos)}; {sum(1 for t in editaveis if t['editado'])} escritos ou adaptados, "
        f"{sum(1 for t in editaveis if not t['editado'])} como no modelo")
    faltando = [t["id"] for t in textos if t["falta"]]
    if faltando:
        linhas.append(f"    faltando: {', '.join(faltando)}")

    figuras = est["figuras"]
    linhas.append(f"  Figuras: {len(figuras)} ({sum(1 for f in figuras if not f['legenda'].strip())} "
                  f"sem legenda); pranchas gravadas: {n_pranchas}")
    travas = est["travas"]
    linhas.append(f"  Antes de enviar: {sum(1 for t in travas if t['ok'])} de {len(travas)} ok")
    linhas += [f"    falta: {t['texto']}" for t in travas if not t["ok"]]

    linhas += [
        "",
        "ENTREGA",
        f"  Word: {r['words']} vez(es); PDF: {r['pdfs']} vez(es)"
        + (f", pelo {', '.join(r['conversores'])}" if r["conversores"] else ""),
    ]
    linhas += [f"  PDF não saiu: {m}" for m in r["pdf_falhas"]]

    linhas += ["", f"AVISOS DO CASO ({len(est['avisos'])})"] + [f"  {a}" for a in est["avisos"]]

    observacao = (medicao.get("observacao") or "").strip()
    linhas += ["", "ANOTAÇÕES DO ANALISTA", "  " + (observacao.replace("\n", "\n  ") or "nenhuma")]
    return "\n".join(linhas) + "\n"
