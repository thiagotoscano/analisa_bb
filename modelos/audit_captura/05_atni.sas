/* =====================================================================
   Etapa 5 - dados ATNI (assistencia tecnica)
   ---------------------------------------------------------------------
   Consolida quatro Query Builders do .egp:

       QB14 -> ..._000A       (EXEC + REG_PFSL_EXEC, registro profissional)
       QB15 -> ..._000A_0000  (+ END_CLI, endereco do tecnico)
       QB16 -> ..._000A_0001  (+ MUN pelo municipio)
       QB17 -> ..._000A_0002  (+ MUN pela UF do conselho)  -> saida

   Entra a partir de work.itens_tecnico, produzido na etapa 4, que
   corresponde ao _0009 do original.

   DB2ARG.MUN e usada duas vezes com chaves diferentes: uma pelo
   municipio do endereco (CD_MUN) e outra pela UF do conselho
   profissional (CD_UF). Sao aliases distintos, nao duplicidade.

   O filtro CD_TIP_END = 1 do QB15 estava no WHERE de um LEFT JOIN, o
   que na pratica o transformava em INNER JOIN - linha sem endereco tipo
   1 era descartada. A condicao foi movida para o ON, preservando o
   LEFT JOIN. Se a intencao era mesmo descartar, troque o LEFT por INNER
   aqui, de forma explicita.

   Saida: work.audit_dados_atni
   ===================================================================== */

proc sql;
    create table work.atni_registro as
    select distinct
        t1.NR_UNCO_OPR,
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
      from WORK.itens_tecnico t1
      left join DB2GST.EXEC t2
        on t1.COD_TECN = t2.CD_CLI_BASE_CPTV
     inner join DB2GST.REG_PFSL_EXEC t3
        on t2.CD_EXEC_SRVC_TCN = t3.CD_EXEC_SRVC_TCN;

    create table work.audit_dados_atni as
    select distinct
        t1.NR_UNCO_OPR,
        t1.NRO_UNIC_OPR,
        t1.NRO_OPER,
        t1.NRO_PROP,
        t1.COD_TECN,
        t1.CD_EXEC_SRVC_TCN,
        t1.CD_CNSL_PFSL,
        t1.CD_REG_PFSL,
        t1.DT_VLD_REG_PFSL,
        t2.CD_MUN,
        t3.NM_MUN as NM_MUN_ATNI,
        t3.SG_UF  as SG_UF_ATNI,
        t4.SG_UF  as SG_UF_CONSELHO,
        t2.NR_CEP,
        t2.TS_ATL,
        t2.TX_LGR,
        t2.TX_BAI,
        t2.TX_CMPT
      from WORK.atni_registro t1
      left join DB2MCI.END_CLI t2
        on t1.COD_TECN = t2.CD_CLI
       and t2.CD_TIP_END = 1
      left join DB2ARG.MUN t3
        on t2.CD_MUN = t3.CD_MUN
      left join DB2ARG.MUN t4
        on t1.CD_UF_CNSL_PFSL = t4.CD_UF;
quit;
