/* =====================================================================
   Etapa 3 - imovel rural e CAR
   ---------------------------------------------------------------------
   Consolida quatro Query Builders do .egp que eram refinamentos
   sucessivos do mesmo resultado:

       QB1  -> QUERY_FOR_TCOP183_TXT_0000   (recorte de colunas da base)
       QB2  -> ..._0001                     (+ DB2COP.TCOP142)
       QB3  -> ..._0002                     (+ IMOVEL_RURAL, DIM_CD_MUN_BC)
       QB4  -> ..._0003                     (+ DB2MCI.BEM)   -> saida

   As quatro viraram uma consulta. QB1 nao fazia nada alem de recortar
   colunas da base - artefato de construcao visual, nao regra de negocio.

   TMP00005 no original era um libref temporario do Enterprise Guide
   apontando para /dados/dirag/_utl_cron/_utl_cron/_tabelas_uteis, que e
   a library SIAGRO.

   Saida: work.audit_imovel_car
   ===================================================================== */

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
        t2.ARE_IMOV_LCZO_ITEM,
        t2.COD_BEM,
        t2.SEQ_CESS_IMOV,
        t3.COD_NMRO_ICRA,
        t3.CD_CEND,
        t3.CD_REG_CAR,
        t5.F_CLTE_PROP_PRINC
      from WORK.base_proposta t1
      left join DB2COP.TCOP142 t2
        on t1.NRO_PROP = t2.NRO_PROP
      left join DB2MCI.IMOVEL_RURAL t3
        on t2.COD_BEM = t3.F_BEM_COD
     inner join SIAGRO.DIM_CD_MUN_BC t4
        on t2.COD_MUNC = t4.CD_MUN
      left join DB2MCI.BEM t5
        on t2.COD_BEM = t5.COD;
quit;
