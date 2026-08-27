from __future__ import annotations

import getpass
import socket
import sys
import traceback
from pathlib import Path

import saspy


# ============================================================
# CONFIGURAÇÃO
# ============================================================

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = RAIZ / "sas_config.py"

HOST = "sasanlapp8.intranet.bb.com.br"
PORTA = 8591


# ============================================================
# TESTE DE REDE
# ============================================================

def testar_rede() -> bool:
    print()
    print("=" * 70)
    print("TESTE DE REDE")
    print("=" * 70)

    try:
        ip = socket.gethostbyname(HOST)

        print(f"Host:  {HOST}")
        print(f"IP:    {ip}")
        print(f"Porta: {PORTA}")

    except Exception as erro:
        print()
        print("Falha na resolução DNS:")
        print(erro)

        return False

    try:
        with socket.create_connection(
            (HOST, PORTA),
            timeout=10,
        ):
            print()
            print("Conexão TCP: OK")

        return True

    except Exception as erro:
        print()
        print("Falha na conexão TCP:")
        print(erro)

        return False


# ============================================================
# TESTE SAS
# ============================================================

def conectar_sas(usuario: str, senha: str):
    print()
    print("=" * 70)
    print("CONEXÃO SASPY VIA IOM")
    print("=" * 70)

    print()
    print(f"Configuração: {CONFIG}")
    print(f"Servidor:     {HOST}")
    print(f"Porta:        {PORTA}")
    print("Credenciais:  OMR")
    print()

    sas = saspy.SASsession(
        cfgname="ANL08",
        cfgfile=str(CONFIG),

        # Mesmo na conexão direta ao Object Spawner,
        # o método IOM do SASPy espera credenciais OMR.
        omruser=usuario,
        omrpw=senha,

        prompt=False,
    )

    return sas


# ============================================================
# PROGRAMA SAS DE TESTE
# ============================================================

def executar_diagnostico(sas) -> dict:
    programa = r"""
        options nosyntaxcheck;

        %put NOTE: ===============================================;
        %put NOTE: CONEXAO SASPY ESTABELECIDA;
        %put NOTE: HOST SAS    = &SYSHOSTNAME;
        %put NOTE: USUARIO SAS = &SYSUSERID;
        %put NOTE: VERSAO SAS  = &SYSVLONG;
        %put NOTE: ===============================================;

        proc sql;
            create table work.py_libraries as
            select
                libname,
                engine,
                path
            from dictionary.libnames
            order by libname;
        quit;

        proc print data=work.py_libraries noobs;
        run;
    """

    return sas.submit(
        programa,
        results="TEXT",
    )


# ============================================================
# TRANSFERÊNCIA PARA PANDAS
# ============================================================

def transferir_para_pandas(sas) -> None:
    print()
    print("=" * 70)
    print("TRANSFERÊNCIA SAS PARA PANDAS")
    print("=" * 70)

    dataframe = sas.sasdata2dataframe(
        table="py_libraries",
        libref="WORK",
    )

    print()
    print(dataframe.to_string(index=False))

    saidas = RAIZ / "saidas"
    saidas.mkdir(exist_ok=True)
    destino = saidas / "libraries_anl08.csv"

    dataframe.to_csv(
        destino,
        index=False,
        encoding="utf-8-sig",
    )

    print()
    print(f"Arquivo criado: {destino}")


# ============================================================
# PRINCIPAL
# ============================================================

def main() -> int:
    print("=" * 70)
    print("TESTE FINAL SASPY - SASAPP_ANL08")
    print("=" * 70)

    print()
    print(f"Python: {sys.executable}")
    print(f"SASPy:  {saspy.__version__}")
    print(f"Config: {CONFIG}")

    if not CONFIG.exists():
        print()
        print("Arquivo sas_config.py não encontrado.")

        return 1

    if not testar_rede():
        return 2

    print()
    usuario = input("Usuário SAS/OMR: ").strip()
    senha = getpass.getpass("Senha SAS/OMR: ")

    if not usuario:
        print("Usuário não informado.")
        return 3

    if not senha:
        print("Senha não informada.")
        return 3

    sas = None

    try:
        sas = conectar_sas(
            usuario=usuario,
            senha=senha,
        )

        print()
        print("SESSÃO SAS CRIADA COM SUCESSO.")

        resultado = executar_diagnostico(sas)

        print()
        print("=" * 70)
        print("LOG SAS")
        print("=" * 70)
        print(resultado.get("LOG", ""))

        print()
        print("=" * 70)
        print("RESULTADO SAS")
        print("=" * 70)
        print(resultado.get("LST", ""))

        transferir_para_pandas(sas)

        print()
        print("=" * 70)
        print("TESTE CONCLUÍDO COM SUCESSO")
        print("=" * 70)

        return 0

    except Exception as erro:
        print()
        print("=" * 70)
        print("FALHA NO TESTE")
        print("=" * 70)

        print()
        print("Tipo:", type(erro).__name__)
        print("Descrição:", str(erro))

        print()
        print("--- TRACEBACK ---")
        traceback.print_exc()

        return 4

    finally:
        if sas is not None:
            try:
                print()
                print("Encerrando sessão SAS...")
                sas.endsas()
                print("Sessão SAS encerrada.")

            except Exception as erro:
                print()
                print("Falha ao encerrar a sessão:")
                print(erro)


if __name__ == "__main__":
    raise SystemExit(main())