/* =====================================================================
   Etapa 2 - base de propostas
   ---------------------------------------------------------------------
   Origem: task "Query Builder" do .egp (WORK.QUERY_FOR_TCOP183_TXT).

   O PARAMETRO ENTRA AQUI
   No Enterprise Guide a lista de operacoes vinha de RESULTS.NR_UNCO_OPR,
   um dataset alimentado por uma planilha colada a mao. Aqui vem de
   WORK.p_operacoes, materializado pela plataforma a partir do que o
   usuario informou. A forma do join e a mesma - inner join contra a
   lista - o que muda e a origem da lista.

   DUAS DIFERENCAS DELIBERADAS EM RELACAO AO ORIGINAL

   1. O original tinha, no FROM, uma terceira tabela sem condicao de
      juncao:

          FROM TMP00003.tcop183_txt t1
               INNER JOIN WORK.QUERY_FOR_NR_UNCO_OPR t2 ON (...),
               WORK.QUERY_FOR_PROPOSTAS_0001 t3
          WHERE t1.NRO_UNIC_OPR > 0

      t3 e produto cartesiano e nenhuma coluna dela e selecionada. Com
      SELECT DISTINCT o efeito normalmente se anula, mas se t3 ficar
      vazia o resultado inteiro vira zero linhas, sem erro nenhum no log.
      Foi removida. Se a intencao era filtrar por proposta, isso deve
      voltar como um INNER JOIN explicito - e o parametro "propostas"
      declarado no modelo existe justamente para isso.

   2. TMP00003 era um libref gerado pelo Enterprise Guide apontando para
      /dados/sasdados/paa7ddfb/interno/Results, ou seja, RESULTS. O nome
      efetivo esta escrito aqui em vez do apelido temporario.
   ===================================================================== */

proc sql;
    create table work.base_proposta as
    select distinct
        t1.NR_UNCO_OPR,
        t1.NRO_UNIC_OPR,
        t1.NRO_PROP,
        t1.DTA_PARA_FORM as DTA_PARA_FORM1,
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
      from RESULTS.TCOP183_TXT t1
     inner join WORK.p_operacoes t2
        /* NR_UNCO_OPR e char(17) dos dois lados. O parametro e materializado
           como texto de proposito: 17 digitos passam de 2^53 e viram numero
           errado se forem tratados como inteiro. */
        on t1.NR_UNCO_OPR = t2.NR_UNCO_OPR
     where t1.NRO_UNIC_OPR > 0;
quit;

/* Chaves para as leituras em lotes das etapas seguintes. O numero unico
   vai como texto (NR_UNCO_OPR, char 17), nunca pelo NRO_UNIC_OPR
   numerico: 17 digitos passam de 2^53 e o numero perde o final. O .egp
   juntava o CTR_OPR pelo numerico. */
%audit_chaves(saida=audit_k_prop,  de=work.base_proposta, coluna=NRO_PROP);
%audit_chaves(saida=audit_k_unico, de=work.base_proposta, coluna=NR_UNCO_OPR);
