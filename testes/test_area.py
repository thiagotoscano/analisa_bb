"""
Testes da area de trabalho persistente.

O que ela existe para resolver: consulta de uma a duas horas que se perde
quando a sessao cai, e download de arquivo grande que recomeca do zero
quando a rede oscila. Nenhum dos dois da para testar aqui - os dois
dependem de um servidor e de uma queda. O que da para garantir e o que
antecede: o SQL gerado, os nomes de arquivo e as recusas.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from nucleo import area as ar


class _SasFalso:
    def __init__(self, log="NOTE: ok", arquivos=None):
        self.log = log
        self.submetido = []
        self.arquivos = arquivos or []
        self.baixados = []

    def submit(self, codigo, results="TEXT"):
        self.submetido.append(codigo)
        return {"LOG": self.log}

    def dirlist(self, caminho):
        return list(self.arquivos)

    def download(self, local, remoto, overwrite=True):
        self.baixados.append((local, remoto))
        Path(local).parent.mkdir(parents=True, exist_ok=True)
        Path(local).write_text("CD_CAR;WKT\nAL-27;POLYGON((0 0))\n", encoding="utf-8")
        return {"Success": True}


ATRIBUIDA = ar.Area(caminho="/dados/geo/trabalho", atribuida=True)


# ============================================================
# ATRIBUICAO
# ============================================================

def test_sem_caminho_nao_e_erro():
    """
    A area e opcional. Sem ela a plataforma funciona como antes - so sem
    retomada e sem exportacao em partes.
    """
    resultado = ar.atribuir(_SasFalso(), "")

    assert not resultado.atribuida
    assert "nenhum caminho" in resultado.detalhe


def test_libref_confirmado_pelo_log():
    sas = _SasFalso(log=f"NOTE: ok\n{ar.MARCA}_RC=0")

    assert ar.atribuir(sas, "/dados/geo/trabalho").atribuida


def test_falha_de_atribuicao_devolve_o_motivo():
    """
    Pasta sem permissao e o caso comum, e a mensagem do SAS diz qual e -
    melhor repassa-la do que inventar uma nossa.
    """
    sas = _SasFalso(log="ERROR: Insufficient authorization to access /dados/geo")

    resultado = ar.atribuir(sas, "/dados/geo")

    assert not resultado.atribuida
    assert "Insufficient authorization" in resultado.detalhe


def test_aspa_no_caminho_e_escapada():
    """O caminho vem de campo de formulario e entra num literal do SAS."""
    sql = ar.sql_atribuir("/dados/o'brien")

    assert "o''brien" in sql


# ============================================================
# EXPORTACAO
# ============================================================

def test_exportacao_corta_por_numero_de_linhas():
    sql = ar.sql_exportar("glebas_wkt", "/dados/geo", "glebas", linhas_por_parte=1000)

    assert "firstobs=&primeira. obs=&ultima." in sql
    assert "/ 1000)" in sql


def test_cada_parte_leva_o_cabecalho():
    """
    Arquivo sem cabecalho nao se abre sozinho, e quem recebeu a parte 3
    nao tem a 1 para consultar.
    """
    assert "putnames=yes" in ar.sql_exportar("t", "/d", "base")


def test_nome_da_parte_e_ordenavel():
    """z3. faz parte_2 vir antes de parte_10, na tela e no gerenciador."""
    assert "z3." in ar.sql_exportar("t", "/d", "base")


@pytest.mark.parametrize("base", ["../escapa", "com espaco", "", "1comeca_com_digito", "a" * 50])
def test_base_invalida_e_recusada(base):
    """O nome vira arquivo no servidor; recusar e a unica defesa."""
    with pytest.raises(ar.AreaInvalida):
        ar.validar_base(base)


def test_dataset_invalido_e_recusado():
    with pytest.raises(ValueError):
        ar.sql_exportar("tabela; drop", "/d", "base")


def test_exportar_sem_area_atribuida_e_recusado():
    with pytest.raises(ar.AreaInvalida, match="nao esta atribuida"):
        ar.exportar(_SasFalso(), "t", ar.Area(caminho="", atribuida=False), "base")


def test_exportar_devolve_o_que_o_sas_gravou():
    """As contagens vem do log, e nao de uma conta nossa."""
    sas = _SasFalso(log=f"{ar.MARCA}_LINHAS=1200000\n{ar.MARCA}_PARTES=3")

    assert ar.exportar(sas, "glebas_wkt", ATRIBUIDA, "glebas") == {
        "linhas": 1200000,
        "partes": 3,
    }


def test_erro_na_exportacao_vira_mensagem():
    sas = _SasFalso(log="ERROR: Insufficient authorization to write")

    with pytest.raises(ar.AreaInvalida, match="Insufficient"):
        ar.exportar(sas, "t", ATRIBUIDA, "base")


# ============================================================
# PARTES
# ============================================================

def test_partes_sao_listadas_em_ordem():
    sas = _SasFalso(arquivos=["glebas_003.csv", "glebas_001.csv", "glebas_002.csv"])

    assert list(ar.listar_partes(sas, ATRIBUIDA, "glebas")["parte"]) == [1, 2, 3]


def test_arquivo_de_outra_exportacao_nao_entra():
    """Uma area compartilhada tem arquivo de mais de uma consulta."""
    sas = _SasFalso(arquivos=["glebas_001.csv", "outra_001.csv", "leiame.txt"])

    assert list(ar.listar_partes(sas, ATRIBUIDA, "glebas")["arquivo"]) == ["glebas_001.csv"]


def test_sem_base_lista_todas_as_exportacoes():
    sas = _SasFalso(arquivos=["glebas_001.csv", "outra_002.csv", "foto.png"])

    assert len(ar.listar_partes(sas, ATRIBUIDA)) == 2


def test_area_nao_atribuida_lista_vazio_sem_quebrar():
    assert ar.listar_partes(_SasFalso(), ar.Area("", False)).empty


# ============================================================
# DOWNLOAD
# ============================================================

def test_baixa_uma_parte(tmp_path):
    sas = _SasFalso()
    destino = tmp_path / "glebas_001.csv"

    ar.baixar(sas, ATRIBUIDA, "glebas_001.csv", destino)

    assert destino.exists()
    assert sas.baixados[0][1] == "/dados/geo/trabalho/glebas_001.csv"


@pytest.mark.parametrize("nome", ["../../etc/passwd", "sub/parte.csv", ".ssh"])
def test_nome_que_sai_da_area_e_recusado(nome, tmp_path):
    """
    O nome vem da lista da tela, mas a defesa fica aqui: uma lista
    manipulada nao pode virar leitura de arquivo arbitrario do servidor.
    """
    with pytest.raises(ar.AreaInvalida):
        ar.baixar(_SasFalso(), ATRIBUIDA, nome, tmp_path / "x.csv")


def test_download_sem_area_e_recusado(tmp_path):
    with pytest.raises(ar.AreaInvalida):
        ar.baixar(_SasFalso(), ar.Area("", False), "x_001.csv", tmp_path / "x.csv")


# ============================================================
# LIMPEZA
# ============================================================

def test_apagar_devolve_quantas_partes_saiu():
    sas = _SasFalso(arquivos=["glebas_001.csv", "glebas_002.csv"])

    assert ar.apagar_partes(sas, ATRIBUIDA, "glebas") == 2
    assert "fdelete" in sas.submetido[0]


def test_apagar_sem_partes_nao_submete_nada():
    sas = _SasFalso(arquivos=[])

    assert ar.apagar_partes(sas, ATRIBUIDA, "glebas") == 0
    assert sas.submetido == []
