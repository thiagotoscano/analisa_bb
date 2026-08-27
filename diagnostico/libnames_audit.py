"""
Verifica se as libraries e tabelas exigidas pelo modelo Audit resolvem a
partir de um App Server especifico.

Responde a questao em aberto da fase 0: o projeto Enterprise Guide
audit_captura_dados.egp roda no SASApp_ANL06, mas a conexao validada em
Python e o SASApp_ANL08. Antes de converter o modelo e preciso saber se as
mesmas fontes estao acessiveis pelo servidor ja validado.

O mapeamento abaixo nao foi digitado a mao: foi extraido das clausulas FROM
e JOIN dos logs de execucao gravados dentro do proprio .egp.

Uso:
    python diagnostico/libnames_audit.py
    python diagnostico/libnames_audit.py --servidor ANL08
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

import saspy


RAIZ = Path(__file__).resolve().parent.parent
CONFIG = RAIZ / "sas_config.py"


# ============================================================
# FONTES EXIGIDAS PELO MODELO AUDIT
# Extraido de audit_captura_dados.egp (clausulas FROM/JOIN dos logs).
# ============================================================

LIBNAMES_DB2 = [
    "DB2ARG",
    "DB2COP",
    "DB2GST",
    "DB2MCI",
    "DB2MCO",
    "DB2OPR",
    "DB2RCO",
]

LIBNAMES_DIRETORIO = {
    "DICRE": "/dados/sasdados/dicre/intancredito/intelcredito/publico",
    "RESULTS": "/dados/sasdados/paa7ddfb/interno/Results",
    "SIAGRO": "/dados/dirag/_utl_cron/_utl_cron/_tabelas_uteis",
}

TABELAS = [
    ("DB2ARG", "MUN"),
    ("DB2COP", "LCZC_GEO_EPRD_OBJ"),
    ("DB2COP", "TCOP142"),
    ("DB2GST", "EXEC"),
    ("DB2GST", "REG_PFSL_EXEC"),
    ("DB2MCI", "BEM"),
    ("DB2MCI", "CLIENTE"),
    ("DB2MCI", "END_CLI"),
    ("DB2MCI", "IMOVEL_RURAL"),
    ("DB2MCO", "TMCO139"),
    ("DB2MCO", "TMCO158"),
    ("DB2MCO", "TMCO424"),
    ("DB2OPR", "CTR_OPR"),
    ("DB2RCO", "CDL_RRL"),
    ("DB2RCO", "MSG"),
    ("RESULTS", "NR_UNCO_OPR"),
    ("RESULTS", "TCOP183_TXT"),
    ("SIAGRO", "DIM_CD_MUN_BC"),
]


def titulo(texto: str) -> None:
    print()
    print("=" * 70)
    print(texto)
    print("=" * 70)


def atribuir(sas, libref: str, comando: str) -> tuple[bool, str]:
    """
    Atribui uma library isolada e devolve o resultado.

    A atribuicao e feita uma por vez, de proposito: no programa atual todas
    as libnames sao submetidas em bloco e um unico ERROR derruba a sessao
    inteira. Com permissoes diferentes por usuario, falha parcial e o caso
    normal, nao a excecao.
    """
    codigo = f"""
    {comando}
    %let analisa_rc = %sysfunc(libref({libref}));
    %put ANALISA_LIB={libref} RC=&analisa_rc;
    """

    log = sas.submit(codigo, results="TEXT").get("LOG", "")
    atribuida = f"ANALISA_LIB={libref} RC=0" in log

    motivo = ""
    if not atribuida:
        for linha in log.splitlines():
            if linha.strip().startswith("ERROR"):
                motivo = linha.strip()[:110]
                break
        if not motivo:
            motivo = "nao atribuida (sem ERROR explicito no log)"

    return atribuida, motivo


def testar_tabela(sas, libref: str, tabela: str) -> tuple[bool, str]:
    """
    Abre a tabela sem ler observacoes. Confirma existencia e permissao de
    leitura sem trafegar dados.
    """
    codigo = f"""
    %let analisa_existe = %sysfunc(exist({libref}.{tabela}));
    %put ANALISA_TAB={libref}.{tabela} EXISTE=&analisa_existe;

    %if &analisa_existe = 1 %then %do;
        data _null_;
            set {libref}.{tabela}(obs=0);
        run;
        %put ANALISA_LEITURA={libref}.{tabela} RC=&syserr;
    %end;
    """

    log = sas.submit(codigo, results="TEXT").get("LOG", "")

    if f"ANALISA_TAB={libref}.{tabela} EXISTE=1" not in log:
        return False, "nao encontrada"

    if f"ANALISA_LEITURA={libref}.{tabela} RC=0" in log:
        return True, ""

    for linha in log.splitlines():
        if linha.strip().startswith("ERROR"):
            return False, linha.strip()[:110]

    return False, "leitura recusada"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--servidor",
        default="ANL08",
        help="nome da configuracao em sas_config.py (padrao: ANL08)",
    )
    args = parser.parse_args()

    titulo(f"FONTES DO MODELO AUDIT NO SERVIDOR {args.servidor}")

    if not CONFIG.exists():
        print(f"Configuracao nao encontrada: {CONFIG}")
        return 1

    usuario = input("Usuario SAS/OMR: ").strip()
    senha = getpass.getpass("Senha SAS/OMR: ")

    if not usuario or not senha:
        print("Usuario e senha sao obrigatorios.")
        return 1

    print()
    print("Conectando...")

    try:
        sas = saspy.SASsession(
            cfgname=args.servidor,
            cfgfile=str(CONFIG),
            omruser=usuario,
            omrpw=senha,
            prompt=False,
        )
    except Exception as erro:
        print()
        print("FALHA AO ABRIR A SESSAO")
        print(f"{type(erro).__name__}: {erro}")
        return 1

    falhas = 0

    try:
        info = sas.submit(
            "%put ANALISA_HOST=&SYSHOSTNAME; %put ANALISA_VER=&SYSVLONG;",
            results="TEXT",
        ).get("LOG", "")

        for linha in info.splitlines():
            if "ANALISA_HOST=" in linha or "ANALISA_VER=" in linha:
                print(linha.strip())

        # ---- libraries ----
        titulo("ATRIBUICAO DAS LIBRARIES")

        atribuidas: set[str] = set()

        for libref in LIBNAMES_DB2:
            comando = (
                f"libname {libref} db2 database=bdb2p04 "
                f"schema={libref} authdomain=DB2SAGRO;"
            )
            ok, motivo = atribuir(sas, libref, comando)

            if ok:
                atribuidas.add(libref)
                print(f"  [OK]     {libref:10} db2 / DB2SAGRO")
            else:
                falhas += 1
                print(f"  [FALHOU] {libref:10} {motivo}")

        for libref, caminho in LIBNAMES_DIRETORIO.items():
            ok, motivo = atribuir(sas, libref, f'libname {libref} "{caminho}";')

            if ok:
                atribuidas.add(libref)
                print(f"  [OK]     {libref:10} {caminho}")
            else:
                falhas += 1
                print(f"  [FALHOU] {libref:10} {motivo}")

        # ---- tabelas ----
        titulo("LEITURA DAS TABELAS")

        for libref, tabela in TABELAS:
            if libref not in atribuidas:
                print(f"  [PULADA] {libref}.{tabela} (library nao atribuida)")
                continue

            ok, motivo = testar_tabela(sas, libref, tabela)

            if ok:
                print(f"  [OK]     {libref}.{tabela}")
            else:
                falhas += 1
                print(f"  [FALHOU] {libref}.{tabela} -> {motivo}")

        # ---- veredito ----
        titulo("VEREDITO")

        total = len(LIBNAMES_DB2) + len(LIBNAMES_DIRETORIO) + len(TABELAS)

        if falhas == 0:
            print(f"Todas as {total} fontes do modelo Audit resolvem em {args.servidor}.")
            print("A conversao do modelo pode usar este servidor.")
        else:
            print(f"{falhas} de {total} fontes falharam em {args.servidor}.")
            print()
            print("Cada falha e uma de tres coisas:")
            print("  - a fonte nao existe neste App Server;")
            print("  - existe, mas o usuario nao tem permissao;")
            print("  - o authdomain DB2SAGRO nao esta configurado aqui.")
            print()
            print("Leve o resultado a infra SAS antes de decidir o servidor")
            print("do modelo. Rodar o mesmo teste no ANL06 separa as tres.")

    finally:
        try:
            sas.endsas()
        except Exception:
            pass

    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
