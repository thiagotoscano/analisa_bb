/* =====================================================================
   Etapa 4 - itens financiados
   ---------------------------------------------------------------------
   Consolida seis Query Builders do .egp (tempo na execucao de 28/08):

       QB5  -> ..._0004  (TCOP117 + TMCO313 + TMCO306 + TMCO185 + dims) 11 min 07 s
       QB7  -> ..._0006  (+ TMCO158 produto, TMCO139 item)                 0 s
       QB6  -> ..._0007  (+ TMCO424 unidade, MUN, tipo_astec)              0 s
       QB8  -> ..._0008  (+ CLIENTE do mutuario)                       12 min 09 s
       QB12 -> ..._0009  (+ CLIENTE do tecnico)                        13 min 18 s
       QB13 -> ITENS     (+ CTR_OPR, estado_conducao)                  42 min 54 s -> saida

   Versao 2.0.0: as tres tabelas grandes (TCOP117, CLIENTE e CTR_OPR) sao
   lidas so nas chaves da lista, por SQL direto (ver a etapa 1). CLIENTE
   e lida uma vez so, com o mutuario e o tecnico juntos. As tabelas de
   dominio do MCO e a MUN sao pequenas e continuam pela library: no .egp
   elas levaram 0 s.

   O CTR_OPR casa pelo numero unico em texto (DIGITS), nao pelo
   NRO_UNIC_OPR numerico do .egp, que perde o final em 17 digitos.

   A etapa 5 (ATNI) consome o resultado intermediario equivalente ao
   _0009, que aqui fica em work.itens_tecnico.

   Saida: work.audit_itens
   ===================================================================== */

%macro audit_q_tcop117;
    proc sql;
        connect using DB2COP;
        create table work._audit_lote as
        select * from connection to DB2COP (
            select NRO_PROP, ANO_SAFR, COD_MUNC, SEQ_ITEM_PROP, COD_ITEM_FINC,
                   VLR_ITEM_FINC, VLR_PROP_ITEM_FINC, QTD_ITEM_FINC, ARE_ITEM_FINC,
                   COD_FNLD_CRED, COD_DEST_CRED, COD_PROD, CD_MICR_GEO,
                   SEQ_PNLH_RFCA_CSTO, SEQ_PNLH_RURL_FCIL, COD_PNLH_RTA,
                   DES_ITEM_FINC, COD_TIPO_ASTC, COD_TECN
              from DB2COP.TCOP117
             where NRO_PROP in (&audit_lista)
              with ur
        );
        disconnect from DB2COP;
    quit;
%mend audit_q_tcop117;

%macro audit_q_cliente;
    proc sql;
        connect using DB2MCI;
        create table work._audit_lote as
        select * from connection to DB2MCI (
            select COD, NOM, COD_PREF_AGEN, COD_CPF_CGC
              from DB2MCI.CLIENTE
             where COD in (&audit_lista)
              with ur
        );
        disconnect from DB2MCI;
    quit;
%mend audit_q_cliente;

%macro audit_q_ctr_opr;
    proc sql;
        connect using DB2OPR;
        create table work._audit_lote as
        select * from connection to DB2OPR (
            select DIGITS(NR_UNCO_CTR_OPR) as OPR_TXT,
                   SG_SIS_RSP_CDU, DT_EST_CDU, CD_EST_CDU
              from DB2OPR.CTR_OPR
             where NR_UNCO_CTR_OPR in (&audit_lista)
              with ur
        );
        disconnect from DB2OPR;
    quit;
%mend audit_q_ctr_opr;

%audit_em_lotes(chaves=audit_k_prop, consulta=audit_q_tcop117, saida=audit_tcop117);

/* mutuario e tecnico: uma leitura so do CLIENTE */
%audit_chaves(saida=audit_k_cli, de=work.base_proposta, coluna=CD_CLI);
%audit_chaves(saida=audit_k_cli, de=work.audit_tcop117, coluna=COD_TECN, acrescentar=1);
%audit_em_lotes(chaves=audit_k_cli, consulta=audit_q_cliente, saida=audit_cliente);

%audit_em_lotes(chaves=audit_k_unico, consulta=audit_q_ctr_opr, saida=audit_ctr_opr);

proc sql;
    /* itens da proposta, com lastro, finalidade, destino e situacao */
    create table work.itens_base as
    select distinct
        t1.NR_UNCO_OPR,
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
        t3.DES_FNLD_CRED,
        t2.COD_DEST_CRED,
        t4.DES_DEST_CRED,
        t2.COD_PROD,
        t2.CD_MICR_GEO,
        t2.SEQ_PNLH_RFCA_CSTO,
        t2.SEQ_PNLH_RURL_FCIL,
        t2.COD_PNLH_RTA,
        t2.DES_ITEM_FINC,
        t2.COD_TIPO_ASTC,
        t2.COD_TECN
      from WORK.base_proposta t1
     inner join WORK.audit_tcop117 t2
        on t1.NRO_PROP = t2.NRO_PROP
     inner join DB2MCO.TMCO313 t3
        on t2.COD_FNLD_CRED = t3.COD_FNLD_CRED
     inner join DB2MCO.TMCO306 t4
        on t2.COD_DEST_CRED = t4.COD_DEST_CRED
     inner join WORK.dim_situacao_proposta t5
        on t1.COD_SITU_PROP = t5.COD_SITU_PROP
     inner join DB2MCO.TMCO185 t6
        on t1.COD_LNCR = t6.COD_LNCR
     inner join WORK.dim_tipo_proposta t7
        on t1.COD_TIPO_PROP = t7.COD_TIPO_PROP;

    /* nomes de produto, item e unidade de medida; municipio; assistencia */
    create table work.itens_descrito as
    select distinct
        t1.*,
        t2.NOM_PROD,
        t2.COD_UNID_MEDI,
        t3.NOM_ITEM_FINC,
        t3.NOM_ITEM_FINC_CMPL,
        t4.SGL_UNID_MEDI,
        t5.NM_MUN,
        t5.SG_UF,
        t6.TIPO_ASTEC
      from WORK.itens_base t1
      left join DB2MCO.TMCO158 t2
        on t1.COD_PROD = t2.COD_PROD
      left join DB2MCO.TMCO139 t3
        on t1.COD_ITEM_FINC = t3.COD_ITEM_FINC
      left join DB2MCO.TMCO424 t4
        on t2.COD_UNID_MEDI = t4.COD_UNID_MEDI
      left join DB2ARG.MUN t5
        on t1.COD_MUNC = t5.CD_MUN
      left join WORK.tipo_astec t6
        on t1.COD_TIPO_ASTC = t6.COD_TIPO_ASTC;

    /* mutuario e tecnico, ambos em DB2MCI.CLIENTE por chaves diferentes */
    create table work.itens_tecnico as
    select distinct
        t1.*,
        t2.COD_PREF_AGEN,
        t2.NOM,
        t2.COD_CPF_CGC,
        t3.NOM as NOM_TECNICO
      from WORK.itens_descrito t1
     inner join WORK.audit_cliente t2
        on t1.CD_CLI = t2.COD
      left join WORK.audit_cliente t3
        on t1.COD_TECN = t3.COD;

    /* estado de conducao da operacao */
    create table work.audit_itens as
    select distinct
        t1.*,
        t2.SG_SIS_RSP_CDU,
        t2.DT_EST_CDU,
        t3.ESTADO_DE_CONDUCAO
      from WORK.itens_tecnico t1
      left join WORK.audit_ctr_opr t2
        on t1.NR_UNCO_OPR = t2.OPR_TXT
      left join WORK.estado_conducao t3
        on t2.CD_EST_CDU = t3.CD_EST_CDU;
quit;
