from __future__ import annotations


def sas_quote(value: str) -> str:
    """Escapa texto para uso seguro em literal SAS entre aspas simples."""
    return (value or '').replace("'", "''")


def build_libnames_program(
    db2_user: str = '',
    db2_password: str = '',
    exporta_user: str = '',
    exporta_password: str = '',
    silo_user: str = '',
    silo_password: str = '',
) -> str:
    """Gera o programa THIAGO LIBNAMES sem persistir credenciais."""

    optional = []

    if db2_user and db2_password:
        optional.append(f"""
libname DB2I1481 db2
    user='{sas_quote(db2_user)}'
    password='{sas_quote(db2_password)}'
    database=bdb2p04
    schema=DB2I1481;
""")

    if exporta_user and exporta_password:
        optional.append(f"""
libname EXPORTA postgres
    server='172.20.0.183'
    port=5432
    database='siagro'
    schema='bi'
    user='{sas_quote(exporta_user)}'
    password='{sas_quote(exporta_password)}'
    dbconinit="set client_encoding to 'LATIN1'";
""")

    if silo_user and silo_password:
        optional.append(f"""
libname SILO postgres
    server='dirag.intranet.bb.com.br'
    port=5432
    database='silo'
    schema='bi'
    user='{sas_quote(silo_user)}'
    password='{sas_quote(silo_password)}'
    readbuff=10000
    conopts='UseServerSidePrepare=1;UseDeclareFetch=1;Fetch=10000';
""")

    return r"""
options compress=yes reuse=yes fullstimer;

%let raiz=/dados/sasdados/paa7ddfb;

libname PEC      "&raiz/interno/PEC";
libname BACKUP   "&raiz/interno/BACKUP";
libname EXTERNO  "&raiz/interno/Data_Externos";
libname GEO      "&raiz/interno/Geo";
libname RESULTS  "&raiz/interno/Results";
libname GERAL    "&raiz/interno/Geral";
libname TESTE    "/sasdados/paa7ddfb/interno/Teste";
libname ASC      "&raiz/interno/ASC";

libname AUTEIS   "/dados/dirag/_utl_cron/_utl_cron/_tabelas_uteis";
libname SIAGRO   "/dados/dirag/_utl_cron/_utl_cron/_tabelas_uteis";
libname BDADOS   "/dados/dirag/_utl_cron/_utl_cron/b_dados";
libname DICRE    "/dados/sasdados/dicre/intancredito/intelcredito/publico";
libname AUXILIAR "/dados/publica/b_auxiliar";
libname BBDLC    "/dados/dirag/geinf/infororcam/publico/bbdlc";
libname ARQUIVO  "/dados/dirag/siagro/arquivo";
libname OPR      "/dados/dirag/opr";
libname BACKUP2  "/dados/dirag/backup";
libname SAFRA    "/dados/dirag/siagro/safra";
libname SALDO    "/dados/dirag/siagro/saldo";
libname D5H      "/dados/dirag/siagro/d5h";

%macro lib_db2(lista);
    %local i nome;
    %let i=1;
    %let nome=%scan(&lista,&i);
    %do %while(%superq(nome) ne);
        libname &nome db2 database=bdb2p04 schema=&nome authdomain=DB2SAGRO;
        %let i=%eval(&i+1);
        %let nome=%scan(&lista,&i);
    %end;
%mend;

%lib_db2(
DB2DWH DB2MCI DB2OBT DB2MST DB2IDA DB2XER DB2MCO DB2ARG
DB2ANC DB2APG DB2SMI DB2D1D DB2D1J DB2BAC DB2REN DB2PRD
DB2D4D DB2IEC DB2M4E DB2CLC DB2REC DB2ARH DB2UOR DB2GTD
DB2RTA DB2DTM DB2COP DB2GST DB2CNF DB2REL DB2ARC DB2CDR
DB2RCA DB2OPR DB2GRT DB2SCRED DB2ALS DB2CFC DB2ITF DB2PRO
DB2AGR DB2D5H
);
""" + "\n".join(optional) + r"""

/* Inventarios auxiliares usados pelo aplicativo. */
proc sql;
    create table work.py_libraries as
    select libname, engine, path
    from dictionary.libnames
    order by libname;
quit;
"""


def tables_program(libname: str) -> str:
    lib = sas_quote(libname.upper())
    return f"""
proc sql;
    create table work.py_tables as
    select libname, memname, memtype, nobs, nvar
    from dictionary.tables
    where libname='{lib}'
    order by memname;
quit;
"""


def columns_program(libname: str, member: str) -> str:
    lib = sas_quote(libname.upper())
    mem = sas_quote(member.upper())
    return f"""
proc sql;
    create table work.py_columns as
    select libname, memname, varnum, name, type, length, format, informat, label
    from dictionary.columns
    where libname='{lib}' and memname='{mem}'
    order by varnum;
quit;
"""


def files_program(path: str) -> str:
    p = sas_quote(path)
    return f"""
filename py_dir '{p}';
data work.py_files;
    length name $512 full_path $2048 kind $12;
    did=dopen('py_dir');
    if did <= 0 then do;
        name='ERRO: diretorio inacessivel';
        full_path='{p}';
        kind='ERROR';
        output;
        stop;
    end;
    do i=1 to dnum(did);
        name=dread(did,i);
        full_path=cats('{p}/',name);
        rc=filename('py_item',full_path);
        item_did=dopen('py_item');
        if item_did > 0 then do;
            kind='DIR';
            rc2=dclose(item_did);
        end;
        else kind='FILE';
        rc=filename('py_item');
        output;
    end;
    rc=dclose(did);
    keep name full_path kind;
run;
filename py_dir clear;
"""
