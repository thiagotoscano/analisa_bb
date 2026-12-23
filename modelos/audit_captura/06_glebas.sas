/* =====================================================================
   Etapa 6 - glebas vinculadas as propostas
   ---------------------------------------------------------------------
   Origem: task "Query Builder 1 - Copy" do .egp (WORK.glebas), 15 s.

   O .egp atualizado tem duas versoes desta juncao: GLEBAS (LEFT JOIN,
   56 linhas para 24 operacoes) e GLEBAS_SANEADAS (INNER JOIN, 54). A
   saneada e a lista de utilizacoes que o GerarGlebas leva ao Oracle.
   Aqui fica a LEFT, que mostra tambem a proposta sem gleba; a etapa 7
   usa so as linhas com utilizacao, o que da o mesmo que a saneada.

   Na conversao anterior (do .egp de junho) esta juncao nao casava
   nenhuma linha; no atualizado ela casa. A prova da gleba confirmou que
   NR_OBJ_NEG_CRD guarda a proposta (e tambem a operacao do COP ou do XER).

   Versao 2.0.0: LCZC_GEO_EPRD_OBJ e lida so nas propostas da lista, por
   SQL direto (ver a etapa 1).

   Saida: work.audit_glebas
   ===================================================================== */

%macro audit_q_lczc;
    proc sql;
        connect using DB2COP;
        create table work._audit_lote as
        select * from connection to DB2COP (
            select NR_OBJ_NEG_CRD, NR_SEQL_OBJ_NEG, NR_UTZO_GER
              from DB2COP.LCZC_GEO_EPRD_OBJ
             where NR_OBJ_NEG_CRD in (&audit_lista)
              with ur
        );
        disconnect from DB2COP;
    quit;
%mend audit_q_lczc;

%audit_em_lotes(chaves=audit_k_prop, consulta=audit_q_lczc, saida=audit_lczc);

proc sql;
    create table work.audit_glebas as
    select distinct
        t1.NR_UNCO_OPR,
        t1.NRO_PROP,
        t2.NR_SEQL_OBJ_NEG,
        t2.NR_UTZO_GER as CD_IDFC_LCZC_UTZD
      from WORK.base_proposta t1
      left join WORK.audit_lczc t2
        on t1.NRO_PROP = t2.NR_OBJ_NEG_CRD;
quit;
