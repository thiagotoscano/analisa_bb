"""
Versao da plataforma. O historico do que mudou esta em CHANGELOG.md.

Ao publicar: mudar aqui, abrir a entrada no CHANGELOG e criar a tag v<versao>.

Tambem percebe quando os arquivos foram atualizados com o app aberto. O
app.py e relido a cada clique, mas os modulos de nucleo/ ficam na memoria:
o processo passa a misturar duas versoes e quebra com um AttributeError
que nao diz nada a quem usa. Aconteceu na atualizacao para a 1.2.0.

Este modulo nao importa nenhum outro de nucleo/: ele precisa funcionar
justamente quando os outros estao misturados.
"""

from pathlib import Path

VERSAO = "1.2.2"


def _retrato() -> tuple:
    """Nome, data e tamanho de cada arquivo de nucleo/."""
    return tuple(
        (a.name, a.stat().st_mtime_ns, a.stat().st_size)
        for a in sorted(Path(__file__).resolve().parent.glob("*.py"))
    )


_AO_ABRIR = _retrato()


def atualizado_com_o_app_aberto() -> bool:
    try:
        return _retrato() != _AO_ABRIR
    except OSError:
        # um arquivo sumiu entre listar e ler: ha uma atualizacao em curso
        return True
