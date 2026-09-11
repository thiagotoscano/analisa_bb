"""
Formatos de arquivo para download.

O app baixava tudo em um formato so: virgula como separador, ponto
decimal, UTF-8 com BOM. O BOM resolvia os acentos no Excel, mas a virgula
nao - no Excel em portugues o separador de lista e o ponto e virgula,
entao o arquivo abria com todas as colunas espremidas em uma so. E
1234.56 virava texto, ou 123456, conforme a configuracao da maquina.

Sao dois publicos diferentes e nao da para servir os dois com um arquivo:

  brasileiro     ; e virgula decimal    abre com duplo clique no Excel
  internacional  , e ponto decimal      e o que pandas e R esperam

O BOM fica nos dois. Sem ele o Excel le UTF-8 como ANSI e todo acento
vira caractere estranho - e a lista de libraries do banco e cheia de
descricao acentuada.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Formato:
    id: str
    rotulo: str
    extensao: str
    mime: str
    separador: str
    decimal: str
    ajuda: str

    @property
    def nome_no_menu(self) -> str:
        return f"{self.rotulo} ({self.separador!r})" if self.separador else self.rotulo


BRASILEIRO = Formato(
    id="csv_br",
    rotulo="CSV brasileiro",
    extensao="csv",
    mime="text/csv",
    separador=";",
    decimal=",",
    ajuda="Abre direto no Excel em português, sem diálogo de importação.",
)

INTERNACIONAL = Formato(
    id="csv_int",
    rotulo="CSV internacional",
    extensao="csv",
    mime="text/csv",
    separador=",",
    decimal=".",
    ajuda="Ponto decimal e vírgula como separador: o que pandas, R e a maioria das ferramentas esperam.",
)

FORMATOS = (BRASILEIRO, INTERNACIONAL)

PADRAO = BRASILEIRO


def por_id(id_: str) -> Formato:
    return next((f for f in FORMATOS if f.id == id_), PADRAO)


def converter(dados: pd.DataFrame, formato: Formato = PADRAO) -> bytes:
    """
    O arquivo pronto para download.

    utf-8-sig grava o BOM. Nao e enfeite: e o que faz o Excel reconhecer
    UTF-8 em vez de assumir a codificacao do sistema.
    """
    texto = dados.to_csv(
        index=False,
        sep=formato.separador,
        decimal=formato.decimal,
    )

    return texto.encode("utf-8-sig")


def nome_arquivo(base: str, formato: Formato = PADRAO) -> str:
    """Nome limpo, com a extensao do formato."""
    limpo = "".join(c if c.isalnum() or c in "._-" else "_" for c in base).strip("_")

    return f"{limpo or 'dados'}.{formato.extensao}"
