/* =====================================================================
   Etapa 3 - caminho B: DB2RCO, a cedula registrada no Banco Central

   prova_cdl   a cedula de cada operacao: referencia Bacen (CD_REF_BC) e
               data de emissao (DT_EMS). Nao depende do RESULTS, que na
               primeira execucao nao tinha 3 das 7 operacoes.
   prova_opr_bc  a operacao no Banco Central, com a data de formalizacao
   prova_rco   a utilizacao e a gleba informada, comunicadas ao Bacen:
               CDL_RRL -> MSG -> LCZC_EPRD_DTNC_MSG

   Lista separada por virgula e espaco: ver a etapa 2.
   ===================================================================== */

%macro prova_rco;

    %local lista;

    proc sql noprint;
        select distinct compress(NR_UNCO_OPR, , "kd")
          into :lista separated by ", "
          from work.p_operacoes
         where verify(compress(NR_UNCO_OPR, , "kd"), "0 ") > 0;
    quit;

    %if %length(%superq(lista)) = 0 %then %do;
        %put NOTE: Nenhuma operacao valida para procurar no RCO.;
        %return;
    %end;

    proc sql;
        connect using DB2RCO;

        create table work.prova_cdl as
        select * from connection to DB2RCO (
            select
                DIGITS(C.NR_UNCO_OPR)    as OPR_TXT,
                DIGITS(C.NR_CAD_CDL_RRL) as CDL_TXT,
                DIGITS(C.CD_REF_BC)      as REF_BC_TXT,
                C.DT_EMS,
                C.DT_VNCT,
                C.SG_SIS_CDU_CDL,
                C.CD_MTV_EXCL
              from DB2RCO.CDL_RRL C
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );

        /* A operacao como o Banco Central a recebeu. DT_FRMZ_OPR e a
           formalizacao efetiva; DTA_PARA_FORM, no TCOP183, nao bateu com
           os pareceres e parece ser a data prevista. */
        create table work.prova_opr_bc as
        select * from connection to DB2RCO (
            select
                DIGITS(O.NR_UNCO_OPR) as OPR_TXT,
                DIGITS(O.NR_REF_BC)   as REF_BC_TXT,
                DIGITS(O.NR_OPR)      as NR_OPR_TXT,
                O.SG_SIS_OGM,
                O.DT_FRMZ_OPR,
                O.DT_VNCT_OPR,
                O.DT_ENVO_BC
              from DB2RCO.OPR_NO_BC O
             where O.NR_UNCO_OPR in (&lista)
              with ur
        );

        create table work.prova_rco as
        select * from connection to DB2RCO (
            select distinct
                DIGITS(C.NR_UNCO_OPR)       as OPR_TXT,
                DIGITS(I.CD_IDFC_LCZC_UTZD) as UTZO_TXT,
                DIGITS(I.CD_IDFC_LCZC_INFD) as INFD_TXT,
                I.CD_MSG,
                I.NR_ORD_BC,
                I.NR_LCZC_EPRD_DTNC
              from DB2RCO.CDL_RRL C
             inner join DB2RCO.MSG B
                on B.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
             inner join DB2RCO.LCZC_EPRD_DTNC_MSG I
                on I.CD_MSG = B.CD_MSG
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );

        disconnect from DB2RCO;
    quit;

%mend prova_rco;

%prova_rco;
