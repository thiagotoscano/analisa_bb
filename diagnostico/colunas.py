"""
Mostra os atributos das colunas de uma tabela, como o SAS os enxerga.

Serve para conferir o que a tela do catalogo esta usando para decidir o
tipo de cada filtro. O filtro segue a metadata: coluna numerica so aceita
numero, e coluna char aceita texto. Quando os dois discordam - o dado tem
letras mas a metadata diz numerico - e aqui que se descobre.

Le tambem uma amostra de valores, que e a unica forma de ver o que
realmente esta gravado.

Uso:
    python diagnostico/colunas.py DB2MCI.IMOVEL_RURAL
    python diagnostico/colunas.py DB2MCI.IMOVEL_RURAL --coluna CD_REG_CAR
    python diagnostico/colunas.py DB2MCI.IMOVEL_RURAL --amostra 20
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

import saspy

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from nucleo import catalogo, libnames  # noqa: E402
from nucleo.consulta import tipo_da_coluna  # noqa: E402

CONFIG = RAIZ / "sas_config.py"


def titulo(texto: str) -> None:
    print()
    print("=" * 78)
    print(texto)
    print("=" * 78)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tabela", help="no formato LIBREF.TABELA")
    parser.add_argument("--servidor", default="ANL08")
    parser.add_argument("--coluna", default="", help="olhar so uma coluna")
    parser.add_argument("--amostra", type=int, default=8, help="linhas de amostra")
    parser.add_argument(
        "--conjunto",
        default="padrao_dirag",
        help="conjunto de libnames a atribuir (padrao: padrao_dirag)",
    )
    args = parser.parse_args()

    if "." not in args.tabela:
        print("Informe no formato LIBREF.TABELA, por exemplo DB2MCI.IMOVEL_RURAL")
        return 1

    libref, tabela = args.tabela.split(".", 1)

    conjuntos = {c.nome: c for c in libnames.listar_conjuntos()}

    if args.conjunto not in conjuntos:
        print(f"Conjunto {args.conjunto!r} nao existe. Ha: {', '.join(conjuntos)}")
        return 1

    titulo(f"COLUNAS DE {libref.upper()}.{tabela.upper()}")

    usuario = input("Usuario SAS/OMR: ").strip()
    senha = getpass.getpass("Senha SAS/OMR: ")

    if not usuario or not senha:
        print("Usuario e senha sao obrigatorios.")
        return 1

    print("\nConectando...")

    try:
        sas = saspy.SASsession(
            cfgname=args.servidor,
            cfgfile=str(CONFIG),
            omruser=usuario,
            omrpw=senha,
            prompt=False,
        )
    except Exception as erro:
        print(f"\nFALHA AO ABRIR A SESSAO\n{type(erro).__name__}: {erro}")
        return 1

    try:
        print(f"Atribuindo {args.conjunto}...")
        relatorio = libnames.atribuir_todas(
            sas, {}, caminho=conjuntos[args.conjunto].caminho
        )

        ok = set(relatorio.loc[relatorio["situacao"] == "atribuida", "libref"])

        if libref.upper() not in ok:
            print(f"\n{libref.upper()} nao atribuiu com o conjunto {args.conjunto}.")
            print("Tente --conjunto padrao_dirag.")
            return 1

        colunas = catalogo.listar_colunas(sas, libref, tabela, forcar=True)

        if args.coluna:
            procurada = args.coluna.strip().upper()
            colunas = colunas[colunas["name"].astype(str).str.upper() == procurada]

            if colunas.empty:
                print(f"\nColuna {procurada} nao existe nesta tabela.")
                return 1

        titulo("METADATA")

        print(f"  {'coluna':32} {'tipo':6} {'tam':>5} {'formato':12} filtro na tela")
        print("  " + "-" * 74)

        for _, linha in colunas.iterrows():
            tipo_sas = str(linha["type"])
            formato = str(linha.get("format", "") or "")
            na_tela = tipo_da_coluna(tipo_sas, formato)

            marca = ""
            if tipo_sas.startswith("num"):
                marca = "  <- so aceita numero"

            print(
                f"  {str(linha['name']):32} {tipo_sas:6} "
                f"{int(linha['length']):>5} {formato:12} {na_tela}{marca}"
            )

        if args.amostra > 0:
            titulo(f"AMOSTRA - {args.amostra} linhas")

            nomes = [str(n) for n in colunas["name"]]

            dados = catalogo.extrair(
                sas, libref, tabela, colunas=nomes, limite=args.amostra
            )

            print(dados.to_string(index=False))

            titulo("O QUE ESTA GRAVADO")

            for nome in nomes:
                valores = dados[nome].dropna().astype(str)

                if valores.empty:
                    print(f"  {nome:32} sem valores na amostra")
                    continue

                tem_letra = valores.str.contains(r"[A-Za-z]").any()
                tipo_sas = str(
                    colunas.loc[colunas["name"] == nome, "type"].iloc[0]
                )

                aviso = ""
                if tem_letra and tipo_sas.startswith("num"):
                    aviso = "  <- CONTRADICAO: tem letra mas a metadata diz numerico"

                print(
                    f"  {nome:32} letras={'sim' if tem_letra else 'nao':3} "
                    f"metadata={tipo_sas}{aviso}"
                )

        return 0

    finally:
        try:
            sas.endsas()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
