/* =====================================================================
   Etapa 8 - o contrato da operacao (DB2OPR.CTR_OPR)

   Em dois casos a data de formalizacao do parecer nao bateu com a emissao
   da cedula nem com o TCOP183. Esta etapa traz a linha inteira do
   contrato, e o relatorio procura, em todas as colunas de data, qual
   tem a data escrita no parecer.

   Lista separada por virgula e espaco: ver a etapa 2.
   ===================================================================== */

%macro prova_ctr;

    %local lista;

    proc sql noprint;
        select distinct compress(NR_UNCO_OPR, , "kd")
          into :lista separated by ", "
          from work.p_operacoes
         where verify(compress(NR_UNCO_OPR, , "kd"), "0 ") > 0;
    quit;

    %if %length(%superq(lista)) = 0 %then %return;

    proc sql;
        connect using DB2OPR;

        create table work.prova_ctr as
        select * from connection to DB2OPR (
            select DIGITS(C.NR_UNCO_CTR_OPR) as OPR_TXT, C.*
              from DB2OPR.CTR_OPR C
             where C.NR_UNCO_CTR_OPR in (&lista)
              with ur
        );

        disconnect from DB2OPR;
    quit;

%mend prova_ctr;

%prova_ctr;
