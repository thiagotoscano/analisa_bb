/* =====================================================================
   Etapa 2 - caminho A: DB2COP.LCZC_GEO_EPRD_OBJ

   ORIGEM, na saida, diz qual numero casou: PROPOSTA, CONTRATO, INTERNO ou
   UNICO. E a resposta que falta para escrever a captura definitiva.

   Pass-through com DIGITS: a comparacao acontece no DB2, com o numero
   inteiro. Pela LIBNAME, 17 digitos virariam numerico do SAS e poderiam
   perder o ultimo.

   G.* e de proposito: a tabela pode ter uma coluna que diga se o objeto e
   proposta ou operacao, e o dicionario nao lista colunas.
   ===================================================================== */

%macro prova_cop;

    %local lista;

    proc sql noprint;
        select distinct CHAVE into :lista separated by ","
          from work.prova_chaves;
    quit;

    %if %length(%superq(lista)) = 0 %then %do;
        %put NOTE: Nenhuma chave para procurar no COP.;
        %return;
    %end;

    proc sql;
        connect using DB2COP;

        create table work.prova_cop_bruto as
        select * from connection to DB2COP (
            select
                DIGITS(G.NR_OBJ_NEG_CRD) as OBJ_TXT,
                DIGITS(G.NR_UTZO_GER)    as UTZO_TXT,
                G.*
              from DB2COP.LCZC_GEO_EPRD_OBJ G
             where G.NR_OBJ_NEG_CRD in (&lista)
              with ur
        );

        disconnect from DB2COP;

        create table work.prova_cop as
        select c.NR_UNCO_OPR, c.ORIGEM, b.*
          from work.prova_chaves c
         inner join work.prova_cop_bruto b
            on c.CHAVE = prxchange("s/^0+//", 1, strip(b.OBJ_TXT))
         order by c.NR_UNCO_OPR, c.ORIGEM;
    quit;

%mend prova_cop;

%prova_cop;
