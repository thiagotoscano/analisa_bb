/* =====================================================================
   Etapa 3 - caminho B: DB2RCO, a comunicacao da operacao ao Banco Central

       CDL_RRL (numero unico) -> MSG -> LCZC_EPRD_DTNC_MSG (utilizacao)

   As ligacoes vem do programa Captura_Glebas_Vertices_e_WKT.sas, guardado
   no audit_captura_dados.egp. La o caminho era o inverso, da utilizacao ao
   contrato, e na execucao registrada a lista chegou vazia: a consulta em
   si nunca rodou naquele log.

   Le a lista direto do parametro, para nao depender da etapa 1.
   ===================================================================== */

%macro prova_rco;

    %local lista;

    proc sql noprint;
        select distinct compress(NR_UNCO_OPR, , "kd")
          into :lista separated by ","
          from work.p_operacoes
         where verify(compress(NR_UNCO_OPR, , "kd"), "0 ") > 0;
    quit;

    %if %length(%superq(lista)) = 0 %then %do;
        %put NOTE: Nenhuma operacao valida para procurar no RCO.;
        %return;
    %end;

    proc sql;
        connect using DB2RCO;

        create table work.prova_rco as
        select * from connection to DB2RCO (
            select distinct
                DIGITS(C.NR_UNCO_OPR)       as OPR_TXT,
                DIGITS(I.CD_IDFC_LCZC_UTZD) as UTZO_TXT,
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
