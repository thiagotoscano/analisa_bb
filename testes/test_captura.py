"""
Bloco 1.8: a captura dentro do portal, com um SAS falso.

O SAS falso responde ao que o portal submete: libname (com a marca do
libref()), contagem de linhas e leitura dos quadros. Os quadros são os de
test_envio, de um caso fictício.
"""

from __future__ import annotations

import json
import re
import urllib.request
from types import SimpleNamespace

import pytest

from nucleo import configuracoes, executor, libnames
from portal import armazem as arm
from portal import servidor as srv
from portal.captura import Capturas, numero_unico
from portal.servico import EntradaInvalida, NaoEncontrada, Servico
from testes.test_envio import NOVO, OPERACAO, _quadros


class SasFalso:
    def __init__(self, quadros, falhar_em=()):
        self.quadros = quadros
        self.falhar_em = falhar_em
        self.submetidos: list[str] = []
        self.parametros: dict = {}
        self.encerrada = False

    def dataframe2sasdata(self, dados, table, libref):
        self.parametros[table] = dados.copy()

    def submit(self, codigo, results="TEXT"):
        self.submetidos.append(codigo)
        achado = re.search(rf"%put {libnames.MARCA}=(\w+) RC=", codigo)
        if achado:
            return {"LOG": f"{libnames.MARCA}={achado.group(1)} RC=0"}
        achado = re.search(r"WORK\.(\w+)\)\)", codigo)
        if achado and executor.MARCA_LINHAS in codigo:
            quadro = self.quadros.get(achado.group(1).lower())
            return {"LOG": f"{executor.MARCA_LINHAS}={len(quadro) if quadro is not None else '.'}"}
        if any(marca in codigo for marca in self.falhar_em):
            return {"LOG": "ERROR: User does not have SELECT privilege (SQL0551N)."}
        return {"LOG": "NOTE: ok"}

    def sasdata2dataframe(self, table, libref):
        return self.quadros[table.lower()].copy()

    def endsas(self):
        self.encerrada = True


def _cfg(senha_oracle="segredo-oracle"):
    conexoes = {c.id: c.padrao for c in configuracoes.CAMPOS}
    conexoes["oracle_password"] = senha_oracle
    return SimpleNamespace(servidor="ANL08", conexoes=conexoes)


@pytest.fixture
def servico(tmp_path):
    return Servico(arm.Armazem(tmp_path))


def _capturas(servico, sas=None, recebidos=None, cfg=None):
    sas = sas or SasFalso(_quadros())

    def conectar(usuario, senha, servidor):
        if recebidos is not None:
            recebidos.append((usuario, senha, servidor))
        if senha == "errada":
            raise RuntimeError("Login failed")
        return sas

    return Capturas(servico, conectar=conectar, configuracoes=lambda: cfg or _cfg(),
                    em_segundo_plano=False)


def test_captura_abre_a_analise(servico):
    recebidos = []
    sas = SasFalso(_quadros())
    cap = _capturas(servico, sas, recebidos).iniciar(OPERACAO, "c1234567", "minha-senha")

    assert cap["situacao"] == "pronta", cap
    assert recebidos == [("c1234567", "minha-senha", "ANL08")]
    assert sas.encerrada
    assert all(p["situacao"] == "ok" for p in cap["passos"]), cap["passos"]
    assert [p["id"] for p in cap["passos"]][:3] == ["sessao", "libraries", "base"]
    assert "proposta" not in [p["id"] for p in cap["passos"]]
    estado = servico.estado(cap["analise_id"])
    assert estado["operacao"] == OPERACAO
    assert [a["id"] for a in servico.listar()] == [cap["analise_id"]]


def test_a_senha_nao_fica_em_lugar_nenhum(servico, tmp_path):
    capturas = _capturas(servico)
    cap = capturas.iniciar(OPERACAO, "c1234567", "minha-senha")

    assert "minha-senha" not in json.dumps(cap)
    assert "minha-senha" not in json.dumps(capturas.listar())
    guardada = capturas._capturas[cap["id"]]
    assert "minha-senha" not in repr(guardada)
    for arquivo in tmp_path.rglob("*"):
        if arquivo.is_file():
            assert b"minha-senha" not in arquivo.read_bytes()
    # a do Oracle vai para o libname no SAS, nunca para o estado da tela
    assert "segredo-oracle" not in json.dumps(cap)


def test_numero_com_pontuacao_e_car_novo_normalizado(servico):
    sas = SasFalso(_quadros())
    pontuado = f"{OPERACAO[:5]}.{OPERACAO[5:11]}-{OPERACAO[11:]}"
    cap = _capturas(servico, sas).iniciar(pontuado, "c1", "s", car_novo=NOVO.replace("-", "").lower())

    assert cap["numero_unico"] == OPERACAO
    assert cap["car_novo"] == NOVO
    # o CAR novo vai como CAR informado, para a etapa 5 trazer as versões
    assert list(sas.parametros["p_cars"].iloc[:, 0]) == [NOVO]
    assert list(sas.parametros["p_operacoes"].iloc[:, 0]) == [OPERACAO]
    campos = {c["id"]: c for c in servico.estado(cap["analise_id"])["campos"]}
    assert campos["car_novo"]["valor"] == NOVO


@pytest.mark.parametrize("numero", ["", "123", "2099000000000001799"])
def test_numero_unico_tem_17_digitos(numero):
    with pytest.raises(EntradaInvalida):
        numero_unico(numero)


def test_entradas_recusadas_antes_de_abrir_a_sessao(servico):
    recebidos = []
    capturas = _capturas(servico, recebidos=recebidos)
    with pytest.raises(EntradaInvalida, match="chave e a senha"):
        capturas.iniciar(OPERACAO, "c1", "")
    with pytest.raises(EntradaInvalida, match="CAR novo"):
        capturas.iniciar(OPERACAO, "c1", "s", car_novo="GO-123")
    assert recebidos == []


def test_senha_errada_para_na_sessao(servico):
    cap = _capturas(servico).iniciar(OPERACAO, "c1", "errada")

    assert cap["situacao"] == "falhou"
    assert "chave e a senha" in cap["erro"]
    assert cap["passos"][0]["situacao"] == "falhou"
    assert {p["situacao"] for p in cap["passos"][1:]} == {"pulado"}
    assert servico.listar() == []


def test_etapa_que_falha_nao_impede_o_caso(servico):
    # como no banco: sem permissão na tabela de dependências
    sas = SasFalso(_quadros(), falhar_em=("prova_depe_de",))
    cap = _capturas(servico, sas).iniciar(OPERACAO, "c1", "s")

    assert cap["situacao"] == "pronta"
    falhou = [p for p in cap["passos"] if p["situacao"] == "falhou"]
    assert [p["id"] for p in falhou] == ["identificacao"]
    assert "SQL0551N" in falhou[0]["detalhe"]
    assert any(a.startswith("Uma etapa falhou: Operação COP ou XER") for a in cap["avisos"])


def test_sem_cedula_nao_abre_analise(servico):
    quadros = {k: v for k, v in _quadros().items() if k != "prova_cdl"}
    cap = _capturas(servico, SasFalso(quadros)).iniciar(OPERACAO, "c1", "s")

    assert cap["situacao"] == "falhou"
    assert "cédula" in cap["erro"]
    assert servico.listar() == []


def test_sem_senha_do_oracle_avisa(servico):
    cap = _capturas(servico, cfg=_cfg(senha_oracle="")).iniciar(OPERACAO, "c1", "s")
    assert any("Oracle SIGRO" in a for a in cap["avisos"])


def test_uma_captura_por_vez(servico):
    capturas = _capturas(servico)
    capturas._em_segundo_plano = True
    capturas._conectar = lambda *a: (_ for _ in ()).throw(RuntimeError("parada"))
    # uma "rodando" de mentira trava a próxima
    cap = capturas.iniciar(OPERACAO, "c1", "s")
    capturas._capturas[cap["id"]].situacao = "rodando"
    with pytest.raises(EntradaInvalida, match="já há uma captura"):
        capturas.iniciar(OPERACAO, "c1", "s")


def test_estado_de_captura_que_nao_existe(servico):
    with pytest.raises(NaoEncontrada):
        _capturas(servico).estado("0" * 16)


def test_rotas_da_captura(servico):
    import threading

    capturas = _capturas(servico)
    http = srv.criar(servico, porta=0, capturas=capturas)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{http.server_address[1]}"
    try:
        corpo = json.dumps({"numero": OPERACAO, "usuario": "c1", "senha": "s"}).encode()
        pedido = urllib.request.Request(f"{base}/api/capturas", data=corpo, method="POST",
                                        headers={"X-Portal": "1", "Content-Type": "application/json"})
        with urllib.request.urlopen(pedido) as r:
            assert r.status == 202
            cap = json.loads(r.read())
        with urllib.request.urlopen(f"{base}/api/capturas/{cap['id']}") as r:
            assert json.loads(r.read())["situacao"] == "pronta"
        with urllib.request.urlopen(f"{base}/api/capturas") as r:
            assert [c["id"] for c in json.loads(r.read())] == [cap["id"]]

        sem_cabecalho = urllib.request.Request(f"{base}/api/capturas", data=corpo, method="POST")
        with pytest.raises(urllib.error.HTTPError) as erro:
            urllib.request.urlopen(sem_cabecalho)
        assert erro.value.code == 403
    finally:
        http.shutdown()
        http.server_close()
