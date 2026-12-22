/* =====================================================================
   Etapa 11 - as mensagens do RCO de cada operacao, em ordem

   A operacao pode ser alterada no Sicor depois da contratacao. No caso 6
   a agencia trocou o CAR e a gleba depois da defesa, e PRT_BEM passou a
   guardar o CAR novo. O da contratacao fica na mensagem de inclusao.

   prova_msg      as mensagens da cedula: tipo (COR0005 e outros), estado,
                  indicador de inclusao. O numero da mensagem comeca pela
                  data e hora (AAAAMMDDHHMM), e a ordem sai dele.

   prova_prt_cod  o proprietario por mensagem (PRT_BEM_RLCD_MSG), pelo
                  CD_MSG das mensagens: a chave achada na 0.5.1.

   0.5.2:
   prova_tip_est  o dominio TIP_EST_MSG: o texto de cada CD_EST_MSG. Os
                  casos 3 e 4 tem COR0005 com estado 5 e um terceiro CAR.

   0.5.3:
   prova_prt_bem  o CAR da operacao hoje (PRT_BEM.NR_CAR), pela cedula. Diz
                  se uma alteracao respondida (estado 5) valeu: no caso 6
                  o CAR novo ficou; nos casos 3 e 4, nao.

   0.6.1: sairam as buscas de diagnostico ja respondidas, que varriam
   tabelas de 15 a 30 milhoes de linhas: pela cedula (prova_prt_msg, vazia),
   catalogo (prova_msg_cat), contagem (prova_prt_tam) e pelo CAR com upper()
   (prova_prt_car), que impede o indice. A prova levava uns 20 minutos.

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


        /* O proprietario por mensagem, pelo numero da mensagem (CD_MSG):
           a chave que a 0.5.1 achou. */
        create table work.prova_prt_cod as
        select * from connection to DB2RCO (
            select P.*
              from DB2RCO.PRT_BEM_RLCD_MSG P
             where P.CD_MSG in (
                   select B.CD_MSG
                     from DB2RCO.CDL_RRL C
                    inner join DB2RCO.MSG B
                       on B.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
                    where C.NR_UNCO_OPR in (&lista))
             fetch first 2000 rows only
              with ur
        );

        disconnect from DB2RCO;
    quit;

    proc sql;
        connect using DB2RCO;
        create table work.prova_prt_bem as
        select * from connection to DB2RCO (
            select
                DIGITS(C.NR_UNCO_OPR) as OPR_TXT,
                R.NR_CAR
              from DB2RCO.CDL_RRL C
             inner join DB2RCO.PRT_BEM R
                on R.NR_CAD_CDL_RRL = C.NR_CAD_CDL_RRL
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );
        disconnect from DB2RCO;
    quit;

    /* Dominio dos estados: so codigos e textos, nenhum dado de cliente. */
    proc sql;
        connect using DB2RCO;
        create table work.prova_tip_est as
        select * from connection to DB2RCO (
            select * from DB2RCO.TIP_EST_MSG with ur
        );
        disconnect from DB2RCO;
    quit;

%mend prova_mensagens;

%prova_mensagens;
