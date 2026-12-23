/* =====================================================================
   audit_captura_dados_atualizado.egp - o SQL que o Enterprise Guide rodou

   Extraido dos logs gravados dentro do .egp (o que o SAS recebeu de fato),
   na ordem e com o tempo de cada tarefa na execucao de 28/08/2026.
   SO PARA LEITURA: e a referencia da conversao em 01_ a 07_.sas, nao roda
   no ANALISA (usa os nomes WORK do EG e listas carregadas por planilha).

   Retirado: senhas, caminho e chave de quem rodou, o programa de libnames
   pessoal (PADRAO_LIBNAMES) e o codigo de servico do EG (ODS, %LET _CLIENT).
   Tempo somado das tarefas: 149 min 05 s.
   ===================================================================== */

/* ---------------------------------------------------------------------
   ImportTask  (ImportTask)
   inicio do registro 07:31:35, tempo real 0 s
   --------------------------------------------------------------------- */
/* Importacao de planilha (Import Data Wizard) para WORK.propostas.
   No ANALISA a lista vem do parametro do modelo (WORK.p_operacoes). */

/* ---------------------------------------------------------------------
   Query Builder 18
   inicio do registro 07:31:44, tempo real 0 s
   WORK.QUERY_FOR_PROPOSTAS: 55 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_PROPOSTAS AS
   SELECT DISTINCT t1.PROPOSTAS
      FROM WORK.PROPOSTAS t1;
QUIT;

/* ---------------------------------------------------------------------
   ImportTask  (ImportTask)
   inicio do registro 07:32:02, tempo real 0 s
   --------------------------------------------------------------------- */
/* Importacao de planilha (Import Data Wizard) para RESULTS.NR_UNCO_OPR.
   No ANALISA a lista vem do parametro do modelo (WORK.p_operacoes). */

/* ---------------------------------------------------------------------
   Query Builder 9
   inicio do registro 07:32:10, tempo real 0 s
   WORK.QUERY_FOR_NR_UNCO_OPR: 24 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_NR_UNCO_OPR AS
   SELECT DISTINCT t1.NR_UNCO_OPR
      FROM RESULTS.NR_UNCO_OPR t1;
QUIT;

/* ---------------------------------------------------------------------
   Program
   inicio do registro 07:32:18, tempo real 0 s
   WORK.DIM_SITUACAO_PROPOSTA: 0 linhas
   --------------------------------------------------------------------- */
proc sql;
    create table work.dim_situacao_proposta (
        COD_SITU_PROP num format=best12.,
        Situacao_da_Proposta char(200)
    );

    insert into work.dim_situacao_proposta
    values (100, 'EM PRE-ACOLHIMENTO')
    values (1,   'EM ACOLHIMENTO')
    values (2,   'ACOLHIDA')
    values (3,   'ANALISADA')
    values (4,   'DESPACHADA')
    values (5,   'FORMALIZADA')
    values (6,   'CANCELADA')
    values (7,   'COM DESISTENCIA')
    values (8,   'DE OPERACAO LIQUIDADA/CANCELADA')
    values (15,  'PROPOSTA EM PROCESSO DE FORMALIZACAO ASSINCRONA (EM LOTE)')
    values (94,  'DESPACHADA A SER CONDUZIDA EM OUTRO SISTEMA')
    values (95,  'FORMALIZADA E OPERACAO GERADA E CONDUZIDA EM OUTRO SISTEMA')
    values (98,  'DE OPERACAO LIQUIDADA/CANCELADA E CONDUZIDA EM OUTRO SISTEMA')


 *';*";*/;quit;run;

/* ---------------------------------------------------------------------
   Query Builder
   inicio do registro 07:32:55, tempo real 13 s
   WORK.QUERY_FOR_TCOP183_TXT: 21 linhas
   --------------------------------------------------------------------- */
LIBNAME TMP00004 "/dados/sasdados/paa7ddfb/interno/Results";





PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_PROP,
          t1.DTA_PARA_FORM AS DTA_PARA_FORM1,
          t1.COD_TIPO_PROP,
          t1.COD_OBJV_USO_PROP,
          t1.DTA_PROP,
          t1.COD_SITU_PROP,
          t1.PRF_DEPE,
          t1.PRF_DEPE_CNTA_CRTE,
          t1.NRO_CNTA_CRTE,
          t1.DTA_CANC_PROP,
          t1.COD_FNLD_FIAN,
          t1.VLR_RCTA_NAO_AGPC,
          t1.DTA_PARA_FORM,
          t1.NRO_OPER,
          t1.NRO_OPER_ALTE,
          t1.NRO_OPER_PARA_RGLC,
          t1.NRO_OPER_CNVO,
          t1.NRO_OPER_CMPT,
          t1.COD_ATVD_ECON,
          t1.COD_STOR,
          t1.COD_CRTA_CRED,
          t1.COD_ATVD_CLTE_PF,
          t1.COD_ATVD_CLTE_PJ,
          t1.IND_PROP_DEFE,
          t1.NRO_VERS_PROP_DEFE,
          t1.COD_FNLD_CRED,
          t1.COD_LNCR,
          t1.COD_CLTE_ENDE,
          t1.SEQ_ENDE,
          t1.IND_INCL_AUTO_ITEM,
          t1.SGL_SIST_RSPV_CNDU,
          t1.COD_CNVO_CNF,
          t1.NRO_PROP_SIST_ORIG,
          t1.PRF_DEPE_ULTM_PRCR,
          t1.PRF_DEPE_PROX_PRCR,
          t1.PRF_DEPE_RSPV_DPCH,
          t1.COD_FNLD_AJUS,
          t1.NOM_RSPV_ACOL,
          t1.COD_FRMA_ACOL,
          t1.COD_GRPT_LNCR,
          t1.QTD_EMPG,
          t1.COD_AREA_ATUC_SOCL,
          t1.CD_ORG_EXNO_DPC,
          t1.IN_IPLC_PROJ_CRD,
          t1.IN_ENQD_PRE_AVLD,
          t1.CD_DEPE_CT_VCLD,
          t1.DV_DEPE_CT_VCLD,
          t1.NR_CT_VCLD,
          t1.DV_NR_CT_VCLD,
          t1.SG_SIS_OGM,
          t1.CD_CLI,
          t1.NM_CLI,
          t1.NR_REF_RCR
      FROM TMP00004.tcop183_txt t1
           INNER JOIN WORK.QUERY_FOR_NR_UNCO_OPR t2 ON (t1.NR_UNCO_OPR = t2.NR_UNCO_OPR),WORK.QUERY_FOR_PROPOSTAS t3
      WHERE t1.NRO_UNIC_OPR > 0;
QUIT;

/* ---------------------------------------------------------------------
   Program 2
   inicio do registro 07:33:03, tempo real 0 s
   WORK.ESTADO_CONDUCAO: 0 linhas
   --------------------------------------------------------------------- */
proc sql;
    create table work.estado_conducao (
        CD_EST_CDU num format=best12.,
        ESTADO_DE_CONDUCAO char(200)
    );

    insert into work.estado_conducao values (1,  "Ativa");
    insert into work.estado_conducao values (2,  "Liquidada Encerrada Inativa");
    insert into work.estado_conducao values (3,  "Transferida");
    insert into work.estado_conducao values (4,  "Pendente de deferimento");
    insert into work.estado_conducao values (5,  "Conta sem movimento");
    insert into work.estado_conducao values (6,  "Bloqueada");
    insert into work.estado_conducao values (7,  "Anulada Estornada");
    insert into work.estado_conducao values (8,  "Cancelada Baixada");
    insert into work.estado_conducao values (9,  "Recomprada");
    insert into work.estado_conducao values (10, "Deferida-Não formalizada");
    insert into work.estado_conducao values (11, "Operação ativa-Teto cancelado");
    insert into work.estado_conducao values (12, "Contas de compensação");
    insert into work.estado_conducao values (13, "Indeferida");
quit;

/* ---------------------------------------------------------------------
   Query Builder 1
   inicio do registro 07:33:12, tempo real 0 s
   WORK.QUERY_FOR_TCOP183_TXT_0000: 21 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_0000 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_PROP,
          t1.COD_TIPO_PROP,
          t1.COD_OBJV_USO_PROP,
          t1.COD_SITU_PROP,
          t1.CD_CLI,
          t1.NM_CLI,
          t1.NR_REF_RCR,
          t1.NRO_OPER,
          t1.SGL_SIST_RSPV_CNDU
      FROM WORK.QUERY_FOR_TCOP183_TXT t1;
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 1 - Copy
   inicio do registro 07:33:36, tempo real 15 s
   WORK.GLEBAS: 56 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.glebas AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_PROP,
          t2.NR_SEQL_OBJ_NEG,
          t2.NR_UTZO_GER AS CD_IDFC_LCZC_UTZD
      FROM WORK.QUERY_FOR_TCOP183_TXT t1
           LEFT JOIN DB2COP.LCZC_GEO_EPRD_OBJ t2 ON (t1.NRO_PROP = t2.NR_OBJ_NEG_CRD);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 1 - Copy - Copy
   inicio do registro 07:34:05, tempo real 20 s
   WORK.GLEBAS_SANEADAS: 54 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.GLEBAS_SANEADAS AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_PROP,
          t2.NR_SEQL_OBJ_NEG,
          t2.NR_UTZO_GER AS CD_IDFC_LCZC_UTZD
      FROM WORK.QUERY_FOR_TCOP183_TXT t1
           INNER JOIN DB2COP.LCZC_GEO_EPRD_OBJ t2 ON (t1.NRO_PROP = t2.NR_OBJ_NEG_CRD);
QUIT;

/* ---------------------------------------------------------------------
   tipo_proposta
   inicio do registro 07:34:13, tempo real 0 s
   WORK.DIM_TIPO_PROPOSTA: 0 linhas
   --------------------------------------------------------------------- */
proc sql;
    create table work.dim_tipo_proposta (
        COD_TIPO_PROP num format=best12.,
        Tipo_da_Proposta char(200)
    );

    insert into work.dim_tipo_proposta
    values (0,   'NAO DETERMINADO')
    values (1,   'ALTERAÇÃO DE CONDIÇÕES PACTUADAS')
    values (2,   'AJUSTE COMPOSITÓRIO')
    values (3,   'CONVÊNIO')
    values (4,   'ABERTURA DE TETO')
    values (5,   'CREDITO')
    values (6,   'PRORROGAÇÃO DE VENCIMENTO')
    values (7,   'RENOVACAO DE OPERACAO/ITEM')
    values (8,   'UTILIZAÇÃO DE TETO')
    values (9,   'RURAL RÁPIDO')


 *';*";*/;quit;run;

/* ---------------------------------------------------------------------
   Query Builder 2
   inicio do registro 07:35:52, tempo real 1 min 29 s
   WORK.QUERY_FOR_TCOP183_TXT_0001: 42 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_0001 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_PROP,
          t1.COD_TIPO_PROP,
          t1.COD_OBJV_USO_PROP,
          t1.COD_SITU_PROP,
          t1.CD_CLI,
          t1.NM_CLI,
          t1.NR_REF_RCR,
          t1.NRO_OPER,
          t1.SGL_SIST_RSPV_CNDU,
          t2.COD_MUNC,
          t2.NOM_IMOV,
          t2.NOM_LCAL_ENDE,
          t2.NOM_BAIR,
          t2.ARE_IMOV_LCZO_ITEM,
          t2.COD_BEM,
          t2.SEQ_CESS_IMOV
      FROM WORK.QUERY_FOR_TCOP183_TXT_0000 t1
           LEFT JOIN DB2COP.TCOP142 t2 ON (t1.NRO_PROP = t2.NRO_PROP);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 10
   inicio do registro 07:36:00, tempo real 0 s
   WORK.IDS_BRUTOS: 54 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.IDS_BRUTOS AS
   SELECT t1.CD_IDFC_LCZC_UTZD
      FROM WORK.GLEBAS_SANEADAS t1;
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 5
   inicio do registro 07:47:21, tempo real 11 min 07 s
   WORK.QUERY_FOR_TCOP183_TXT_0004: 24 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_0004 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t1.DTA_PARA_FORM1,
          t5.Situacao_da_Proposta,
          t7.Tipo_da_Proposta,
          t2.ANO_SAFR,
          t1.CD_CLI,
          t2.COD_MUNC,
          t2.SEQ_ITEM_PROP,
          t2.COD_ITEM_FINC,
          t2.VLR_ITEM_FINC,
          t2.VLR_PROP_ITEM_FINC,
          t2.QTD_ITEM_FINC,
          t2.ARE_ITEM_FINC,
          t1.COD_LNCR,
          t6.NOM_LNCR,
          t2.COD_FNLD_CRED AS COD_FNLD_CRED1,
          t3.DES_FNLD_CRED,
          t2.COD_DEST_CRED,
          t4.DES_DEST_CRED,
          t2.COD_PROD,
          t2.CD_MICR_GEO,
          t2.COD_MUNC AS COD_MUNC1,
          t2.SEQ_PNLH_RFCA_CSTO,
          t2.SEQ_PNLH_RURL_FCIL,
          t2.COD_PNLH_RTA,
          t2.DES_ITEM_FINC,
          t2.COD_TIPO_ASTC,
          t2.COD_TECN
      FROM WORK.QUERY_FOR_TCOP183_TXT t1, DB2COP.TCOP117 t2, DB2MCO.TMCO313 t3, DB2MCO.TMCO306 t4,
          WORK.DIM_SITUACAO_PROPOSTA t5, DB2MCO.TMCO185 t6, WORK.DIM_TIPO_PROPOSTA t7
      WHERE (t1.NRO_PROP = t2.NRO_PROP AND t2.COD_FNLD_CRED = t3.COD_FNLD_CRED AND t2.COD_DEST_CRED = t4.COD_DEST_CRED
           AND t1.COD_SITU_PROP = t5.COD_SITU_PROP AND t1.COD_LNCR = t6.COD_LNCR AND t1.COD_TIPO_PROP =
           t7.COD_TIPO_PROP);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 3
   inicio do registro 07:48:28, tempo real 41 s
   WORK.QUERY_FOR_TCOP183_TXT_0002: 42 linhas
   --------------------------------------------------------------------- */
LIBNAME TMP00005 "/dados/dirag/_utl_cron/_utl_cron/_tabelas_uteis";





PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_0002 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_PROP,
          t1.COD_TIPO_PROP,
          t1.COD_OBJV_USO_PROP,
          t1.COD_SITU_PROP,
          t1.CD_CLI,
          t1.NM_CLI,
          t1.NR_REF_RCR,
          t1.NRO_OPER,
          t1.SGL_SIST_RSPV_CNDU,
          t3.NM_MUN,
          t3.SG_UF,
          t2.NOM,
          t1.ARE_IMOV_LCZO_ITEM,
          t1.COD_BEM,
          t1.SEQ_CESS_IMOV,
          t2.COD_NMRO_ICRA,
          t2.CD_CEND,
          t2.CD_REG_CAR
      FROM WORK.QUERY_FOR_TCOP183_TXT_0001 t1
           LEFT JOIN DB2MCI.IMOVEL_RURAL t2 ON (t1.COD_BEM = t2.F_BEM_COD)
           INNER JOIN TMP00005.dim_cd_mun_bc t3 ON (t1.COD_MUNC = t3.CD_MUN);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 7
   inicio do registro 07:48:38, tempo real 0 s
   WORK.QUERY_FOR_TCOP183_TXT_0006: 24 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_0006 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t1.DTA_PARA_FORM1,
          t1.Situacao_da_Proposta,
          t1.Tipo_da_Proposta,
          t1.ANO_SAFR,
          t1.CD_CLI,
          t1.COD_MUNC,
          t1.SEQ_ITEM_PROP,
          t1.COD_ITEM_FINC,
          t1.COD_PNLH_RTA,
          t1.NOM_LNCR,
          t1.DES_FNLD_CRED,
          t1.DES_DEST_CRED,
          t2.NOM_PROD,
          t3.NOM_ITEM_FINC,
          t3.NOM_ITEM_FINC_CMPL,
          t2.COD_UNID_MEDI,
          t1.DES_ITEM_FINC,
          t1.VLR_PROP_ITEM_FINC,
          t1.VLR_ITEM_FINC,
          t1.QTD_ITEM_FINC,
          t1.ARE_ITEM_FINC,
          t1.COD_TIPO_ASTC,
          t1.COD_TECN
      FROM WORK.QUERY_FOR_TCOP183_TXT_0004 t1
           LEFT JOIN DB2MCO.TMCO158 t2 ON (t1.COD_PROD = t2.COD_PROD)
           LEFT JOIN DB2MCO.TMCO139 t3 ON (t1.COD_ITEM_FINC = t3.COD_ITEM_FINC);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 4
   inicio do registro 07:49:38, tempo real 51 s
   WORK.QUERY_FOR_TCOP183_TXT_0003: 42 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_0003 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_PROP,
          t1.CD_CLI,
          t1.NM_CLI,
          t1.NR_REF_RCR,
          t1.NRO_OPER,
          t1.NM_MUN,
          t1.SG_UF,
          t1.NOM,
          t1.ARE_IMOV_LCZO_ITEM,
          t1.COD_BEM,
          t1.SEQ_CESS_IMOV,
          t1.COD_NMRO_ICRA,
          t1.CD_CEND,
          t1.CD_REG_CAR,
          t2.F_CLTE_PROP_PRINC
      FROM WORK.QUERY_FOR_TCOP183_TXT_0002 t1
           LEFT JOIN DB2MCI.BEM t2 ON (t1.COD_BEM = t2.COD);
QUIT;

/* ---------------------------------------------------------------------
   Tipo Astec
   inicio do registro 07:49:46, tempo real 0 s
   WORK.TIPO_ASTEC: 0 linhas
   --------------------------------------------------------------------- */
proc sql;
    create table tipo_astec (
        COD_TIPO_ASTC num,
        TIPO_ASTEC char(120)
    );

    insert into tipo_astec (COD_TIPO_ASTC, TIPO_ASTEC)
    values (1,  "ELABORACAO DO PLANO OU PROJETO DE ASSISTENCIA TECNICA (sem acompanhamento)")
    values (17, "ASSIST.TECNICA PROPRIA - MUTUARIO (O Mutuario eh o tecnico)")
    values (18, "ASSIST.TECNICA PROPRIA-TECNICO CONTRATADO (O Mutuario contrata um tecnico)")
    values (19, "ASSIST.TECNICA INDIVIDUAL")
    values (20, "ASSIST.TECNICA GRUPAL");
quit;

/* ---------------------------------------------------------------------
   Query Builder 6
   inicio do registro 07:49:57, tempo real 0 s
   WORK.QUERY_FOR_TCOP183_TXT_0007: 24 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_0007 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t1.DTA_PARA_FORM1,
          t1.Situacao_da_Proposta,
          t1.Tipo_da_Proposta,
          t1.ANO_SAFR,
          t1.CD_CLI,
          t1.COD_MUNC,
          t3.NM_MUN,
          t3.SG_UF,
          t1.SEQ_ITEM_PROP,
          t1.COD_ITEM_FINC,
          t1.COD_PNLH_RTA,
          t1.NOM_LNCR,
          t1.DES_FNLD_CRED,
          t1.DES_DEST_CRED,
          t1.NOM_ITEM_FINC,
          t1.NOM_ITEM_FINC_CMPL,
          t1.NOM_PROD,
          t2.SGL_UNID_MEDI AS SGL_UNID_MEDI1,
          t1.DES_ITEM_FINC,
          t1.VLR_ITEM_FINC,
          t1.VLR_PROP_ITEM_FINC,
          t1.QTD_ITEM_FINC,
          t2.SGL_UNID_MEDI,
          t1.ARE_ITEM_FINC,
          t1.COD_TIPO_ASTC,
          t4.TIPO_ASTEC,
          t1.COD_TECN
      FROM WORK.QUERY_FOR_TCOP183_TXT_0006 t1
           LEFT JOIN DB2MCO.TMCO424 t2 ON (t1.COD_UNID_MEDI = t2.COD_UNID_MEDI)
           LEFT JOIN DB2ARG.MUN t3 ON (t1.COD_MUNC = t3.CD_MUN)
           LEFT JOIN WORK.TIPO_ASTEC t4 ON (t1.COD_TIPO_ASTC = t4.COD_TIPO_ASTC);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 8
   inicio do registro 08:02:15, tempo real 12 min 09 s
   WORK.QUERY_FOR_TCOP183_TXT_0008: 24 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_0008 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t2.COD_PREF_AGEN,
          t1.DTA_PARA_FORM1,
          t1.Situacao_da_Proposta,
          t1.Tipo_da_Proposta,
          t1.ANO_SAFR,
          t1.CD_CLI,
          t2.NOM,
          t2.COD_CPF_CGC,
          t1.COD_MUNC,
          t1.NM_MUN,
          t1.SEQ_ITEM_PROP,
          t1.COD_ITEM_FINC,
          t1.COD_PNLH_RTA,
          t1.DES_FNLD_CRED,
          t1.NOM_LNCR,
          t1.DES_DEST_CRED,
          t1.NOM_PROD,
          t1.SGL_UNID_MEDI,
          t1.DES_ITEM_FINC,
          t1.VLR_ITEM_FINC,
          t1.VLR_PROP_ITEM_FINC,
          t1.QTD_ITEM_FINC,
          t1.ARE_ITEM_FINC,
          t1.COD_TIPO_ASTC,
          t1.TIPO_ASTEC,
          t1.COD_TECN
      FROM WORK.QUERY_FOR_TCOP183_TXT_0007 t1
           INNER JOIN DB2MCI.CLIENTE t2 ON (t1.CD_CLI = t2.COD);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 12
   inicio do registro 08:15:42, tempo real 13 min 17 s
   WORK.QUERY_FOR_TCOP183_TXT_0009: 24 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_0009 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t1.COD_PREF_AGEN,
          t1.DTA_PARA_FORM1,
          t1.Situacao_da_Proposta,
          t1.Tipo_da_Proposta,
          t1.ANO_SAFR,
          t1.CD_CLI,
          t1.NOM,
          t1.COD_CPF_CGC,
          t1.COD_MUNC,
          t1.NM_MUN,
          t1.SEQ_ITEM_PROP,
          t1.COD_ITEM_FINC,
          t1.DES_FNLD_CRED,
          t1.NOM_LNCR,
          t1.DES_DEST_CRED,
          t1.NOM_PROD,
          t1.SGL_UNID_MEDI,
          t1.DES_ITEM_FINC,
          t1.VLR_ITEM_FINC,
          t1.VLR_PROP_ITEM_FINC,
          t1.QTD_ITEM_FINC,
          t1.ARE_ITEM_FINC,
          t1.COD_TIPO_ASTC,
          t1.TIPO_ASTEC,
          t1.COD_TECN,
          t2.NOM AS NOM1
      FROM WORK.QUERY_FOR_TCOP183_TXT_0008 t1
           LEFT JOIN DB2MCI.CLIENTE t2 ON (t1.COD_TECN = t2.COD);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 13
   inicio do registro 08:59:14, tempo real 42 min 54 s
   WORK.ITENS: 24 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.ITENS AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t2.SG_SIS_RSP_CDU,
          t1.COD_PREF_AGEN,
          t1.COD_MUNC,
          t1.NM_MUN,
          t1.DTA_PARA_FORM1,
          t1.Situacao_da_Proposta,
          t1.Tipo_da_Proposta,
          t3.ESTADO_DE_CONDUCAO,
          t2.DT_EST_CDU,
          t1.ANO_SAFR,
          t1.CD_CLI,
          t1.NOM AS NM_CLI,
          t1.COD_CPF_CGC,
          t1.SEQ_ITEM_PROP,
          t1.COD_ITEM_FINC,
          t1.DES_FNLD_CRED,
          t1.NOM_LNCR,
          t1.DES_DEST_CRED,
          t1.NOM_PROD,
          t1.SGL_UNID_MEDI,
          t1.DES_ITEM_FINC,
          t1.VLR_ITEM_FINC,
          t1.VLR_PROP_ITEM_FINC,
          t1.QTD_ITEM_FINC,
          t1.ARE_ITEM_FINC,
          t1.COD_TIPO_ASTC,
          t1.TIPO_ASTEC,
          t1.COD_TECN,
          t1.NOM1
      FROM WORK.QUERY_FOR_TCOP183_TXT_0009 t1
           LEFT JOIN DB2OPR.CTR_OPR t2 ON (t1.NRO_UNIC_OPR = t2.NR_UNCO_CTR_OPR)
           LEFT JOIN WORK.ESTADO_CONDUCAO t3 ON (t2.CD_EST_CDU = t3.CD_EST_CDU);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 14
   inicio do registro 08:59:26, tempo real 0 s
   WORK.QUERY_FOR_TCOP183_TXT_000A: 1 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_000A AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t1.COD_TECN,
          t2.CD_EXEC_SRVC_TCN,
          t3.CD_CNSL_PFSL,
          t3.CD_REG_PFSL,
          t3.CD_UF_CNSL_PFSL,
          t3.CD_EST_REG_PFSL,
          t3.DT_VLD_REG_PFSL
      FROM WORK.QUERY_FOR_TCOP183_TXT_0009 t1
           LEFT JOIN DB2GST.EXEC t2 ON (t1.COD_TECN = t2.CD_CLI_BASE_CPTV)
           INNER JOIN DB2GST.REG_PFSL_EXEC t3 ON (t2.CD_EXEC_SRVC_TCN = t3.CD_EXEC_SRVC_TCN);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 15
   inicio do registro 10:05:03, tempo real 65 min 27 s
   WORK.QUERY_FOR_TCOP183_TXT_000A_0000: 1 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_000A_0000 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t1.COD_TECN,
          t1.CD_EXEC_SRVC_TCN,
          t1.CD_CNSL_PFSL,
          t1.CD_REG_PFSL,
          t1.CD_UF_CNSL_PFSL,
          t1.CD_EST_REG_PFSL,
          t1.DT_VLD_REG_PFSL,
          t2.CD_MUN,
          t2.NR_CEP,
          t2.IN_CPV,
          t2.TS_ATL,
          t2.TX_LGR,
          t2.TX_BAI,
          t2.TX_CMPT,
          t2.TX_CTT,
          t2.IN_ATL_END_PRCD,
          t2.CD_TIP_CPVT
      FROM WORK.QUERY_FOR_TCOP183_TXT_000A t1
           LEFT JOIN DB2MCI.END_CLI t2 ON (t1.COD_TECN = t2.CD_CLI)
      WHERE t2.CD_TIP_END = 1;
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 16
   inicio do registro 10:05:13, tempo real 0 s
   WORK.QUERY_FOR_TCOP183_TXT_000A_0001: 1 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_000A_0001 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t1.COD_TECN,
          t1.CD_EXEC_SRVC_TCN,
          t1.CD_CNSL_PFSL,
          t1.CD_REG_PFSL,
          t1.CD_UF_CNSL_PFSL,
          t1.CD_EST_REG_PFSL,
          t1.DT_VLD_REG_PFSL,
          t1.CD_MUN,
          t2.NM_MUN,
          t2.SG_UF,
          t1.NR_CEP,
          t1.IN_CPV,
          t1.TS_ATL,
          t1.TX_LGR,
          t1.TX_BAI,
          t1.TX_CMPT,
          t1.TX_CTT,
          t1.IN_ATL_END_PRCD,
          t1.CD_TIP_CPVT
      FROM WORK.QUERY_FOR_TCOP183_TXT_000A_0000 t1
           LEFT JOIN DB2ARG.MUN t2 ON (t1.CD_MUN = t2.CD_MUN);
QUIT;

/* ---------------------------------------------------------------------
   Query Builder 17
   inicio do registro 10:05:23, tempo real 0 s
   WORK.QUERY_FOR_TCOP183_TXT_000A_0002: 1 linhas
   --------------------------------------------------------------------- */
PROC SQL;
   CREATE TABLE WORK.QUERY_FOR_TCOP183_TXT_000A_0002 AS
   SELECT DISTINCT t1.NR_UNCO_OPR,
          t1.NRO_UNIC_OPR,
          t1.NRO_OPER,
          t1.NRO_PROP,
          t1.COD_TECN,
          t1.CD_EXEC_SRVC_TCN,
          t1.CD_CNSL_PFSL,
          t1.CD_REG_PFSL,
          t2.SG_UF AS SG_UF1_ATNI,
          t1.DT_VLD_REG_PFSL,
          t1.CD_MUN,
          t1.NM_MUN AS NM_MUN_ATNI,
          t1.SG_UF AS SG_UF_ATNI,
          t1.NR_CEP,
          t1.TS_ATL,
          t1.TX_LGR,
          t1.TX_BAI,
          t1.TX_CMPT
      FROM WORK.QUERY_FOR_TCOP183_TXT_000A_0001 t1
           LEFT JOIN DB2ARG.MUN t2 ON (t1.CD_UF_CNSL_PFSL = t2.CD_UF);
QUIT;

/* ---------------------------------------------------------------------
   GerarGlebas
   WORK.GLEBAS_LOTE_ATUAL: 54 linhas
   WORK.CONTROLE_FINAL: 54 linhas
   --------------------------------------------------------------------- */
/* ==================================================================
   EXTRAÇÃO DE GLEBAS COM GEOMETRIA WKT

   Entrada:
       lista_utilizacoes.txt na pasta WORK
       Um número de utilização por linha, sem cabeçalho

   Saídas:
       WORK.GLEBAS_WKT
       WORK.CONTROLE_FINAL
       glebas_wkt.csv na pasta permanente

   Geometria:
       GEM_DOIS_DIM_OBJ_ESPA
       SRID esperado: 4674

   Checkpoint de retomada (ver USAR_CHECKPOINT abaixo):
       Cada lote concluído é gravado imediatamente numa área
       permanente (CHKPT.CKP_* / CHKPT.CTL_*). Se a execução for
       interrompida, uma nova execução do MESMO conteúdo de lista
       pula os lotes já concluídos. Os arquivos de checkpoint são
       apagados automaticamente ao final de uma execução concluída
       com sucesso. Se o ambiente não permitir LIBNAME/gravação
       persistente nessa pasta, mude USAR_CHECKPOINT para 0 — o
       script volta ao comportamento original (sem retomada).
   ================================================================== */

/* ==================================================================
   1. CONFIGURAÇÕES
   ================================================================== */

/* Pasta fixa do arquivo TXT no servidor SAS */
%let pasta_entrada=/dados/sasdados/paa7ddfb/interno/Geo/Glebas;

/* Nome do arquivo de entrada */
%let arquivo_entrada_nome=audit_glebas.txt;

/* Nome do arquivo CSV gerado */
%let arquivo_saida_nome=audit_glebas_wkt.csv;

/* Quantidade máxima de utilizações por lote */
%let tamanho_lote=900;

/* Ativa (1) ou desativa (0) o checkpoint de retomada entre lotes.
   Deixe 0 se o ambiente não permitir LIBNAME apontando para a
   pasta permanente, ou se preferir sempre reprocessar do zero. */
%let usar_checkpoint=1;

/* Comprime as tabelas geradas nesta sessão. A coluna WKT é
   reservada com $32767 por linha, mas a maioria das glebas usa
   só uma fração disso — a compressão evita gravar em disco o
   espaço não usado de cada observação (WORK e, com checkpoint
   ativo, também a área permanente de checkpoint). */
options compress=char;


/* Configurações Oracle */
%let usuario_oracle=ORASIGRO0001;
%let senha_oracle= ***;
%let servidor_oracle=exa02-scan.servicos.bb.com.br;
%let porta_oracle=1521;
%let servico_oracle=sp3e06sig001;


/* ==================================================================
   2. DEFINIR OS CAMINHOS DE ENTRADA E SAÍDA
   ================================================================== */

/* Arquivo TXT localizado na pasta fixa */
%let arquivo_entrada=
    &pasta_entrada./&arquivo_entrada_nome.;

/* O CSV será gravado na pasta permanente */
%let arquivo_saida=
    &pasta_entrada./&arquivo_saida_nome.;



/* ==================================================================
   2.1 BIBLIOTECA PERMANENTE PARA O CHECKPOINT (ITEM 4)

   Reaproveita a mesma pasta já usada para entrada/saída — o
   ambiente já demonstrou ter permissão de escrita nela, pois é
   onde o CSV final é gravado. Se o LIBNAME abaixo falhar no
   ambiente de produção, mude USAR_CHECKPOINT para 0 no bloco de
   configurações e reexecute.
   ================================================================== */

%if &usar_checkpoint.=1 %then %do;

    libname chkpt "&pasta_entrada.";

%end;


/* ==================================================================
   3. VALIDAR A EXISTÊNCIA DO ARQUIVO DE ENTRADA
   ================================================================== */

%macro validar_arquivo_entrada;

    %if not %sysfunc(fileexist(&arquivo_entrada.)) %then %do;

        %put ERROR: O arquivo de entrada não foi encontrado.;
        %put ERROR: Caminho esperado: &arquivo_entrada.;

        %abort cancel;

    %end;

%mend validar_arquivo_entrada;

%validar_arquivo_entrada;


/* ==================================================================
   4. LER A LISTA DE NÚMEROS DE UTILIZAÇÃO
   ================================================================== */

data work.lista_utilizacoes;

    length nr_utzo_ger $30;

    infile "&arquivo_entrada."
        lrecl=32767
        truncover;

    input nr_utzo_ger $30.;

    nr_utzo_ger=strip(nr_utzo_ger);

    if not missing(nr_utzo_ger);

run;


/* ==================================================================
   5. REMOVER DUPLICIDADES
   ================================================================== */

proc sort
    data=work.lista_utilizacoes
    out=work.lista_utilizacoes_unicas
    nodupkey;

    by nr_utzo_ger;

run;


/* ==================================================================
   6. VALIDAR OS IDENTIFICADORES
   ================================================================== */

data work.lista_utilizacoes_validas
     work.lista_utilizacoes_invalidas;

    set work.lista_utilizacoes_unicas;

    nr_utzo_ger=strip(nr_utzo_ger);

    if not missing(nr_utzo_ger)
       and notdigit(cats(nr_utzo_ger))=0
    then
        output work.lista_utilizacoes_validas;
    else
        output work.lista_utilizacoes_invalidas;

run;


/* ==================================================================
   7. CONTAR REGISTROS IMPORTADOS, VÁLIDOS E INVÁLIDOS
   ================================================================== */

proc sql noprint;

    select count(*)
        into :quantidade_importada trimmed
    from work.lista_utilizacoes;

    select count(*)
        into :quantidade_unica trimmed
    from work.lista_utilizacoes_unicas;

    select count(*)
        into :quantidade_valida trimmed
    from work.lista_utilizacoes_validas;

    select count(*)
        into :quantidade_invalida trimmed
    from work.lista_utilizacoes_invalidas;

quit;




/* Interrompe se nenhum identificador válido foi encontrado */

%macro validar_quantidade;

    %if &quantidade_valida.=0 %then %do;

        %put ERROR: Nenhum número de utilização válido foi encontrado.;
        %abort cancel;

    %end;

%mend validar_quantidade;

%validar_quantidade;


/* Exibe os valores inválidos, caso existam */

%macro exibir_utilizacoes_invalidas;

    %if &quantidade_invalida. > 0 %then %do;

        proc print
            data=work.lista_utilizacoes_invalidas
            noobs;

            title "Números de utilização inválidos";

        run;

        title;

    %end;

%mend exibir_utilizacoes_invalidas;


/* Executa a macro */
%exibir_utilizacoes_invalidas;


/* ==================================================================
   7.1 CALCULAR ASSINATURA E INICIALIZAR O CHECKPOINT
   ================================================================== */

%global
    assinatura_lista
    checkpoint_dataset
    controle_dataset
    lotes_ja_processados;

%let assinatura_lista=semcheckpoint;
%let checkpoint_dataset=;
%let controle_dataset=;
%let lotes_ja_processados=;


/*
   Toda a lógica condicional fica dentro da macro.
   Isso evita %IF aninhado em código aberto.
*/
%macro inicializar_checkpoint;

    %if &usar_checkpoint.=1 %then %do;

        data _null_;

            set work.lista_utilizacoes_validas
                end=ultima;

            retain soma_ids 0;

            soma_ids + input(
                nr_utzo_ger,
                ?? 32.
            );

            if ultima then
                call symputx(
                    'assinatura_lista',
                    catx(
                        '_',
                        put(_n_, 8.),
                        put(soma_ids, 15.)
                    ),
                    'G'
                );

        run;




        %let checkpoint_dataset=
            chkpt.ckp_&assinatura_lista.;

        %let controle_dataset=
            chkpt.ctl_&assinatura_lista.;


        /*
           Cria a tabela de controle somente quando ainda
           não houver checkpoint para essa lista.
        */
        %if not %sysfunc(
            exist(&controle_dataset.)
        ) %then %do;

            data &controle_dataset.;

                length
                    nr_lote 8
                    dthr_processamento 8;

                format
                    dthr_processamento datetime20.;

                stop;

            run;

        %end;


        /*
           Recupera os lotes concluídos anteriormente.
        */
        proc sql noprint;

            select distinct nr_lote

            into :lotes_ja_processados
                separated by ' '

            from &controle_dataset.

            order by nr_lote;

        quit;


        %if %length(
            %superq(lotes_ja_processados)
        ) > 0 %then %do;


        %end;

    %end;

%mend inicializar_checkpoint;


/* Executa a inicialização */
%inicializar_checkpoint;

/* ==================================================================
   8. DIVIDIR A LISTA EM LOTES
   ================================================================== */

data work.lista_utilizacoes_lotes;

    set work.lista_utilizacoes_validas;

    nr_ordem=_n_;

    nr_lote=ceil(
        nr_ordem / &tamanho_lote.
    );

run;


/* ==================================================================
   9. IDENTIFICAR A QUANTIDADE TOTAL DE LOTES
   ================================================================== */

proc sql noprint;

    select max(nr_lote)
        into :total_lotes trimmed

    from work.lista_utilizacoes_lotes;

quit;



/* ==================================================================
   10. MACRO DE PROCESSAMENTO DE UM LOTE
   ================================================================== */

%macro processar_lote(numero_lote);

	%local
	    lista_lote
	    quantidade_lote
	    quantidade_resultado
	    dthr_checkpoint;

    /* --------------------------------------------------------------
       10.1. Montar a lista do lote para o filtro Oracle
       -------------------------------------------------------------- */

    proc sql noprint;

        select quote(
                   strip(nr_utzo_ger),
                   "'"
               )

        into :lista_lote separated by ','

        from work.lista_utilizacoes_lotes

        where nr_lote=&numero_lote.

        order by nr_ordem;

        %let quantidade_lote=&sqlobs.;

    quit;




    /* --------------------------------------------------------------
       10.2. Eliminar eventual resultado residual do lote anterior

       Isso evita que uma falha de consulta faça o SAS reutilizar
       acidentalmente uma tabela anterior.
       -------------------------------------------------------------- */

    proc datasets library=work nolist;

        delete glebas_lote_atual;

    quit;


    /* --------------------------------------------------------------
       10.3. Consultar as glebas e converter a geometria para WKT

       A conversão SDO_UTIL.TO_WKTGEOMETRY é calculada em uma
       subconsulta (WKT_COMPLETO), UMA VEZ por gleba. A consulta
       externa apenas fatia (DBMS_LOB.SUBSTR) esse resultado já
       pronto em 8 pedaços de 4.000 caracteres — em vez de
       recalcular a conversão geométrica 8 vezes por linha, como
       na versão anterior deste script. Isso reduz em até 8x o
       trabalho do Oracle nessa etapa, que é a mais custosa do lote.
       -------------------------------------------------------------- */

    proc sql;

        connect to oracle (
            USER=&usuario_oracle.
            PASSWORD=***
            DBMAX_TEXT=32767

            PATH="
            (DESCRIPTION=
                (ADDRESS=
                    (PROTOCOL=TCP)
                    (HOST=&servidor_oracle.)
                    (PORT=&porta_oracle.)
                )
                (CONNECT_DATA=
                    (SERVICE_NAME=&servico_oracle.)
                )
            )"
        );

        create table work.glebas_lote_atual as

        select *

        from connection to oracle
        (
            select
                nr_utzo_ger,
                sg_sis_utzo_ger,
                cd_obj_espa,
                cd_obj_espa_glba,
                nr_seql_cptd_bnfc,
                nr_bnfc_srf,
                nm_glba,
                tx_dcr_glba,
                nr_tam_area_glba,
                cd_umd_area_glba,
                srid,

                dbms_lob.substr(wkt_completo, 4000, 1)
                    as wkt_1,

                dbms_lob.substr(wkt_completo, 4000, 4001)
                    as wkt_2,

                dbms_lob.substr(wkt_completo, 4000, 8001)
                    as wkt_3,

                dbms_lob.substr(wkt_completo, 4000, 12001)
                    as wkt_4,

                dbms_lob.substr(wkt_completo, 4000, 16001)
                    as wkt_5,

                dbms_lob.substr(wkt_completo, 4000, 20001)
                    as wkt_6,

                dbms_lob.substr(wkt_completo, 4000, 24001)
                    as wkt_7,

                dbms_lob.substr(wkt_completo, 4000, 28001)
                    as wkt_8

            from
            (
                select
                    trim(utz.nr_utzo_ger)
                        as nr_utzo_ger,

                    utz.sg_sis_utzo_ger
                        as sg_sis_utzo_ger,

                    utz.cd_obj_espa
                        as cd_obj_espa,

                    glba.cd_obj_espa_glba
                        as cd_obj_espa_glba,

                    glba.nr_seql_cptd_bnfc
                        as nr_seql_cptd_bnfc,

                    glba.nr_bnfc_srf
                        as nr_bnfc_srf,

                    glba.nm_glba
                        as nm_glba,

                    glba.tx_dcr_glba
                        as tx_dcr_glba,

                    glba.nr_tam_area_glba
                        as nr_tam_area_glba,

                    glba.cd_umd_area_glba
                        as cd_umd_area_glba,

                    glba.gem_dois_dim_obj_espa.sdo_srid
                        as srid,

                    sdo_util.to_wktgeometry(
                        glba.gem_dois_dim_obj_espa
                    ) as wkt_completo

                from orasig.utzo_ger_obj_neg_crd utz

                inner join orasig.obj_espa_cptd_glba glba

                    on utz.cd_obj_espa=
                       glba.cd_obj_espa_glba

                where trim(utz.nr_utzo_ger) in (
                    &lista_lote.
                )

                and glba.gem_dois_dim_obj_espa
                    is not null
            )
        );

        disconnect from oracle;

    quit;

    /*
       Reúne os oito blocos em uma única coluna WKT no SAS.
    */
    data work.glebas_lote_atual;

        length wkt $32767;

        set work.glebas_lote_atual;

        wkt=cats(
            wkt_1,
            wkt_2,
            wkt_3,
            wkt_4,
            wkt_5,
            wkt_6,
            wkt_7,
            wkt_8
        );

        drop
            wkt_1
            wkt_2
            wkt_3
            wkt_4
            wkt_5
            wkt_6
            wkt_7
            wkt_8;

    run;

    /* --------------------------------------------------------------
       10.4. Verificar se a consulta criou a tabela do lote
       -------------------------------------------------------------- */

    %if not %sysfunc(
        exist(work.glebas_lote_atual)
    ) %then %do;

        %put ERROR: O lote &numero_lote. não gerou tabela de resultado.;
        %put ERROR: O processamento foi interrompido.;

        %abort cancel;

    %end;


    /* --------------------------------------------------------------
       10.5. Contar o resultado do lote
       -------------------------------------------------------------- */

    proc sql noprint;

        select count(*)

        into :quantidade_resultado trimmed

        from work.glebas_lote_atual;

    quit;


    /* --------------------------------------------------------------
       10.6. Gravar o resultado do lote

       Com USAR_CHECKPOINT=1: grava imediatamente numa área
       permanente (fora da WORK) e marca o lote como concluído.
       Assim, se a sessão cair antes do fim de todos os lotes, uma
       nova execução deste MESMO conteúdo de lista pula os lotes
       já concluídos em vez de refazer tudo. WORK.GLEBAS_WKT é
       reconstruída a partir do checkpoint depois que todos os
       lotes (pendentes) forem processados — ver seção 11.1.

       Com USAR_CHECKPOINT=0: comportamento idêntico ao script
       original (acumula direto em WORK.GLEBAS_WKT, sem retomada).
       -------------------------------------------------------------- */

    %if &usar_checkpoint.=1 %then %do;

        data work.glebas_lote_atual;

            set work.glebas_lote_atual;

            nr_lote=&numero_lote.;

        run;

        /* Remove eventual gravação anterior deste lote (idempotência em caso de retentativa) */
        %if %sysfunc(exist(&checkpoint_dataset.)) %then %do;

            proc sql;
                delete from &checkpoint_dataset.
                where nr_lote=&numero_lote.;
            quit;

        %end;

        proc append
            base=&checkpoint_dataset.
            data=work.glebas_lote_atual
            force;

        run;

/*
   Calcula o datetime antes do INSERT.
   A macro variável conterá o valor numérico SAS.
*/
		%let dthr_checkpoint=%sysfunc(datetime());


		proc sql;

		    delete from &controle_dataset.
		    where nr_lote=&numero_lote.;

		    insert into &controle_dataset.
		        (
		            nr_lote,
		            dthr_processamento
		        )

		    values
		        (
		            &numero_lote.,
		            &dthr_checkpoint.
		        );

		quit;


/*
   Interrompe imediatamente se o registro de controle falhar.
   Sem isso, o lote poderia ser gravado mas não reconhecido
   como concluído na próxima execução.
*/
%if &sqlrc. ne 0 %then %do;

    %put ERROR: Falha ao registrar o lote &numero_lote. no controle.;
    %put ERROR: O checkpoint foi preservado para diagnóstico.;

    %abort cancel;

%end;

    %end;

    %else %do;

        %if &numero_lote.=1 %then %do;

            data work.glebas_wkt;

                set work.glebas_lote_atual;

            run;

        %end;

        %else %do;

            proc append
                base=work.glebas_wkt
                data=work.glebas_lote_atual;

            run;

        %end;

    %end;



%mend processar_lote;


/* ==================================================================
   11. PROCESSAR TODOS OS LOTES

   Com USAR_CHECKPOINT=1, lotes já concluídos em execuções
   anteriores (ver seção 7.1) são pulados.
   ================================================================== */

%macro lote_ja_concluido(numero_lote);

    %if &usar_checkpoint.=1
        and %sysfunc(indexw(&lotes_ja_processados., &numero_lote.)) > 0
    %then 1;
    %else 0;

%mend lote_ja_concluido;


%macro processar_todos_lotes;

    %local lote;

    %do lote=1 %to &total_lotes.;

        %if %lote_ja_concluido(&lote.)=1 %then %do;


        %end;
        %else %do;

            %processar_lote(&lote.);

        %end;

    %end;

%mend processar_todos_lotes;

%processar_todos_lotes;


/* ==================================================================
   11.1 RECONSTRUIR A TABELA CONSOLIDADA A PARTIR DO CHECKPOINT

   Só se aplica com USAR_CHECKPOINT=1. WORK.GLEBAS_WKT passa a
   conter tanto os lotes processados nesta execução quanto os já
   concluídos em execuções anteriores, com o mesmo layout de antes
   (a coluna auxiliar NR_LOTE não é propagada adiante).
   ================================================================== */

%if &usar_checkpoint.=1 %then %do;

    proc datasets library=work nolist nowarn;
        delete glebas_wkt;
    quit;

    data work.glebas_wkt;

        set &checkpoint_dataset.(drop=nr_lote);

    run;

%end;


/* ==================================================================
   12. VALIDAR A TABELA CONSOLIDADA
   ================================================================== */

proc sql noprint;

    select count(*)
        into :total_linhas_resultado trimmed
    from work.glebas_wkt;

    select count(distinct nr_utzo_ger)
        into :total_utilizacoes_encontradas trimmed
    from work.glebas_wkt;

    select count(distinct cd_obj_espa_glba)
        into :total_glebas_distintas trimmed
    from work.glebas_wkt;

    select count(wkt)
        into :total_wkt_preenchidos trimmed
    from work.glebas_wkt;

quit;




/* ==================================================================
   13. CRIAR O CONTROLE FINAL
   ================================================================== */

proc sql;

    create table work.controle_final as

    select
        lista.nr_utzo_ger,

        count(resultado.cd_obj_espa_glba)
            as quantidade_registros,

        count(
            distinct resultado.cd_obj_espa_glba
        )
            as quantidade_glebas_distintas,

        case

            when count(
                resultado.cd_obj_espa_glba
            )=0
                then 'NAO_ENCONTRADA'

            when count(
                distinct resultado.cd_obj_espa_glba
            )>1
                then 'MULTIPLAS_GLEBAS'

            else 'ENCONTRADA'

        end
            as situacao length=20

    from work.lista_utilizacoes_validas as lista

    left join work.glebas_wkt as resultado

        on strip(lista.nr_utzo_ger)=
           strip(resultado.nr_utzo_ger)

    group by
        lista.nr_utzo_ger

    order by
        lista.nr_utzo_ger;

quit;


/* ==================================================================
   14. RESUMIR O CONTROLE FINAL
   ================================================================== */

proc sql noprint;

    select count(*)
        into :total_encontradas trimmed

    from work.controle_final

    where situacao='ENCONTRADA';


    select count(*)
        into :total_nao_encontradas trimmed

    from work.controle_final

    where situacao='NAO_ENCONTRADA';


    select count(*)
        into :total_multiplas trimmed

    from work.controle_final

    where situacao='MULTIPLAS_GLEBAS';

quit;




/* Exibe apenas situações que exigem conferência */

%if &total_nao_encontradas. > 0
    or &total_multiplas. > 0
%then %do;

    proc print
        data=work.controle_final
        (
            where=(
                situacao ne 'ENCONTRADA'
            )
        )
        noobs;

        var
            nr_utzo_ger
            quantidade_registros
            quantidade_glebas_distintas
            situacao;

        title "Utilizações que exigem conferência";

    run;

    title;

%end;


/* ==================================================================
   15. EXPORTAR A TABELA CONSOLIDADA PARA CSV
   ================================================================== */

/* Garante o formato de exportação do WKT sem limite de 4.000 caracteres.
   PROC DATASETS MODIFY só altera o metadado (formato) da tabela já
   existente, em vez de copiar as ~116 mil linhas para uma segunda
   tabela (WORK.GLEBAS_WKT_EXPORTACAO) só para isso — evita duplicar
   em disco o conteúdo inteiro de WORK.GLEBAS_WKT nesta etapa. */
proc datasets library=work nolist;

    modify glebas_wkt;

    format wkt $32767.;

run;

quit;


filename outcsv "&arquivo_saida."

proc export
    data=work.glebas_wkt
    outfile=outcsv
    dbms=dlm
    replace;

    delimiter=';';
    putnames=yes;

run;
 /**********************************************************************
 *   PRODUCT:   SAS
 *   VERSION:   9.4
 *   CREATOR:   External File Interface
 *   DATE:      28AUG26
 *   DESC:      Generated SAS Datastep Code
 *   TEMPLATE SOURCE:  (None Specified.)
 ***********************************************************************/
    data _null_;
    %let _EFIERR_ = 0; /* set the ERROR detection macro variable */
    %let _EFIREC_ = 0;     /* clear export record count macro variable */
    file OUTCSV delimiter=';' DSD DROPOVER ;
    if _n_ = 1 then        /* write column names or labels */
     do;
       put
          "wkt"
       ';'
          "NR_UTZO_GER"
       ';'
          "SG_SIS_UTZO_GER"
       ';'
          "CD_OBJ_ESPA"
       ';'
          "CD_OBJ_ESPA_GLBA"
       ';'
          "NR_SEQL_CPTD_BNFC"
       ';'
          "NR_BNFC_SRF"
       ';'
          "NM_GLBA"
       ';'
          "TX_DCR_GLBA"
       ';'
          "NR_TAM_AREA_GLBA"
       ';'
          "CD_UMD_AREA_GLBA"
       ';'
          "SRID"
     end;
   set  WORK.GLEBAS_WKT   end=EFIEOD;
       format wkt $32767. ;
       format NR_UTZO_GER $40. ;
       format SG_SIS_UTZO_GER $3. ;
       format CD_OBJ_ESPA 19. ;
       format CD_OBJ_ESPA_GLBA 19. ;
       format NR_SEQL_CPTD_BNFC 18. ;
       format NR_BNFC_SRF 15. ;
       format NM_GLBA $80. ;
       format TX_DCR_GLBA $255. ;
       format NR_TAM_AREA_GLBA 19.2 ;
       format CD_UMD_AREA_GLBA 7. ;
       format SRID best12. ;
     do;
       EFIOUT + 1;
       put wkt $ @;
       put NR_UTZO_GER $ @;
       put SG_SIS_UTZO_GER $ @;
       put CD_OBJ_ESPA @;
       put CD_OBJ_ESPA_GLBA @;
       put NR_SEQL_CPTD_BNFC @;
       put NR_BNFC_SRF @;
       put NM_GLBA $ @;
       put TX_DCR_GLBA $ @;
       put NR_TAM_AREA_GLBA @;
       put CD_UMD_AREA_GLBA @;
       put SRID ;
     end;
    if _ERROR_ then call symputx('_EFIERR_',1);  /* set ERROR detection macro variable */
    if EFIEOD then call symputx('_EFIREC_',EFIOUT);
    run;

filename outcsv clear;

/* ==================================================================
   LIMPEZA DAS TABELAS INTERMEDIÁRIAS
   ================================================================== */

proc datasets
    library=work
    nolist
    nowarn;

    delete
        lista_utilizacoes
        lista_utilizacoes_unicas
        lista_utilizacoes_validas
        lista_utilizacoes_invalidas
        lista_utilizacoes_lotes
        glebas_lote_atual
        glebas_wkt;

quit;


/* ==================================================================
   LIMPEZA DO CHECKPOINT (execução concluída com sucesso)

   Como o processamento terminou e o CSV já foi gerado, o
   checkpoint desta lista não é mais necessário. Se o script for
   interrompido ANTES de chegar aqui, o checkpoint permanece na
   pasta para permitir retomada na próxima execução.
   ================================================================== */

%if &usar_checkpoint.=1 %then %do;

    proc datasets library=chkpt nolist nowarn;

        delete
            ckp_&assinatura_lista.
            ctl_&assinatura_lista.;

    quit;

    libname chkpt clear;

%end;


/* ==================================================================
   16. MENSAGEM FINAL
   ================================================================== */

