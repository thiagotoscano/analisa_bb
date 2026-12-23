/* =====================================================================
   Etapa 3 - imovel rural e CAR
   ---------------------------------------------------------------------
   Consolida quatro Query Builders do .egp que eram refinamentos
   sucessivos do mesmo resultado:

       QB1  -> QUERY_FOR_TCOP183_TXT_0000   (recorte de colunas da base)
       QB2  -> ..._0001                     (+ DB2COP.TCOP142)        1 min 29 s
       QB3  -> ..._0002                     (+ IMOVEL_RURAL, DIM_CD_MUN_BC) 41 s
       QB4  -> ..._0003                     (+ DB2MCI.BEM)            51 s -> saida

   Versao 2.0.0: TCOP142, IMOVEL_RURAL e BEM sao lidas so nas propostas
   e nos bens da lista, por SQL direto (ver a etapa 1). A juncao final e
   a mesma de antes, agora entre tabelas pequenas da WORK.

   TMP00005 no original era um libref temporario do Enterprise Guide
   apontando para /dados/dirag/_utl_cron/_utl_cron/_tabelas_uteis, que e
   a library SIAGRO.

   Saida: work.audit_imovel_car
   ===================================================================== */

%macro audit_q_tcop142;
    proc sql;
        connect using DB2COP;
        create table work._audit_lote as
        select * from connection to DB2COP (
            select NRO_PROP, COD_MUNC, NOM_IMOV, NOM_LCAL_ENDE, NOM_BAIR,
                   ARE_IMOV_LCZO_ITEM, COD_BEM, SEQ_CESS_IMOV
              from DB2COP.TCOP142
             where NRO_PROP in (&audit_lista)
              with ur
        );
        disconnect from DB2COP;
    quit;
%mend audit_q_tcop142;

%macro audit_q_imovel;
    proc sql;
        connect using DB2MCI;
        create table work._audit_lote as
        select * from connection to DB2MCI (
            select F_BEM_COD, NOM, COD_NMRO_ICRA, CD_CEND, CD_REG_CAR
              from DB2MCI.IMOVEL_RURAL
             where F_BEM_COD in (&audit_lista)
              with ur
        );
        disconnect from DB2MCI;
    quit;
%mend audit_q_imovel;

%macro audit_q_bem;
    proc sql;
        connect using DB2MCI;
        create table work._audit_lote as
        select * from connection to DB2MCI (
            select COD, F_CLTE_PROP_PRINC
              from DB2MCI.BEM
             where COD in (&audit_lista)
              with ur
        );
        disconnect from DB2MCI;
    quit;
%mend audit_q_bem;

%audit_em_lotes(chaves=audit_k_prop, consulta=audit_q_tcop142, saida=audit_tcop142);

%audit_chaves(saida=audit_k_bem, de=work.audit_tcop142, coluna=COD_BEM);
%audit_em_lotes(chaves=audit_k_bem, consulta=audit_q_imovel, saida=audit_imovel);
%audit_em_lotes(chaves=audit_k_bem, consulta=audit_q_bem,    saida=audit_bem);

proc sql;
    create table work.audit_imovel_car as
    select distinct
        t1.NR_UNCO_OPR,
        t1.NRO_PROP,
        t1.CD_CLI,
        t1.NM_CLI,
        t1.NR_REF_RCR,
        t1.NRO_OPER,
        t4.NM_MUN,
        t4.SG_UF,
        t3.NOM,
        t2.NOM_IMOV,
        t2.ARE_IMOV_LCZO_ITEM,
        t2.COD_BEM,
        t2.SEQ_CESS_IMOV,
        t3.COD_NMRO_ICRA,
        t3.CD_CEND,
        t3.CD_REG_CAR,
        t5.F_CLTE_PROP_PRINC
      from WORK.base_proposta t1
      left join WORK.audit_tcop142 t2
        on t1.NRO_PROP = t2.NRO_PROP
      left join WORK.audit_imovel t3
        on t2.COD_BEM = t3.F_BEM_COD
     inner join SIAGRO.DIM_CD_MUN_BC t4
        on t2.COD_MUNC = t4.CD_MUN
      left join WORK.audit_bem t5
        on t2.COD_BEM = t5.COD;
quit;
