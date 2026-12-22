/* =====================================================================
   Etapa 9 - quanto do CAR antigo esta dentro do CAR novo

   Nos pareceres favoraveis o cliente apresenta, na defesa, um CAR novo
   que substitui o informado na operacao. O analista mede quanto do CAR
   antigo o novo incorpora (98,81% e 100% nos casos de referencia). A
   gleba contra o CAR novo ja sai da etapa 6, porque o CAR novo tambem
   entra na lista de CARs.

   Cada par chega como ANTIGO>NOVO. Cada codigo e conferido antes de
   entrar no literal do Oracle: so letras, digitos e hifen.

   As versoes do antigo escolhidas na etapa 5 (a da contratacao e a mais
   recente) contra a versao vigente do novo. Na 0.6.0 eram todas: 2.433
   intersecoes.
   ===================================================================== */

%macro prova_car_novo;

    %local pares;

    %if not %sysfunc(exist(work.p_pares_car)) %then %do;
        %put NOTE: Nenhum CAR novo informado.;
        %return;
    %end;

    data work.prova_pares;
        set work.p_pares_car;
        length ANTIGO NOVO $60;
        ANTIGO = strip(scan(PAR_CAR, 1, ">"));
        NOVO = strip(scan(PAR_CAR, 2, ">"));
        /* strip: a variavel $60 volta completada com brancos, e o "$" da
           expressao nao casa com eles. Sem isso nenhum par passava. */
        if prxmatch("/^[A-Za-z0-9-]+$/", strip(ANTIGO))
           and prxmatch("/^[A-Za-z0-9-]+$/", strip(NOVO));
        keep ANTIGO NOVO;
    run;

    proc sql noprint;
        select distinct catx(" ",
                   cats("select '", ANTIGO, "' as CD_ANTIGO,"),
                   cats("'", NOVO, "' as CD_NOVO from dual"))
          into :pares separated by " union all "
          from work.prova_pares;
    quit;

    %if %length(%superq(pares)) = 0 %then %do;
        %put NOTE: Nenhum par de CAR valido.;
        %return;
    %end;

    proc sql;
        connect using ORASIG;

        create table work.prova_car_novo as
        select * from connection to ORASIG (
            with pares as (&pares)
            select
                p.CD_ANTIGO,
                p.CD_NOVO,
                to_char(a.CD_IDFR_CAR) as CD_IDFR_CAR,
                a.DT_INC_VGC,
                a.DT_FIM_VGC,
                a.TX_EST_CAR,
                n.DT_INC_VGC as NOVO_INC_VGC,
                n.TX_EST_CAR as NOVO_EST_CAR,
                sdo_geom.sdo_area(a.OG_CAR, 0.05) / 10000 as AREA_ANTIGO_HA,
                sdo_geom.sdo_area(n.OG_CAR, 0.05) / 10000 as AREA_NOVO_HA,
                nvl(sdo_geom.sdo_area(
                    sdo_geom.sdo_intersection(a.OG_CAR, n.OG_CAR, 0.05),
                    0.05), 0) / 10000
                    as AREA_COMUM_HA
              from pares p
              join ORASIG.CAR_ORG_EXNO a on a.CD_CAR = p.CD_ANTIGO
              join ORASIG.CAR_ORG_EXNO n on n.CD_CAR = p.CD_NOVO
             where (n.DT_FIM_VGC is null or n.DT_FIM_VGC > sysdate)
               %if %symexist(prova_versoes) %then %if %length(%superq(prova_versoes)) %then
               and a.CD_IDFR_CAR in (&prova_versoes);
        );

        disconnect from ORASIG;
    quit;

%mend prova_car_novo;

%prova_car_novo;
