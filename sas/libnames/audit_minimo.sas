/* @descricao: so o que o modelo Audit usa - conecta rapido */

/* =====================================================================
   AUDIT MINIMO - 9 libraries
   ---------------------------------------------------------------------
   Subconjunto de padrao_dirag.sas com exatamente as fontes que o modelo
   audit_captura consome. Todas confirmadas no ANL08 por
   diagnostico/libnames_audit.py.

   Existe por causa do tempo: o padrao atribui 76 libraries, uma a uma,
   e a maior parte nao tem nada a ver com o Audit. Para rodar o modelo
   ou trabalhar nas suas tabelas, este conjunto poupa a espera.

   Para navegar o catalogo inteiro, use padrao_dirag.sas.
   ===================================================================== */

options compress=yes reuse=yes;

%let raiz = /dados/sasdados/paa7ddfb;
%let cron = /dados/dirag/_utl_cron/_utl_cron;


/* --- diretorio --- */

libname RESULTS  "&raiz/interno/Results";
libname SIAGRO   "&cron/_tabelas_uteis";


/* --- DB2, credencial via AUTHDOMAIN --- */

libname DB2ARG   db2 database=bdb2p04 schema=DB2ARG   authdomain=DB2SAGRO;
libname DB2COP   db2 database=bdb2p04 schema=DB2COP   authdomain=DB2SAGRO;
libname DB2GST   db2 database=bdb2p04 schema=DB2GST   authdomain=DB2SAGRO;
libname DB2MCI   db2 database=bdb2p04 schema=DB2MCI   authdomain=DB2SAGRO;
libname DB2MCO   db2 database=bdb2p04 schema=DB2MCO   authdomain=DB2SAGRO;
libname DB2OPR   db2 database=bdb2p04 schema=DB2OPR   authdomain=DB2SAGRO;
libname DB2RCO   db2 database=bdb2p04 schema=DB2RCO   authdomain=DB2SAGRO;
