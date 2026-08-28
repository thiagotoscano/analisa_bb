/* @descricao: catalogo completo da area - 76 libraries */

/* =====================================================================
   PADRAO DIRAG - atribuicao de libraries
   ---------------------------------------------------------------------
   Artefato versionado. Substitui a lista que era digitada a mao dentro
   de sas_programs.py.

   Origem: uniao entre o programa THIAGO LIBNAMES ja usado pelo app e a
   task PADRAO_LIBNAMES_24_07_25 do projeto audit_captura_dados.egp.
   A uniao acrescentou 11 libraries DB2 que faltavam no app, entre elas
   DB2RCO, usada em 4 tabelas pelo modelo Audit.

   SEGREDOS
   Este arquivo nao contem e nao deve conter senha. As libraries DB2
   resolvem credencial pelo AUTHDOMAIN=DB2SAGRO, do lado do servidor.
   As conexoes que exigem usuario e senha - DB2I1481, EXPORTA, SILO,
   HIVEM4E - ficam em conexoes_opcionais.sas.tmpl e sao montadas em
   tempo de execucao com o que o usuario informar na tela.

   LEITURA PELO PYTHON
   nucleo/libnames.py le este arquivo, separa o preambulo dos comandos
   libname e atribui um por vez. Um ERROR em uma library nao derruba as
   demais nem a sessao.
   ===================================================================== */


/* --- preambulo: executado uma vez, antes das libraries --- */

options compress=yes reuse=yes;

%let raiz = /dados/sasdados/paa7ddfb;
%let cron = /dados/dirag/_utl_cron/_utl_cron;


/* --- libraries de diretorio: area do time --- */

libname PEC      "&raiz/interno/PEC";
libname BACKUP   "&raiz/interno/BACKUP";
libname EXTERNO  "&raiz/interno/Data_Externos";
libname GEO      "&raiz/interno/Geo";
libname RESULTS  "&raiz/interno/Results";
libname GERAL    "&raiz/interno/Geral";
libname ASC      "&raiz/interno/ASC";
libname TESTE    "/sasdados/paa7ddfb/interno/Teste";

/* Observacao: TESTE aponta para /sasdados, sem o prefixo /dados que as
   demais usam. A inconsistencia vem do programa original e foi mantida
   de proposito - corrigir sem confirmar o caminho real quebraria o
   acesso de quem ja usa essa library. Verificar com o time. */


/* --- libraries de diretorio: corporativas --- */

libname AUTEIS   "&cron/_tabelas_uteis";
libname SIAGRO   "&cron/_tabelas_uteis";
libname BDADOS   "&cron/b_dados";
libname DICRE    "/dados/sasdados/dicre/intancredito/intelcredito/publico";
libname DICREA   "/dados/dicre/publico";
libname AUXILIAR "/dados/publica/b_auxiliar";
libname BBDLC    "/dados/dirag/geinf/infororcam/publico/bbdlc";
libname ARQUIVO  "/dados/dirag/siagro/arquivo";
libname OPR      "/dados/dirag/opr";
libname BACKUP2  "/dados/dirag/backup";
libname SAFRA    "/dados/dirag/siagro/safra";
libname SALDO    "/dados/dirag/siagro/saldo";
libname D5H      "/dados/dirag/siagro/d5h";
libname DIGOVPUB "/dados/digov/geneg/divin/publico";
libname GEMEP    "/dados/digov/gemep/diorc/publico";


/* --- libraries DB2, credencial via AUTHDOMAIN --- */
/* 53 schemas. Sintaxe uniformizada; o programa original alternava entre
   tres formas equivalentes de escrever a mesma coisa. */

libname DB2AGR   db2 database=bdb2p04 schema=DB2AGR   authdomain=DB2SAGRO;
libname DB2ALS   db2 database=bdb2p04 schema=DB2ALS   authdomain=DB2SAGRO;
libname DB2ANC   db2 database=bdb2p04 schema=DB2ANC   authdomain=DB2SAGRO;
libname DB2APG   db2 database=bdb2p04 schema=DB2APG   authdomain=DB2SAGRO;
libname DB2ARC   db2 database=bdb2p04 schema=DB2ARC   authdomain=DB2SAGRO;
libname DB2ARG   db2 database=bdb2p04 schema=DB2ARG   authdomain=DB2SAGRO;
libname DB2ARH   db2 database=bdb2p04 schema=DB2ARH   authdomain=DB2SAGRO;
libname DB2BAC   db2 database=bdb2p04 schema=DB2BAC   authdomain=DB2SAGRO;
libname DB2CAC   db2 database=bdb2p04 schema=DB2CAC   authdomain=DB2SAGRO;
libname DB2CDR   db2 database=bdb2p04 schema=DB2CDR   authdomain=DB2SAGRO;
libname DB2CFC   db2 database=bdb2p04 schema=DB2CFC   authdomain=DB2SAGRO;
libname DB2CLC   db2 database=bdb2p04 schema=DB2CLC   authdomain=DB2SAGRO;
libname DB2CNF   db2 database=bdb2p04 schema=DB2CNF   authdomain=DB2SAGRO;
libname DB2CNR   db2 database=bdb2p04 schema=DB2CNR   authdomain=DB2SAGRO;
libname DB2COP   db2 database=bdb2p04 schema=DB2COP   authdomain=DB2SAGRO;
libname DB2D1D   db2 database=bdb2p04 schema=DB2D1D   authdomain=DB2SAGRO;
libname DB2D1J   db2 database=bdb2p04 schema=DB2D1J   authdomain=DB2SAGRO;
libname DB2D4D   db2 database=bdb2p04 schema=DB2D4D   authdomain=DB2SAGRO;
libname DB2D5H   db2 database=bdb2p04 schema=DB2D5H   authdomain=DB2SAGRO;
libname DB2DAF   db2 database=bdb2p04 schema=DB2DAF   authdomain=DB2SAGRO;
libname DB2DEB   db2 database=bdb2p04 schema=DB2DEB   authdomain=DB2SAGRO;
libname DB2DJO   db2 database=bdb2p04 schema=DB2DJO   authdomain=DB2SAGRO;
libname DB2DTM   db2 database=bdb2p04 schema=DB2DTM   authdomain=DB2SAGRO;
libname DB2DWH   db2 database=bdb2p04 schema=DB2DWH   authdomain=DB2SAGRO;
libname DB2FNT   db2 database=bdb2p04 schema=DB2FNT   authdomain=DB2SAGRO;
libname DB2FOP   db2 database=bdb2p04 schema=DB2FOP   authdomain=DB2SAGRO;
libname DB2GRT   db2 database=bdb2p04 schema=DB2GRT   authdomain=DB2SAGRO;
libname DB2GST   db2 database=bdb2p04 schema=DB2GST   authdomain=DB2SAGRO;
libname DB2GTD   db2 database=bdb2p04 schema=DB2GTD   authdomain=DB2SAGRO;
libname DB2IDA   db2 database=bdb2p04 schema=DB2IDA   authdomain=DB2SAGRO;
libname DB2IEC   db2 database=bdb2p04 schema=DB2IEC   authdomain=DB2SAGRO;
libname DB2ITF   db2 database=bdb2p04 schema=DB2ITF   authdomain=DB2SAGRO;
libname DB2M4E   db2 database=bdb2p04 schema=DB2M4E   authdomain=DB2SAGRO;
libname DB2MCI   db2 database=bdb2p04 schema=DB2MCI   authdomain=DB2SAGRO;
libname DB2MCO   db2 database=bdb2p04 schema=DB2MCO   authdomain=DB2SAGRO;
libname DB2MST   db2 database=bdb2p04 schema=DB2MST   authdomain=DB2SAGRO;
libname DB2OBT   db2 database=bdb2p04 schema=DB2OBT   authdomain=DB2SAGRO;
libname DB2OPR   db2 database=bdb2p04 schema=DB2OPR   authdomain=DB2SAGRO;
libname DB2PNG   db2 database=bdb2p04 schema=DB2PNG   authdomain=DB2SAGRO;
libname DB2PRD   db2 database=bdb2p04 schema=DB2PRD   authdomain=DB2SAGRO;
libname DB2PRO   db2 database=bdb2p04 schema=DB2PRO   authdomain=DB2SAGRO;
libname DB2RCA   db2 database=bdb2p04 schema=DB2RCA   authdomain=DB2SAGRO;
libname DB2RCO   db2 database=bdb2p04 schema=DB2RCO   authdomain=DB2SAGRO;
libname DB2REC   db2 database=bdb2p04 schema=DB2REC   authdomain=DB2SAGRO;
libname DB2REL   db2 database=bdb2p04 schema=DB2REL   authdomain=DB2SAGRO;
libname DB2REN   db2 database=bdb2p04 schema=DB2REN   authdomain=DB2SAGRO;
libname DB2RTA   db2 database=bdb2p04 schema=DB2RTA   authdomain=DB2SAGRO;
libname DB2SCRED db2 database=bdb2p04 schema=DB2SCRED authdomain=DB2SAGRO;
libname DB2SMI   db2 database=bdb2p04 schema=DB2SMI   authdomain=DB2SAGRO;
libname DB2SWP   db2 database=bdb2p04 schema=DB2SWP   authdomain=DB2SAGRO;
libname DB2TAO   db2 database=bdb2p04 schema=DB2TAO   authdomain=DB2SAGRO;
libname DB2UOR   db2 database=bdb2p04 schema=DB2UOR   authdomain=DB2SAGRO;
libname DB2XER   db2 database=bdb2p04 schema=DB2XER   authdomain=DB2SAGRO;
