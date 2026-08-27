from pathlib import Path
import getpass
import saspy

pasta = Path(__file__).resolve().parent

usuario = input("Usuário SAS/OMR: ").strip()
senha = getpass.getpass("Senha SAS/OMR: ")

print()
print("Conectando ao SASApp_ANL08...")
print("Host: sasanlapp8.intranet.bb.com.br")
print("Porta: 8591")
print()

try:
    sas = saspy.SASsession(
        cfgname="ANL08",
        cfgfile=str(pasta / "sas_config.py"),
        omruser=usuario,
        omrpw=senha,
        prompt=False,
    )

    print()
    print("CONEXÃO SAS ESTABELECIDA")
    print()

    resultado = sas.submit(
        r"""
        %put NOTE: TESTE SASPY INICIADO;
        %put NOTE: HOST=&SYSHOSTNAME;
        %put NOTE: USER=&SYSUSERID;
        %put NOTE: VERSION=&SYSVLONG;

        proc sql;
            select
                libname,
                engine,
                path
            from dictionary.libnames
            order by libname;
        quit;
        """,
        results="TEXT",
    )

    print("--- LOG SAS ---")
    print(resultado.get("LOG", ""))

    print("--- RESULTADO ---")
    print(resultado.get("LST", ""))

    sas.endsas()

except Exception as erro:
    print()
    print("FALHA NA CONEXÃO")
    print("Tipo:", type(erro).__name__)
    print("Descrição:", str(erro))
    print()
    raise