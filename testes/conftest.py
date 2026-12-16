"""Nenhum teste pode ler nem gravar as configuracoes reais de quem o roda."""

import pytest


@pytest.fixture(autouse=True)
def pasta_de_configuracoes(tmp_path, monkeypatch):
    pasta = tmp_path / "configuracoes"
    monkeypatch.setenv("ANALISA_CONFIG", str(pasta))
    monkeypatch.delenv("ANALISA_AREA", raising=False)
    monkeypatch.delenv("SAS_USER", raising=False)
    return pasta
