"""
Mapeia o tipo de cada coluna usada como chave de juncao no modelo Audit.

Motivo: a etapa 2 falhou com

    ERROR: Expression using equals (=) has components that are of
    different data types.

O construtor visual do Enterprise Guide resolvia isso sozinho, inserindo
conversao quando os lados diferiam. Ao reescrever o SQL a mao, cada
divergencia de tipo vira erro em tempo de execucao - e sao mais de 20
juncoes nas seis etapas.

Ha um agravante especifico em NR_UNCO_OPR. O valor tem 17 digitos, acima
de 2^53, que e o limite de inteiro exato no numerico de 8 bytes do SAS.
Se essa coluna for numerica em algum lugar, ela ja esta perdendo digito
la, e o modelo precisa trata-la como texto de ponta a ponta.

Uso:
    python diagnostico/tipos_chaves.py
    python diagnostico/tipos_chaves.py --csv     grava saidas/tipos_chaves.csv
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

import pandas as pd
import saspy

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from nucleo import libnames  # noqa: E402

CONFIG = RAIZ / "sas_config.py"
SAIDAS = RAIZ / "saidas"


# Cada entrada: (library, tabela, [colunas de interesse])
# Sao as colunas que aparecem em ON ou WHERE nas seis etapas do modelo.
ALVOS: list[tuple[str, str, list[str]]] = [
    ("RESULTS", "TCOP183_TXT", [
        "NR_UNCO_OPR", "NRO_UNIC_OPR", "NRO_PROP",
        "COD_SITU_PROP", "COD_TIPO_PROP", "COD_LNCR", "CD_CLI",
    ]),
    ("RESULTS", "NR_UNCO_OPR", ["NR_UNCO_OPR"]),

    ("DB2COP", "TCOP142", ["NRO_PROP", "COD_BEM", "COD_MUNC"]),
    ("DB2COP", "TCOP117", [
        "NRO_PROP", "COD_FNLD_CRED", "COD_DEST_CRED", "COD_PROD",
        "COD_ITEM_FINC", "COD_MUNC", "COD_TIPO_ASTC", "COD_TECN",
    ]),
    ("DB2COP", "LCZC_GEO_EPRD_OBJ", ["NR_OBJ_NEG_CRD", "NR_UTZO_GER"]),

    ("DB2MCI", "IMOVEL_RURAL", ["F_BEM_COD"]),
    ("DB2MCI", "BEM", ["COD"]),
    ("DB2MCI", "CLIENTE", ["COD"]),
    ("DB2MCI", "END_CLI", ["CD_CLI", "CD_MUN", "CD_TIP_END"]),

    ("DB2MCO", "TMCO313", ["COD_FNLD_CRED"]),
    ("DB2MCO", "TMCO306", ["COD_DEST_CRED"]),
    ("DB2MCO", "TMCO185", ["COD_LNCR"]),
    ("DB2MCO", "TMCO158", ["COD_PROD", "COD_UNID_MEDI"]),
    ("DB2MCO", "TMCO139", ["COD_ITEM_FINC"]),
    ("DB2MCO", "TMCO424", ["COD_UNID_MEDI"]),

    ("DB2ARG", "MUN", ["CD_MUN", "CD_UF"]),
    ("DB2OPR", "CTR_OPR", ["NR_UNCO_CTR_OPR", "CD_EST_CDU"]),
    ("DB2GST", "EXEC", ["CD_CLI_BASE_CPTV", "CD_EXEC_SRVC_TCN"]),
    ("DB2GST", "REG_PFSL_EXEC", ["CD_EXEC_SRVC_TCN", "CD_UF_CNSL_PFSL"]),

    ("SIAGRO", "DIM_CD_MUN_BC", ["CD_MUN"]),
]


# Juncoes do modelo: (etapa, lado esquerdo, lado direito)
# Usado no relatorio final para apontar exatamente onde os tipos divergem.
JUNCOES = [
    ("02_base", ("RESULTS", "TCOP183_TXT", "NR_UNCO_OPR"), ("PARAM", "p_operacoes", "NR_UNCO_OPR")),

    ("03_imovel", ("RESULTS", "TCOP183_TXT", "NRO_PROP"), ("DB2COP", "TCOP142", "NRO_PROP")),
    ("03_imovel", ("DB2COP", "TCOP142", "COD_BEM"), ("DB2MCI", "IMOVEL_RURAL", "F_BEM_COD")),
    ("03_imovel", ("DB2COP", "TCOP142", "COD_MUNC"), ("SIAGRO", "DIM_CD_MUN_BC", "CD_MUN")),
    ("03_imovel", ("DB2COP", "TCOP142", "COD_BEM"), ("DB2MCI", "BEM", "COD")),

    ("04_itens", ("RESULTS", "TCOP183_TXT", "NRO_PROP"), ("DB2COP", "TCOP117", "NRO_PROP")),
    ("04_itens", ("DB2COP", "TCOP117", "COD_FNLD_CRED"), ("DB2MCO", "TMCO313", "COD_FNLD_CRED")),
    ("04_itens", ("DB2COP", "TCOP117", "COD_DEST_CRED"), ("DB2MCO", "TMCO306", "COD_DEST_CRED")),
    ("04_itens", ("RESULTS", "TCOP183_TXT", "COD_LNCR"), ("DB2MCO", "TMCO185", "COD_LNCR")),
    ("04_itens", ("DB2COP", "TCOP117", "COD_PROD"), ("DB2MCO", "TMCO158", "COD_PROD")),
    ("04_itens", ("DB2COP", "TCOP117", "COD_ITEM_FINC"), ("DB2MCO", "TMCO139", "COD_ITEM_FINC")),
    ("04_itens", ("DB2MCO", "TMCO158", "COD_UNID_MEDI"), ("DB2MCO", "TMCO424", "COD_UNID_MEDI")),
    ("04_itens", ("DB2COP", "TCOP117", "COD_MUNC"), ("DB2ARG", "MUN", "CD_MUN")),
    ("04_itens", ("RESULTS", "TCOP183_TXT", "CD_CLI"), ("DB2MCI", "CLIENTE", "COD")),
    ("04_itens", ("DB2COP", "TCOP117", "COD_TECN"), ("DB2MCI", "CLIENTE", "COD")),
    ("04_itens", ("RESULTS", "TCOP183_TXT", "NRO_UNIC_OPR"), ("DB2OPR", "CTR_OPR", "NR_UNCO_CTR_OPR")),

    ("05_atni", ("DB2COP", "TCOP117", "COD_TECN"), ("DB2GST", "EXEC", "CD_CLI_BASE_CPTV")),
    ("05_atni", ("DB2GST", "EXEC", "CD_EXEC_SRVC_TCN"), ("DB2GST", "REG_PFSL_EXEC", "CD_EXEC_SRVC_TCN")),
    ("05_atni", ("DB2COP", "TCOP117", "COD_TECN"), ("DB2MCI", "END_CLI", "CD_CLI")),
    ("05_atni", ("DB2MCI", "END_CLI", "CD_MUN"), ("DB2ARG", "MUN", "CD_MUN")),
    ("05_atni", ("DB2GST", "REG_PFSL_EXEC", "CD_UF_CNSL_PFSL"), ("DB2ARG", "MUN", "CD_UF")),

    ("06_glebas", ("RESULTS", "TCOP183_TXT", "NRO_PROP"), ("DB2COP", "LCZC_GEO_EPRD_OBJ", "NR_OBJ_NEG_CRD")),
]


def titulo(texto: str) -> None:
    print()
    print("=" * 78)
    print(texto)
    print("=" * 78)


def ler_tipos(sas, alvos) -> pd.DataFrame:
    """Consulta dictionary.columns para as tabelas de interesse."""
    condicoes = []

    for lib, tabela, colunas in alvos:
        lista = ", ".join(f"'{c.upper()}'" for c in colunas)
        condicoes.append(
            f"(libname = '{lib}' and memname = '{tabela}' and upcase(name) in ({lista}))"
        )

    codigo = f"""
    proc sql;
        create table work.analisa_tipos as
        select distinct libname, memname, name, type, length, format
          from dictionary.columns
         where {" or ".join(condicoes)}
         order by libname, memname, name;
    quit;
    """

    sas.submit(codigo, results="TEXT")

    return sas.sasdata2dataframe(table="analisa_tipos", libref="WORK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--servidor", default="ANL08")
    parser.add_argument("--csv", action="store_true", help="grava saidas/tipos_chaves.csv")
    args = parser.parse_args()

    titulo("TIPOS DAS CHAVES DE JUNCAO DO MODELO AUDIT")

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
        print("Atribuindo libraries...")
        libnames.atribuir_todas(sas, {})

        print("Lendo dictionary.columns (pode demorar em DB2)...")
        tipos = ler_tipos(sas, ALVOS)

        if tipos.empty:
            print("\nNenhuma coluna encontrada. As libraries atribuiram?")
            return 1

        # ---- catalogo ----
        titulo("COLUNAS")

        indice: dict[tuple[str, str, str], dict] = {}

        for _, linha in tipos.iterrows():
            chave = (
                str(linha["libname"]).upper(),
                str(linha["memname"]).upper(),
                str(linha["name"]).upper(),
            )
            indice[chave] = linha

            marca = ""

            if str(linha["type"]).lower().startswith("num") and int(linha["length"]) <= 8:
                marca = "  <-- numerico"

            print(
                f"  {chave[0]:9}.{chave[1]:20}.{chave[2]:20} "
                f"{str(linha['type']):5} len={int(linha['length']):<4}"
                f" fmt={str(linha['format'] or '-'):12}{marca}"
            )

        # ---- divergencias ----
        titulo("JUNCOES DO MODELO")

        problemas = 0

        for etapa, esquerda, direita in JUNCOES:
            if direita[0] == "PARAM":
                tipo_e = indice.get(esquerda, {}).get("type")
                if tipo_e is None:
                    print(f"  [?]      {etapa:10} {'.'.join(esquerda)} nao encontrada")
                    continue
                print(
                    f"  [PARAM]  {etapa:10} {'.'.join(esquerda):50} "
                    f"e {tipo_e}: o parametro precisa ser do mesmo tipo"
                )
                continue

            linha_e = indice.get(esquerda)
            linha_d = indice.get(direita)

            if linha_e is None or linha_d is None:
                faltou = esquerda if linha_e is None else direita
                print(f"  [?]      {etapa:10} nao achei {'.'.join(faltou)}")
                continue

            tipo_e = str(linha_e["type"]).lower()
            tipo_d = str(linha_d["type"]).lower()

            if tipo_e == tipo_d:
                continue

            problemas += 1
            print(f"  [DIFERE] {etapa:10}")
            print(f"             {'.'.join(esquerda):55} {tipo_e} len={int(linha_e['length'])}")
            print(f"             {'.'.join(direita):55} {tipo_d} len={int(linha_d['length'])}")

        # ---- precisao ----
        titulo("PRECISAO")

        for chave, linha in sorted(indice.items()):
            if not str(linha["type"]).lower().startswith("num"):
                continue

            if chave[2] in ("NR_UNCO_OPR", "NRO_UNIC_OPR", "NR_UNCO_CTR_OPR", "NRO_PROP"):
                print(
                    f"  ATENCAO {'.'.join(chave)} e numerica. Se os valores passarem"
                )
                print(
                    "          de 9.007.199.254.740.992 (2^53), ja estao perdendo"
                )
                print("          digito no proprio SAS.")

        # ---- veredito ----
        titulo("VEREDITO")

        if problemas == 0:
            print("Nenhuma divergencia de tipo entre os dois lados das juncoes.")
            print("O erro da etapa 2 vem do parametro; ver a linha [PARAM] acima.")
        else:
            print(f"{problemas} juncoes com tipos diferentes nos dois lados.")
            print("Cada uma precisa de conversao explicita no .sas da etapa.")

        if args.csv:
            SAIDAS.mkdir(exist_ok=True)
            destino = SAIDAS / "tipos_chaves.csv"
            tipos.to_csv(destino, index=False, encoding="utf-8-sig")
            print(f"\nCatalogo completo em {destino}")

        return 0

    finally:
        try:
            sas.endsas()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
