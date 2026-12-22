"""
As ações das telas de análise e de parecer (bloco 1.3).

Cada ação lê a análise, muda uma coisa, grava, anota no histórico e
devolve o estado inteiro (estado()), já com sugestões, travas e o parecer
montado. A tela só desenha o que recebe: nenhuma regra mora no JavaScript.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from contrato import caso as ct
from nucleo import dominios
from portal import documento, mapas, medicao, motor, pdf
from portal.armazem import Armazem, EntradaInvalida, NaoEncontrada  # noqa: F401

ROTULO_SITUACAO_CAMPO = {
    "capturado": "Capturado",
    "calculado": "Calculado",
    "manual": "Informado pelo analista",
    "nao_veio": "Não veio",
    "corrigido": "Corrigido",
}
ROTULO_PREENCHIMENTO = {
    "automatico": "Automático",
    "parcial": "Parcial",
    "analista": "Analista",
    "falta_consulta": "Falta a consulta",
}
ROTULO_QUEM = {
    "analista": "Analista escreve",
    "adaptavel": "Texto do modelo, adaptável",
    "fixo": "Texto do modelo, fixo",
    "diretoria": "Diretoria escreve",
}


# O que vai no topo da análise, nesta ordem.
IDENTIFICACAO = ("dependencia", "numero_unico", "operacao", "ref_bacen")

# Limites da prancha: o que a tela grava cabe nisto.
MAX_MARCACOES = 60
MAX_TITULO, MAX_TEXTO, MAX_ROTULO = 200, 3000, 120


class Servico:
    def __init__(self, armazem: Optional[Armazem] = None, modelos: Optional[dict] = None):
        self.armazem = armazem or Armazem()
        self._modelos = modelos or {}
        # As figuras so mudam com o caso; a distancia e cara para CAR grande.
        self._mapas: dict[tuple[str, str], dict] = {}

    # ---- modelo e vista ----
    def modelo(self, id_: str) -> motor.ModeloAnalise:
        if id_ not in self._modelos:
            self._modelos[id_] = motor.carregar(id_)
        return self._modelos[id_]

    def _abrir(self, id_: str):
        registro = self.armazem.ler(id_)
        modelo = self.modelo(registro.modelo_id)
        return registro, modelo, modelo.na_versao(registro.analise.modelo_versao)

    # ---- lista e abertura ----
    def listar(self) -> list[dict]:
        resultado = []
        for r in self.armazem.listar():
            modelo = self.modelo(r.modelo_id)
            vista = modelo.na_versao(r.analise.modelo_versao)
            avaliados = sum(1 for i in vista.itens if r.analise.itens.get(i.id, motor.AvaliacaoItem()).situacao)
            entendimento = vista.entendimento(r.analise.entendimento)
            resultado.append({
                "id": r.id,
                "operacao": _valor(r.analise.caso, "numero_unico"),
                "operacao_sisbb": _valor(r.analise.caso, "operacao"),
                "dependencia": _valor(r.analise.caso, "dependencia"),
                "modelo": modelo.nome,
                "versao": r.analise.modelo_versao,
                "entendimento": entendimento.titulo if entendimento else "",
                "avaliados": avaliados,
                "itens": len(vista.itens),
                "pode_enviar": motor.pode_enviar(vista, r.analise),
                "atualizada_em": r.atualizada_em,
            })
        return resultado

    def abrir_caso(self, texto: str) -> dict:
        """Recebe o JSON do ANALISA. Devolve o id e as análises da mesma operação."""
        try:
            caso = ct.de_json(texto)
        except ct.ContratoInvalido as erro:
            raise EntradaInvalida(f"o arquivo não é um caso válido: {erro}") from erro
        try:
            modelo = self.modelo(caso.modelo_analise)
        except motor.ModeloInvalido as erro:
            raise EntradaInvalida(f"modelo '{caso.modelo_analise}': {erro}") from erro
        try:
            analise = motor.iniciar(modelo, caso)
        except motor.AnaliseInvalida as erro:
            raise EntradaInvalida(str(erro)) from erro

        operacao = _valor(caso, "numero_unico")
        repetidas = [a["id"] for a in self.listar() if operacao and a["operacao"] == operacao]
        registro = self.armazem.criar(modelo.id, analise)
        return {"id": registro.id, "mesma_operacao": repetidas}

    # ---- estado para a tela ----
    def estado(self, id_: str) -> dict:
        registro, modelo, vista = self._abrir(id_)
        a = registro.analise
        caso = a.caso
        sugestoes = motor.sugestoes(vista, caso)
        secoes = {s.id: s.titulo for s in vista.secoes}

        itens = []
        for item in vista.itens:
            av = a.itens.get(item.id, motor.AvaliacaoItem())
            sug = sugestoes.get(item.id)
            destino = (
                modelo.secao_das_pendencias if av.situacao == "Pendente" else item.secao
            )
            itens.append({
                "id": item.id,
                "nome": item.nome,
                "grupo": item.grupo,
                "preenchimento": item.preenchimento,
                "preenchimento_rotulo": ROTULO_PREENCHIMENTO[item.preenchimento],
                "fonte": item.fonte,
                "orientacao": item.orientacao,
                "secao": secoes[destino],
                "sugestao": {"situacao": sug.situacao, "motivo": sug.motivo} if sug else None,
                "situacao": av.situacao,
                "explicacao": av.explicacao,
                "levar_ao_parecer": av.levar_ao_parecer,
                "pede_explicacao": av.situacao in motor.PEDEM_EXPLICACAO,
            })

        textos = {}
        for t in vista.textos:
            est = a.textos.get(t.id, motor.EstadoTexto())
            textos[t.id] = {
                "id": t.id,
                "titulo": t.titulo,
                "quem": t.quem,
                "quem_rotulo": ROTULO_QUEM[t.quem],
                "obrigatorio": t.obrigatorio,
                "orientacao": t.orientacao,
                "conteudo": motor.texto_atual(vista, a, t.id),
                "tem_partida": bool(t.partida),
                "editado": est.valor is not None and t.quem != "fixo",
                "revisado": est.revisado,
                "falta": motor.falta_no_texto(vista, a, t),
            }

        parecer = []
        for secao, trechos in motor.montar(vista, a):
            parecer.append({
                "id": secao.id,
                "titulo": secao.titulo,
                "trechos": [
                    {"tipo": t.tipo, "id": t.id, "titulo": t.titulo, "conteudo": t.conteudo,
                     "quem": t.quem, "situacao": t.situacao}
                    for t in trechos
                ],
            })

        historico = self.armazem.historico(registro.id)
        rotulos = {c.id: c for c in modelo.campos_do_caso}
        campos = []
        for nome, campo in caso.campos.items():
            definicao = rotulos.get(nome)
            # Caso gerado antes do 1.7 traz só o código: o texto vem do domínio.
            valor, do_dominio = dominios.descrever(nome, _mostrar(campo.valor))
            campos.append({
                "id": nome,
                "rotulo": definicao.rotulo if definicao else nome,
                "obrigatorio": bool(definicao and definicao.obrigatorio),
                "valor": valor,
                "fonte": _fonte(campo.fonte),
                "observacao": "; ".join(o for o in (campo.fonte.observacao, do_dominio) if o),
                "situacao": campo.situacao,
                "situacao_rotulo": ROTULO_SITUACAO_CAMPO.get(campo.situacao, campo.situacao),
                "original": _mostrar(campo.original),
                "motivo": campo.motivo,
            })

        return {
            "id": registro.id,
            "operacao": _valor(caso, "numero_unico"),
            "modelo": {"id": modelo.id, "nome": modelo.nome, "versao": vista.versao},
            "captura": json.loads(json.dumps(ct.para_dict(caso)["captura"])),
            "titulo": motor.titulo(vista, a),
            "entendimento": a.entendimento,
            "entendimentos": [{"id": e.id, "titulo": e.titulo} for e in vista.entendimentos],
            "itens": itens,
            "progresso": {"avaliados": sum(1 for i in itens if i["situacao"]), "total": len(itens)},
            "textos": textos,
            "parecer": parecer,
            "travas": [{"ok": t.ok, "texto": t.texto} for t in motor.travas(vista, a)],
            "pode_enviar": motor.pode_enviar(vista, a),
            "campos": campos,
            "pendencias": [rotulos[p].rotulo if p in rotulos else p for p in caso.pendencias()],
            "avisos": caso.avisos,
            "mensagens": [
                {**json.loads(json.dumps(m.__dict__)), "data_hora": _quando(m.data_hora)}
                for m in caso.mensagens
            ],
            "glebas": [_gleba(g) for g in caso.glebas],
            "cars": [
                {"codigo": c.codigo, "papel": c.papel,
                 "versoes": [{"inicio": _data(v.inicio), "fim": _data(v.fim), "situacao": v.situacao,
                              "area_ha": v.area_ha} for v in c.versoes]}
                for c in caso.cars
            ],
            "figuras": [{"arquivo": f.arquivo, "legenda": f.legenda} for f in a.figuras],
            # O alto da folha e as medidas: a tela e o Word usam os mesmos.
            "folha": {
                "dados": [next(c for c in campos if c["id"] == d)
                          for d in documento.DADOS_DA_FOLHA if d in caso.campos],
                "medidas": documento.medidas([_gleba(g) for g in caso.glebas]),
            },
            # O topo da análise: como o analista acha a operação no Sisbb.
            "identificacao": {
                c["id"]: {"valor": c["valor"], "fonte": c["fonte"], "observacao": c["observacao"]}
                for c in campos if c["id"] in IDENTIFICACAO
            },
            "historico": historico[-30:],
            "medicao": medicao.para_tela(self.armazem.ler_medicao(registro.id), historico),
        }

    # ---- ações ----
    def avaliar_item(self, id_: str, item: str, situacao: Any = None,
                     explicacao: Any = None, levar_ao_parecer: Any = None) -> dict:
        registro, _, vista = self._abrir(id_)
        _existe(item, [i.id for i in vista.itens], "item")
        av = registro.analise.avaliacao(item)
        mudou = {}
        if situacao is not None:
            if situacao not in ("", *motor.SITUACOES_ITEM):
                raise EntradaInvalida(f"situação '{situacao}'")
            av.situacao = situacao
            mudou["situacao"] = situacao
        if explicacao is not None:
            av.explicacao = str(explicacao)
            mudou["explicacao"] = True
        if levar_ao_parecer is not None:
            av.levar_ao_parecer = bool(levar_ao_parecer)
            mudou["levar_ao_parecer"] = av.levar_ao_parecer
        self.armazem.salvar(registro, "avaliou item", {"item": item, **mudou})
        return self.estado(id_)

    def confirmar_sugestoes(self, id_: str) -> dict:
        """"Confirmar os automáticos": a pessoa aceita, de uma vez, o que o sistema sugeriu."""
        registro, _, vista = self._abrir(id_)
        aceitos = []
        for item_id, sug in motor.sugestoes(vista, registro.analise.caso).items():
            item = vista.item(item_id)
            av = registro.analise.avaliacao(item_id)
            if item.preenchimento == "automatico" and not av.situacao and sug.situacao == "Conforme":
                av.situacao = "Conforme"
                aceitos.append(item_id)
        self.armazem.salvar(registro, "confirmou sugestões", {"itens": aceitos})
        return self.estado(id_)

    def escrever_texto(self, id_: str, texto: str, valor: Any, pronto: bool = False) -> dict:
        registro, _, vista = self._abrir(id_)
        definicao = _texto_editavel(vista, texto)
        estado = registro.analise.estado(texto)
        estado.valor = str(valor)
        estado.revisado = bool(pronto) and definicao.quem == "analista" and bool(estado.valor.strip())
        self.armazem.salvar(registro, "escreveu texto", {"texto": texto, "pronto": estado.revisado})
        return self.estado(id_)

    def marcar_correto(self, id_: str, texto: str) -> dict:
        registro, _, vista = self._abrir(id_)
        _texto_editavel(vista, texto)
        registro.analise.estado(texto).revisado = True
        self.armazem.salvar(registro, "marcou texto como correto", {"texto": texto})
        return self.estado(id_)

    def voltar_a_partida(self, id_: str, texto: str) -> dict:
        registro, _, vista = self._abrir(id_)
        _texto_editavel(vista, texto)
        registro.analise.textos[texto] = motor.EstadoTexto()
        self.armazem.salvar(registro, "voltou ao texto de partida", {"texto": texto})
        return self.estado(id_)

    def escolher_entendimento(self, id_: str, entendimento: str) -> dict:
        registro, _, vista = self._abrir(id_)
        if entendimento:
            _existe(entendimento, [e.id for e in vista.entendimentos], "entendimento")
        anterior = registro.analise.entendimento
        registro.analise.entendimento = entendimento
        # A conclusão de partida muda com o entendimento: se ainda não foi
        # reescrita, precisa ser revisada de novo.
        for t in vista.textos:
            if t.partida == motor.PARTIDA_DO_ENTENDIMENTO:
                est = registro.analise.textos.get(t.id)
                if est is not None and est.valor is None:
                    est.revisado = False
        self.armazem.salvar(registro, "escolheu entendimento", {"de": anterior, "para": entendimento})
        return self.estado(id_)

    def corrigir_campo(self, id_: str, campo: str, valor: Any, motivo: Any = "") -> dict:
        """
        Dado capturado trocado pelo analista: exige motivo e guarda o
        original. Dado que não veio, ou manual, vira "informado pelo
        analista".
        """
        registro, _, _ = self._abrir(id_)
        caso = registro.analise.caso
        if campo not in caso.campos:
            raise EntradaInvalida(f"campo '{campo}'")
        atual = caso.campos[campo]
        valor = str(valor or "").strip()
        motivo = str(motivo or "").strip()
        if not valor:
            raise EntradaInvalida("informe o valor")

        if atual.situacao in ("capturado", "calculado", "corrigido"):
            if not motivo:
                raise EntradaInvalida("corrigir um dado capturado exige o motivo")
            original = atual.original if atual.situacao == "corrigido" else atual.valor
            caso.campos[campo] = ct.Campo(valor, atual.fonte, "corrigido", atual.capturado_em, original, motivo)
        else:
            caso.campos[campo] = ct.Campo(valor, atual.fonte, "manual", atual.capturado_em, None, motivo)

        self.armazem.salvar(registro, "corrigiu dado", {"campo": campo, "motivo": motivo})
        return self.estado(id_)

    def restaurar_campo(self, id_: str, campo: str) -> dict:
        registro, _, _ = self._abrir(id_)
        caso = registro.analise.caso
        atual = caso.campos.get(campo)
        if atual is None or atual.situacao != "corrigido":
            raise EntradaInvalida("só um dado corrigido volta ao original")
        caso.campos[campo] = ct.Campo(atual.original, atual.fonte, "capturado", atual.capturado_em)
        self.armazem.salvar(registro, "restaurou dado capturado", {"campo": campo})
        return self.estado(id_)

    def incluir_figura(self, id_: str, conteudo: bytes, tipo: str) -> dict:
        registro, _, _ = self._abrir(id_)
        nome = self.armazem.guardar_figura(id_, conteudo, tipo)
        if nome not in {f.arquivo for f in registro.analise.figuras}:
            registro.analise.figuras.append(motor.Figura(nome))
        self.armazem.salvar(registro, "incluiu imagem", {"arquivo": nome})
        return self.estado(id_)

    def legendar_figura(self, id_: str, arquivo: str, legenda: Any) -> dict:
        registro, _, _ = self._abrir(id_)
        figura = next((f for f in registro.analise.figuras if f.arquivo == arquivo), None)
        if figura is None:
            raise EntradaInvalida("imagem não encontrada")
        figura.legenda = str(legenda or "")
        self.armazem.salvar(registro, "legendou imagem", {"arquivo": arquivo})
        return self.estado(id_)

    def remover_figura(self, id_: str, arquivo: str) -> dict:
        registro, _, _ = self._abrir(id_)
        antes = len(registro.analise.figuras)
        registro.analise.figuras = [f for f in registro.analise.figuras if f.arquivo != arquivo]
        if len(registro.analise.figuras) == antes:
            raise EntradaInvalida("imagem não encontrada")
        # O arquivo fica na pasta: o histórico pode precisar dele.
        self.armazem.salvar(registro, "tirou imagem do caso", {"arquivo": arquivo})
        return self.estado(id_)


    # ---- Word e PDF (bloco 1.5) ----
    def documento(self, id_: str) -> tuple[str, bytes]:
        """O parecer em .docx: nome do arquivo e conteúdo."""
        nome, conteudo = self._docx(id_)
        self.armazem.anotar(id_, "gerou o Word", {})
        return nome, conteudo

    def pdf(self, id_: str) -> tuple[str, bytes]:
        """O parecer em PDF, convertido do mesmo .docx."""
        nome, docx = self._docx(id_)
        try:
            conteudo = pdf.converter(docx)
        except (pdf.SemConversor, pdf.FalhaNaConversao) as erro:
            # A medição do caso real quer saber se o Word da máquina converteu.
            self.armazem.anotar(id_, "PDF não saiu", {"motivo": str(erro)[:300]})
            raise
        self.armazem.anotar(id_, "gerou o PDF", {"conversor": pdf.conversor()})
        return nome[:-len("docx")] + "pdf", conteudo

    def _docx(self, id_: str) -> tuple[str, bytes]:
        est = self.estado(id_)
        registro, _, _ = self._abrir(id_)
        imagens = [
            documento.Imagem(self.armazem.caminho_da_figura(id_, f.arquivo).read_bytes(),
                             f.arquivo.rsplit(".", 1)[1], f.legenda)
            for f in registro.analise.figuras
        ]
        return documento.nome_do_arquivo(est["operacao"], "docx"), documento.parecer_docx(est, imagens)

    # ---- medição do caso real (bloco 1.6) ----
    def sinal(self, id_: str, tela: Any) -> dict:
        """A tela avisa que o analista está trabalhando nela (a cada 30 s)."""
        self._abrir(id_)
        _existe(tela, medicao.TELAS, "tela")
        with self.armazem.trava_medicao:
            dados = self.armazem.ler_medicao(id_)
            contou = medicao.contar_sinal(dados, tela, datetime.now())
            if contou:
                self.armazem.gravar_medicao(id_, dados)
        return {"contou": contou, "ativo": medicao.tempo(medicao.ativo(dados))}

    def anotar_medicao(self, id_: str, estimativa_min: Any = None, observacao: Any = None) -> dict:
        self._abrir(id_)
        with self.armazem.trava_medicao:
            dados = self.armazem.ler_medicao(id_)
            if estimativa_min is not None:
                if estimativa_min == "":
                    dados.pop("estimativa_min", None)
                else:
                    try:
                        minutos = int(str(estimativa_min).strip())
                    except ValueError as erro:
                        raise EntradaInvalida("o tempo de hoje vai em minutos, só o número") from erro
                    if not 0 < minutos <= medicao.MAX_ESTIMATIVA:
                        raise EntradaInvalida(f"o tempo de hoje vai de 1 a {medicao.MAX_ESTIMATIVA} minutos")
                    dados["estimativa_min"] = minutos
            if observacao is not None:
                texto = str(observacao)
                if len(texto) > medicao.MAX_OBSERVACAO:
                    raise EntradaInvalida(f"anotação com no máximo {medicao.MAX_OBSERVACAO} caracteres")
                dados["observacao"] = texto
            self.armazem.gravar_medicao(id_, dados)
        return self.estado(id_)

    def relatorio_caso_real(self, id_: str) -> str:
        """O texto que volta por QR: contagens e tempo, sem dado de cliente."""
        from nucleo.versao import VERSAO

        registro, _, _ = self._abrir(id_)
        return medicao.relatorio(
            self.estado(id_), self.armazem.ler_medicao(id_), self.armazem.historico(id_),
            VERSAO, n_pranchas=len(registro.analise.pranchas),
        )

    # ---- mapas (bloco 1.4) ----
    def mapa(self, id_: str) -> dict:
        registro, _, _ = self._abrir(id_)
        a = registro.analise
        chave = (id_, json.dumps(ct.para_dict(a.caso), sort_keys=True, ensure_ascii=False))
        if chave not in self._mapas:
            self._mapas = {k: v for k, v in self._mapas.items() if k[0] != id_}
            self._mapas[chave] = mapas.para_tela(a.caso)
        figuras = self._mapas[chave]
        return {
            **figuras,
            "operacao": _valor(a.caso, "numero_unico"),
            "operacao_sisbb": _valor(a.caso, "operacao"),
            "dependencia": _valor(a.caso, "dependencia"),
            "pranchas": a.pranchas,
            "figuras_no_parecer": [{"arquivo": f.arquivo, "legenda": f.legenda} for f in a.figuras],
        }

    def gravar_prancha(self, id_: str, figura: str, titulo: Any = "", texto: Any = "",
                       marcacoes: Any = None, ocultas: Any = None) -> dict:
        registro, _, _ = self._abrir(id_)
        _existe(figura, [f for f, _ in mapas.FIGURAS], "figura")
        titulo, texto = str(titulo or "")[:MAX_TITULO], str(texto or "")[:MAX_TEXTO]

        limpas = []
        for m in (marcacoes or [])[:MAX_MARCACOES + 1]:
            if not isinstance(m, dict):
                raise EntradaInvalida("marcação sem formato")
            try:
                x, y = float(m.get("x")), float(m.get("y"))
            except (TypeError, ValueError):
                raise EntradaInvalida("marcação sem posição") from None
            if not (abs(x) < 1e7 and abs(y) < 1e7):
                raise EntradaInvalida("marcação fora do mapa")
            tipo = m.get("tipo", "ponto")
            if tipo not in ("ponto", "texto"):
                raise EntradaInvalida(f"marcação '{tipo}' não existe")
            limpas.append({"x": round(x, 2), "y": round(y, 2), "tipo": tipo,
                           "rotulo": str(m.get("rotulo") or "")[:MAX_ROTULO]})
        if len(limpas) > MAX_MARCACOES:
            raise EntradaInvalida(f"no máximo {MAX_MARCACOES} marcações por prancha")

        ocultas = [str(o) for o in (ocultas or []) if isinstance(o, str)][:50]
        registro.analise.pranchas[figura] = {
            "titulo": titulo, "texto": texto, "marcacoes": limpas, "ocultas": ocultas,
        }
        self.armazem.salvar(registro, "editou prancha", {"figura": figura, "marcacoes": len(limpas)})
        return self.mapa(id_)


# ============================================================
# AUXILIARES
# ============================================================

def _existe(valor, opcoes, nome) -> None:
    if valor not in opcoes:
        raise EntradaInvalida(f"{nome} '{valor}' não existe neste modelo")


def _texto_editavel(vista: motor.Vista, texto: str) -> motor.Texto:
    _existe(texto, [t.id for t in vista.textos], "texto")
    definicao = vista.texto(texto)
    if definicao.quem == "fixo":
        raise EntradaInvalida("texto fixo: só a área muda, no modelo")
    if definicao.quem == "diretoria":
        raise EntradaInvalida("este texto é escrito pela Diretoria, na validação")
    return definicao


def _valor(caso: ct.Caso, campo: str) -> str:
    c = caso.campos.get(campo)
    return "" if c is None or c.valor is None else str(c.valor)


def _data(texto: str) -> str:
    if texto and len(texto) >= 10 and texto[4] == "-":
        return f"{texto[8:10]}/{texto[5:7]}/{texto[:4]}"
    return texto or ""


def _quando(texto: str) -> str:
    if not texto:
        return ""
    return _data(texto[:10]) + (f" {texto[11:16]}" if len(texto) >= 16 else "")


def _mostrar(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sim" if valor else "Não"
    return _data(str(valor)) if isinstance(valor, str) else str(valor)


def _fonte(fonte: ct.Fonte) -> str:
    partes = [fonte.sistema, ".".join(p for p in (fonte.tabela, fonte.coluna) if p)]
    return " · ".join(p for p in partes if p)


def _medida(m: Optional[ct.Medida]) -> Optional[dict]:
    if m is None:
        return None
    return {"dentro_ha": m.dentro_ha, "total_ha": m.total_ha, "percentual": m.percentual}


def _gleba(g: ct.Gleba) -> dict:
    return {
        "utilizacao": g.utilizacao,
        "gleba": g.gleba,
        "area_ha": g.area_ha,
        "vigente": g.vigente,
        "contratacao": _medida(g.dentro_car_contratacao),
        "hoje": _medida(g.dentro_car_hoje),
        "novo": _medida(g.dentro_car_novo),
    }
