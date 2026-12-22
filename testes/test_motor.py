"""
Testes do motor do modelo de análise. Casos inventados (o do test_envio).

O que importa: o modelo com erro é recusado com a lista de problemas; a
versão decide o que vale; o sistema só sugere; as travas seguram o envio;
o título sai do entendimento; item pendente vai para as pendências.
"""

from __future__ import annotations

import copy

import pytest
import yaml

from portal import motor
from testes.test_envio import _montar

ID = "reversao_gleba_fora_car"


@pytest.fixture(scope="module")
def modelo():
    return motor.carregar(ID)


@pytest.fixture
def vista(modelo):
    return modelo.na_versao("1.0")


@pytest.fixture
def analise(modelo):
    return motor.iniciar(modelo, _montar())


def _bruto():
    return yaml.safe_load((motor.ANALISES / ID / "analise.yaml").read_text(encoding="utf-8"))


def _ler(tmp_path, dados):
    arquivo = tmp_path / "analise.yaml"
    arquivo.write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")
    return motor.ler(arquivo)


def _preencher(vista, analise, entendimento="desfavoravel"):
    """Uma análise completa, pronta para o envio."""
    analise.entendimento = entendimento
    for item in vista.itens:
        analise.avaliacao(item.id).situacao = "Conforme"
    for texto in vista.textos:
        if texto.quem == "analista":
            estado = analise.estado(texto.id)
            estado.valor = f"Texto do analista para {texto.titulo}."
            estado.revisado = True
    analise.caso.campos["desclassificacao_supervisao"].valor = "Não"
    return analise


# ---- o modelo ----

def test_modelo_do_repositorio_carrega(modelo, vista):
    assert modelo.versao_atual == "1.0"
    assert len(vista.itens) == 28 and len(vista.textos) == 9
    assert [s.id for s in vista.secoes][-1] == "manifestacao"
    assert [m.id for m in motor.listar()] == [ID]


def test_modelo_com_erros_lista_todos(tmp_path):
    dados = _bruto()
    dados["itens"][0]["secao"] = "nao_existe"
    dados["itens"][1]["id"] = dados["itens"][0]["id"]
    dados["itens"][2]["de"] = "9.9"
    dados["textos"][0]["partida"] = "Motivo {{campo_inventado}}."
    dados["itens"][3]["preenchimento"] = "magico"
    dados["textos"][1]["cor"] = "azul"

    with pytest.raises(motor.ModeloInvalido) as erro:
        _ler(tmp_path, dados)

    texto = "\n".join(erro.value.problemas)
    assert "secao: 'nao_existe' não existe" in texto
    assert "itens: id repetido 'objeto_motivo'" in texto
    assert "de: versão '9.9' não publicada" in texto
    assert "marcador '{{campo_inventado}}' fora de campos_do_caso" in texto
    assert "preenchimento: 'magico'" in texto
    assert "textos[1].cor: chave desconhecida" in texto


def test_item_do_analista_nao_recebe_sugestao(tmp_path):
    dados = _bruto()
    item = next(i for i in dados["itens"] if i["preenchimento"] == "analista")
    item["sugestao"] = {"presentes": ["data_emissao"]}
    with pytest.raises(motor.ModeloInvalido, match="não recebe sugestão"):
        _ler(tmp_path, dados)


# ---- versões ----

def _com_versao_nova(tmp_path):
    dados = _bruto()
    dados["versoes"].append({"versao": "1.1", "data": "2027-01-10", "motivo": "Checklist da área"})
    dados["itens"][0]["ate"] = "1.1"  # aposentado
    novo = copy.deepcopy(dados["itens"][1])
    novo.update(id="novo_item", nome="Item novo", de="1.1")
    dados["itens"].append(novo)
    dados["textos"][1]["alteracoes"] = {"1.1": {"obrigatorio": False}}
    return _ler(tmp_path, dados)


def test_versao_decide_o_que_vale(tmp_path):
    modelo = _com_versao_nova(tmp_path)
    antiga, nova = modelo.na_versao("1.0"), modelo.na_versao("1.1")

    assert "objeto_motivo" in {i.id for i in antiga.itens}
    assert "objeto_motivo" not in {i.id for i in nova.itens}
    assert "novo_item" in {i.id for i in nova.itens} - {i.id for i in antiga.itens}
    assert antiga.texto("motivo_entendimento").obrigatorio is True
    assert nova.texto("motivo_entendimento").obrigatorio is False
    assert modelo.diferencas("1.0", "1.1") == [
        ("Aposentado", "item", "Objeto e motivo da desclassificação"),
        ("Incluído", "item", "Item novo"),
        ("Alterado", "texto", "Motivo do entendimento"),
    ]


def test_analise_termina_na_versao_em_que_nasceu(tmp_path):
    modelo = _com_versao_nova(tmp_path)
    analise = motor.Analise(modelo_versao="1.0", caso=_montar())
    travas = motor.travas(modelo.na_versao("1.1"), analise)
    assert travas == [motor.Trava(False, "A análise é da versão 1.0 do modelo, não da 1.1")]
    assert motor.iniciar(modelo, _montar()).modelo_versao == "1.1"


def test_versao_inexistente(modelo):
    with pytest.raises(motor.AnaliseInvalida):
        modelo.na_versao("7.0")


# ---- caso e sugestões ----

def test_caso_de_outro_modelo_e_recusado(modelo):
    caso = _montar()
    caso.modelo_analise = "rebanho"
    with pytest.raises(motor.AnaliseInvalida, match="rebanho"):
        motor.iniciar(modelo, caso)


def test_sugestoes_pelo_caso(vista, analise):
    s = motor.sugestoes(vista, analise.caso)

    assert s["identificadores"] == motor.Sugestao("Conforme", "Os dados vieram da captura.")
    assert s["fiscalizacao_desclassificacao"].situacao == "Pendente"
    assert "Desclassificação veio de supervisão" in s["fiscalizacao_desclassificacao"].motivo
    # a segunda gleba do caso 6 so existe no historico: sem area
    assert s["percentuais"].situacao == "Pendente" and "99990000" in s["percentuais"].motivo
    assert s["titulo_coerente"].situacao == "Conforme"
    # itens do analista e sem consulta nao recebem sugestao
    assert "matricula" not in s and "dados_contratuais" not in s


def test_sugestao_nao_preenche_o_checklist(vista, analise):
    motor.sugestoes(vista, analise.caso)
    assert analise.itens == {}


# ---- textos ----

def test_texto_de_partida_com_dados_do_caso(vista, analise):
    texto = vista.texto("motivo_desclassificacao")
    assert motor.texto_de_partida(vista, texto, analise.caso) == "Motivo 999 – Outros, registrado em 25/05/2026."

    analise.caso.campos["desclassificacao_data"].valor = None
    analise.caso.campos["desclassificacao_data"].situacao = "nao_veio"
    assert "[falta: Desclassificação]" in motor.texto_de_partida(vista, texto, analise.caso)
    assert "completar" in motor.falta_no_texto(vista, analise, texto)


def test_conclusao_muda_com_o_entendimento(vista, analise):
    assert motor.texto_atual(vista, analise, "conclusao") == ""
    analise.entendimento = "inconclusivo"
    assert motor.texto_atual(vista, analise, "conclusao").startswith("As evidências reunidas")


def test_texto_fixo_nao_muda_no_parecer(vista, analise):
    analise.estado("ressalva").valor = "Outra ressalva."
    assert motor.texto_atual(vista, analise, "ressalva").startswith("Este parecer não substitui")


def test_texto_do_analista_precisa_de_revisao(vista, analise):
    texto = vista.texto("motivo_desclassificacao")
    assert motor.falta_no_texto(vista, analise, texto) == "revisar"
    analise.estado(texto.id).revisado = True
    assert motor.falta_no_texto(vista, analise, texto) == ""


# ---- travas ----

def test_analise_nova_trava_o_envio(vista, analise):
    travas = {t.texto: t.ok for t in motor.travas(vista, analise)}

    assert travas["28 itens do checklist sem avaliação"] is False
    assert travas["Escolher o entendimento"] is False
    assert travas["Dados obrigatórios do caso: Desclassificação veio de supervisão do Banco Central"] is False
    assert any(t.startswith("Escrever ou revisar: Motivo da desclassificação (revisar)") for t in travas)
    assert travas["Figuras com legenda"] is True
    assert not motor.pode_enviar(vista, analise)


def test_analise_completa_pode_ser_enviada(vista, analise):
    _preencher(vista, analise)
    assert [t for t in motor.travas(vista, analise) if not t.ok] == []
    assert motor.pode_enviar(vista, analise)


def test_favoravel_com_pendencia_trava(vista, analise):
    _preencher(vista, analise, "favoravel")
    item = analise.avaliacao("matricula")
    item.situacao, item.explicacao = "Pendente", "Matrícula pedida à agência."

    falhas = [t.texto for t in motor.travas(vista, analise) if not t.ok]
    assert falhas == ["Há pendência aberta e o entendimento é “Favorável à reversão”"]

    analise.entendimento = "diligencia"
    assert motor.pode_enviar(vista, analise)


def test_pendente_sem_explicacao_e_figura_sem_legenda_travam(vista, analise):
    _preencher(vista, analise)
    analise.avaliacao("sobreposicoes").situacao = "Não conforme"
    analise.figuras.append(motor.Figura("mapa.png"))

    falhas = [t.texto for t in motor.travas(vista, analise) if not t.ok]
    assert falhas == ["1 item pendente ou não conforme sem explicação", "Imagens sem legenda: 1"]


# ---- parecer ----

def test_titulo_sai_do_entendimento(vista, analise):
    assert motor.titulo(vista, analise) == "Parecer técnico"
    analise.entendimento = "desfavoravel"
    assert motor.titulo(vista, analise) == "Parecer técnico: desfavorável à reversão"


def test_parecer_em_secoes(vista, analise):
    _preencher(vista, analise)
    pendente = analise.avaliacao("matricula")
    pendente.situacao, pendente.explicacao = "Pendente", "Matrícula pedida à agência."
    levado = analise.avaliacao("sigef_snci")
    levado.explicacao = "Nenhuma parcela certificada sobre a gleba."
    fora = analise.avaliacao("sobreposicoes")
    fora.explicacao, fora.levar_ao_parecer = "Nota interna.", False

    secoes = {s.id: trechos for s, trechos in motor.montar(vista, analise)}

    assert [s.id for s, _ in motor.montar(vista, analise)] == [s.id for s in vista.secoes]
    assert [t.id for t in secoes["pendencias"]] == ["matricula"]
    regularidade = [t.id for t in secoes["regularidade"]]
    assert regularidade == ["car_matricula_sigef", "sigef_snci"]
    assert "sobreposicoes" not in {t.id for ts in secoes.values() for t in ts}
    assert secoes["abertura"][0].conteudo == "Texto do analista para Motivo da desclassificação."
    assert secoes["manifestacao"][0].quem == "diretoria"
