"""
Servidores SAS conhecidos.

Um servidor so fica disponivel quando o endpoint IOM dele foi levantado e
a conexao, testada. Os demais aparecem na tela como em construcao,
desabilitados: e melhor mostrar que existem e falta dado do que escondê-los
ou deixar alguem escolher um que vai falhar com erro obscuro.

Para habilitar um servidor novo:
  1. descubra host e porta IOM (nas propriedades do App Server, no
     Enterprise Guide);
  2. acrescente o bloco correspondente em sas_config.py, que e o arquivo
     que o SASPy le;
  3. troque disponivel para True aqui.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Servidor:
    id: str
    nome: str
    host: str
    porta: int
    disponivel: bool
    nota: str = ""

    @property
    def endpoint(self) -> str:
        return f"{self.host}:{self.porta}" if self.host else "endpoint nao levantado"

    def __str__(self) -> str:
        return self.nome


SERVIDORES: tuple[Servidor, ...] = (
    Servidor(
        id="ANL08",
        nome="SASApp_ANL08",
        host="sasanlapp8.intranet.bb.com.br",
        porta=8591,
        disponivel=True,
        nota="validado — sessao confirmada em ppa1sas00041",
    ),
    Servidor(
        id="ANL06",
        nome="SASApp_ANL06",
        host="",
        porta=0,
        disponivel=False,
        nota=(
            "em construcao — e onde o projeto audit_captura_dados.egp roda "
            "hoje, mas o endpoint IOM nunca foi levantado. As fontes do "
            "modelo Audit ja foram confirmadas no ANL08, entao nao ha "
            "urgencia."
        ),
    ),
)


def disponiveis() -> list[Servidor]:
    return [s for s in SERVIDORES if s.disponivel]


def em_construcao() -> list[Servidor]:
    return [s for s in SERVIDORES if not s.disponivel]


def por_id(id_: str) -> Servidor | None:
    return next((s for s in SERVIDORES if s.id == id_), None)


def padrao() -> Servidor:
    """O primeiro disponivel; hoje, o ANL08."""
    prontos = disponiveis()

    if not prontos:
        raise RuntimeError(
            "Nenhum servidor disponivel. Levante o endpoint IOM de pelo menos "
            "um e habilite-o em nucleo/servidores.py."
        )

    return prontos[0]
