/* =====================================================================
   Etapa 5 - dados ATNI (assistencia tecnica)
   ---------------------------------------------------------------------
   Consolida quatro Query Builders do .egp (tempo na execucao de 28/08):

       QB14 -> ..._000A       (EXEC + REG_PFSL_EXEC, registro profissional)     0 s
       QB15 -> ..._000A_0000  (+ END_CLI, endereco do tecnico)              65 min 27 s
       QB16 -> ..._000A_0001  (+ MUN pelo municipio)                             0 s
       QB17 -> ..._000A_0002  (+ MUN pela UF do conselho)  -> saida              0 s

   Entra a partir de work.itens_tecnico, produzido na etapa 4, que
   corresponde ao _0009 do original.

   Versao 2.0.0: EXEC com REG_PFSL_EXEC (juntas no proprio DB2) e END_CLI
   sao lidas so nos tecnicos da lista, por SQL direto (ver a etapa 1).
   No .egp a END_CLI sozinha levou mais de uma hora.

   DB2ARG.MUN e usada duas vezes com chaves diferentes: uma pelo
   municipio do endereco (CD_MUN) e outra pela UF do conselho
   profissional (CD_UF). Sao aliases distintos, nao duplicidade.

   O filtro CD_TIP_END = 1 do QB15 estava no WHERE de um LEFT JOIN, o
   que na pratica o transformava em INNER JOIN - linha sem endereco tipo
   1 era descartada. Aqui ele vai na leitura da END_CLI e a juncao segue
   LEFT: o tecnico sem endereco tipo 1 fica, com o endereco vazio. Se a
   intencao era mesmo descartar, troque o LEFT por INNER, explicitamente.

   Saida: work.audit_dados_atni
   ===================================================================== */

%macro audit_q_exec;
    proc sql;
        connect using DB2GST;
        create table work._audit_lote as
        select * from connection to DB2GST (
            select E.CD_CLI_BASE_CPTV, E.CD_EXEC_SRVC_TCN,
                   R.CD_CNSL_PFSL, R.CD_REG_PFSL, R.CD_UF_CNSL_PFSL,
                   R.CD_EST_REG_PFSL, R.DT_VLD_REG_PFSL
              from DB2GST.EXEC E
             inner join DB2GST.REG_PFSL_EXEC R
                on R.CD_EXEC_SRVC_TCN = E.CD_EXEC_SRVC_TCN
             where E.CD_CLI_BASE_CPTV in (&audit_lista)
              with ur
        );
        disconnect from DB2GST;
    quit;
%mend audit_q_exec;

%macro audit_q_end_cli;
    proc sql;
        connect using DB2MCI;
        create table work._audit_lote as
        select * from connection to DB2MCI (
            select CD_CLI, CD_MUN, NR_CEP, TS_ATL, TX_LGR, TX_BAI, TX_CMPT
              from DB2MCI.END_CLI
             where CD_TIP_END = 1
               and CD_CLI in (&audit_lista)
              with ur
        );
        disconnect from DB2MCI;
    quit;
%mend audit_q_end_cli;

%audit_chaves(saida=audit_k_tecn, de=work.itens_tecnico, coluna=COD_TECN);
%audit_em_lotes(chaves=audit_k_tecn, consulta=audit_q_exec,    saida=audit_exec);
%audit_em_lotes(chaves=audit_k_tecn, consulta=audit_q_end_cli, saida=audit_end_cli);

proc sql;
    create table work.atni_registro as
    select distinct
        t1.NR_UNCO_OPR,
        t1.NRO_UNIC_OPR,
        t1.NRO_OPER,
        t1.NRO_PROP,
        t1.COD_TECN,
        t3.CD_EXEC_SRVC_TCN,
        t3.CD_CNSL_PFSL,
        t3.CD_REG_PFSL,
        t3.CD_UF_CNSL_PFSL,
        t3.CD_EST_REG_PFSL,
        t3.DT_VLD_REG_PFSL
      from WORK.itens_tecnico t1
     inner join WORK.audit_exec t3
        on t1.COD_TECN = t3.CD_CLI_BASE_CPTV;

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
      left join WORK.audit_end_cli t2
        on t1.COD_TECN = t2.CD_CLI
      left join DB2ARG.MUN t3
        on t2.CD_MUN = t3.CD_MUN
      left join DB2ARG.MUN t4
        on t1.CD_UF_CNSL_PFSL = t4.CD_UF;
quit;
