"""
Os programas que a plataforma executa, para consulta na tela.

Nada aqui e transcricao: cada item vem do arquivo .sas ou da funcao que
monta o codigo de verdade, com nomes de exemplo no lugar dos que a pessoa
escolheria. Uma copia envelheceria sem ninguem notar.

Nenhuma senha aparece: o modelo das conexoes opcionais e mostrado com os
marcadores ($oracle_password), nunca preenchido.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from nucleo import area, catalogo, hive, libnames, oracle


RAIZ = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Programa:
    titulo: str
    explicacao: str
    codigo: str
    linguagem: str = "sql"


def conexao() -> list[Programa]:
    """O que roda entre o clique em Conectar e a sessao pronta."""
    programas = [
        Programa(
            "Sessão no servidor SAS",
            "Arquivo `sas_config.py`, lido pelo SASPy: endereço, porta IOM e "
            "Java. Usuário e senha vão à parte, só na hora de conectar.",
            (RAIZ / "sas_config.py").read_text(encoding="utf-8"),
            "python",
        ),
    ]

    for conjunto in libnames.listar_conjuntos():
        programas.append(
            Programa(
                f"Libraries: {conjunto.nome} ({conjunto.librefs})",
                f"Arquivo `sas/libnames/{conjunto.caminho.name}`. "
                f"{conjunto.descricao}",
                conjunto.caminho.read_text(encoding="utf-8"),
            )
        )

    programas += [
        Programa(
            "Libraries: conexões opcionais",
            "Arquivo `sas/libnames/conexoes_opcionais.sas.tmpl`. Os marcadores "
            "com `$` são preenchidos com o que está em Configurações; bloco sem "
            "senha (ou ticket) não é enviado.",
            libnames.ARQUIVO_OPCIONAIS.read_text(encoding="utf-8"),
        ),
        Programa(
            "Atribuição de cada library",
            "Cada `libname` é enviado sozinho e conferido com `libref()`.",
            libnames.sql_atribuir("DB2COP", "libname DB2COP <opções do conjunto>;"),
        ),
        Programa(
            "Área de trabalho",
            "Só roda quando há uma área informada em Configurações.",
            area.sql_atribuir("/caminho/da/area"),
        ),
        Programa(
            "Inventário de libraries",
            "Última etapa da conexão.",
            catalogo.sql_inventario(),
        ),
    ]

    return programas


def consultas() -> list[Programa]:
    """O que o Explorador de Dados envia ao SAS, ao Oracle e ao Hive."""
    return [
        Programa(
            "SAS: tabelas de uma library",
            "Botões **Carregar** e **Reler**.",
            catalogo.sql_tabelas("LIBRARY"),
        ),
        Programa(
            "SAS: colunas de uma tabela",
            "Botão **Ler colunas**.",
            catalogo.sql_colunas("LIBRARY", "TABELA"),
        ),
        Programa(
            "SAS: contagem de registros",
            "Botão **Estimar volume**. O `where` vem dos filtros da tela.",
            catalogo.sql_contagem("LIBRARY", "TABELA", "COLUNA = 1"),
        ),
        Programa(
            "Oracle: tabelas e visões do schema",
            "Catálogo do próprio Oracle, por pass-through.",
            oracle.sql_tabelas("ORASIG"),
        ),
        Programa(
            "Oracle: colunas de uma tabela",
            "Mostra também as colunas que a LIBNAME omite, como geometria.",
            oracle.sql_colunas("ORASIG", "TABELA"),
        ),
        Programa(
            "Oracle: consulta com geometria",
            "Converte para WKT no banco, em fatias, e reúne no SAS.",
            oracle.montar_passagem(
                "ORASIG", "TABELA",
                ["CODIGO", "SDO_UTIL.TO_WKTGEOMETRY(GEOMETRIA) AS GEOMETRIA_WKT"],
                "resultado_oracle", limite=100,
            ),
        ),
        Programa(
            "Hive: schemas", "Botão **Ler os schemas do Hive**.",
            hive.sql_databases("HIVEM4E"),
        ),
        Programa(
            "Hive: tabelas de um schema", "Botão **Ler tabelas**.",
            hive.sql_tabelas("HIVEM4E", "schema_exemplo"),
        ),
        Programa(
            "Hive: colunas de uma tabela", "Botão **Ler colunas**.",
            hive.sql_colunas("HIVEM4E", "schema_exemplo", "tabela"),
        ),
        Programa(
            "Hive: consulta", "Botão **Consultar no Hive**.",
            hive.sql_consulta("HIVEM4E", "schema_exemplo", "tabela"),
        ),
        Programa(
            "Exportação em partes",
            "Grava o resultado em CSVs na área de trabalho do servidor.",
            area.sql_exportar("RESULTADO", "/caminho/da/area", "resultado"),
        ),
    ]
