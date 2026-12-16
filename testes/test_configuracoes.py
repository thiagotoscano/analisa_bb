"""Configuracoes salvas na maquina: o que volta, e o que nunca vaza."""

from __future__ import annotations

import json
import re
import sys

import pytest

from nucleo import configuracoes as cfg
from nucleo import libnames

SENHA = "s3nh@-çã"
so_windows = pytest.mark.skipif(sys.platform != "win32", reason="DPAPI")


def _com_senha() -> cfg.Configuracoes:
    c = cfg.carregar()
    c.servidor, c.conjunto, c.area = "ANL08", "audit_minimo", "/dados/x"
    c.conexoes["oracle_password"] = SENHA
    return c


def test_sem_arquivo_valem_os_padroes():
    c = cfg.carregar()

    assert not c.salvas
    assert c.conexoes["silo_user"] == "leitor"
    assert not c.conexoes["silo_password"]


@so_windows
def test_ida_e_volta():
    assert cfg.salvar(_com_senha()) == []
    c = cfg.carregar()

    assert c.salvas
    assert (c.servidor, c.conjunto, c.area) == ("ANL08", "audit_minimo", "/dados/x")
    assert c.conexoes["oracle_password"] == SENHA


def test_a_senha_nao_fica_em_texto_no_arquivo():
    cfg.salvar(_com_senha())
    texto = cfg.arquivo().read_text(encoding="utf-8")

    assert SENHA not in texto
    assert SENHA not in json.dumps(json.loads(texto), ensure_ascii=False)


def test_sem_protecao_a_senha_fica_de_fora_e_isso_e_dito(monkeypatch):
    def recusa(*_):
        raise cfg.SemProtecao("teste")

    monkeypatch.setattr(cfg, "_dpapi", recusa)

    assert cfg.salvar(_com_senha()) == ["Oracle SIGRO"]
    assert json.loads(cfg.arquivo().read_text(encoding="utf-8"))["segredos"] == {}


def test_campo_apagado_continua_apagado():
    """Ticket em branco quer dizer 'nao usar Hive'; o padrao nao pode voltar."""
    c = cfg.carregar()
    c.conexoes["hive_ticket"] = ""
    cfg.salvar(c)

    assert cfg.carregar().conexoes["hive_ticket"] == ""


@pytest.mark.parametrize("conteudo", ["{quebrado", "[]", '{"conexoes": 3}'])
def test_arquivo_estragado_avisa_e_nao_derruba(conteudo):
    cfg.arquivo().parent.mkdir(parents=True)
    cfg.arquivo().write_text(conteudo, encoding="utf-8")
    c = cfg.carregar()

    assert c.avisos
    assert c.conexoes["silo_user"] == "leitor"


def test_senha_que_nao_abre_avisa():
    cfg.salvar(cfg.carregar())
    bruto = json.loads(cfg.arquivo().read_text(encoding="utf-8"))
    bruto["segredos"] = {"silo_password": "bGl4bw=="}
    cfg.arquivo().write_text(json.dumps(bruto), encoding="utf-8")
    c = cfg.carregar()

    assert any("SILO" in a for a in c.avisos)
    assert not c.conexoes.get("silo_password")


def test_os_campos_cobrem_os_marcadores_do_modelo():
    """Marcador sem campo so quebraria quando alguem preenchesse a senha."""
    texto = libnames.ARQUIVO_OPCIONAIS.read_text(encoding="utf-8")
    blocos = "".join(re.findall(r"BLOCO \w+ --- \*/(.*?)/\* --- FIM", texto, re.S))

    assert set(re.findall(r"\$([a-z]\w+)", blocos)) == {c.id for c in cfg.CAMPOS}
