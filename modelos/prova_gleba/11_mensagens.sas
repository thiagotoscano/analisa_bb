/* =====================================================================
   Etapa 11 - as mensagens do RCO de cada operacao, em ordem

   A operacao pode ser alterada no Sicor depois da contratacao. No caso 6
   a agencia trocou o CAR e a gleba depois da defesa, e PRT_BEM passou a
   guardar o CAR novo. O da contratacao fica na mensagem de inclusao.

   prova_msg      as mensagens da cedula: tipo (COR0005 e outros), estado,
                  indicador de inclusao. O numero da mensagem comeca pela
                  data e hora (AAAAMMDDHHMM), e a ordem sai dele.
   prova_prt_msg  o proprietario do imovel por mensagem, com o NR_CAR. Vai
                  com todas as colunas, porque so o NR_CAR e a cedula sao
                  conhecidos; o relatorio procura o CD_MSG entre elas.

   A gleba por mensagem ja vem da etapa 3 (prova_rco, com CD_MSG).
   ===================================================================== */

%macro prova_mensagens;

    %local lista;

    proc sql noprint;
        select distinct compress(NR_UNCO_OPR, , "kd")
          into :lista separated by ", "
          from work.p_operacoes
         where verify(compress(NR_UNCO_OPR, , "kd"), "0 ") > 0;
    quit;

    %if %length(%superq(lista)) = 0 %then %do;
        %put NOTE: Nenhuma operacao valida para procurar mensagens.;
        %return;
    %end;

    proc sql;
        connect using DB2RCO;

        create table work.prova_msg as
        select * from connection to DB2RCO (
            select
                DIGITS(C.NR_UNCO_OPR) as OPR_TXT,
                B.CD_MSG,
                B.CD_TIP_MSG,
                B.CD_EST_MSG,
                B.IN_MSG_INCL,
                B.TS_INCL,
                B.DT_MVT_BC,
                B.CD_MSG_OGM
              from DB2RCO.CDL_RRL C
             inner join DB2RCO.MSG B
                on B.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );

        create table work.prova_prt_msg as
        select * from connection to DB2RCO (
            select
                DIGITS(C.NR_UNCO_OPR) as OPR_TXT,
                P.*
              from DB2RCO.CDL_RRL C
             inner join DB2RCO.PRT_BEM_RLCD_MSG P
                on P.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );

        disconnect from DB2RCO;
    quit;

%mend prova_mensagens;

%prova_mensagens;
