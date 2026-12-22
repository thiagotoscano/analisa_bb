/* =====================================================================
   Etapa 12 - geometria da gleba e do CAR, para os mapas do parecer

   prova_geo     o WKT de cada gleba da prova e das versoes do CAR que
                 interessam ao parecer: a vigente em alguma data de emissao
                 da prova (o CAR na contratacao) e a mais recente de cada
                 CAR (o CAR hoje, e o CAR novo da defesa).

   A 0.6.0 procurou no catalogo do RCO colunas com cara de geometria (WKT,
   coordenada, LOB) e nao achou nenhuma: a gleba em WKT das COR0001 e
   COR0005 nao fica guardada no RCO. A busca saiu.

   As versoes do CAR sao as escolhidas na etapa 5 (prova_car_sel): a de
   cada data de emissao e a mais recente.

   UMA FATIA POR LINHA. A consulta_car traz o WKT em oito colunas de 4.000
   caracteres e corta acima de 32.000. Aqui cada fatia e uma linha
   (PARTE 1, 2, 3...), e o Python junta as fatias pela ordem: nao ha teto
   de 32.767 do SAS. TAM_WKT e o tamanho total no Oracle, para conferir
   que nada se perdeu no caminho.

   DUAS CONSULTAS CURTAS, NAO UMA LONGA. Na 0.6.1 esta etapa levou 25 min
   dos 28 da prova. O gerador de fatias (connect by level <= 250) entrava
   como lado de fora da juncao, e o Oracle refazia a leitura das
   geometrias para cada uma das 250 linhas: 250 x 6 s. Agora a primeira
   consulta mede quantas fatias a maior geometria precisa (uma leitura), e
   a segunda gera so essas fatias: com uma fatia, sao duas leituras.

   ESPACO VIRA "_". O SAS apaga espaco no fim de texto; uma fatia que
   terminasse em espaco chegaria emendada errada. O Oracle troca espaco
   por "_" (que o WKT nao usa) e o Python destroca ao juntar.

   As medidas continuam vindo do Oracle (etapas 6 e 9). O WKT serve para
   desenhar.
   ===================================================================== */

%macro prova_geo_fonte;
    %if %length(%superq(objetos)) %then %do;
    select 'GLEBA'                          as TIPO,
           to_char(g.cd_obj_espa_glba)      as ID,
           cast(null as varchar2(40))       as VERSAO,
           cast(null as date)               as DT_INC_VGC,
           cast(null as date)               as DT_FIM_VGC,
           g.gem_dois_dim_obj_espa.sdo_srid as SRID,
           g.gem_dois_dim_obj_espa          as GEOM
      from orasig.obj_espa_cptd_glba g
     where g.cd_obj_espa_glba in (&objetos)
       and g.gem_dois_dim_obj_espa is not null
    %end;
    %if %length(%superq(objetos)) and %length(%superq(prova_cars)) %then %do;
    union all
    %end;
    %if %length(%superq(prova_cars)) %then %do;
    select 'CAR'                  as TIPO,
           c.CD_CAR               as ID,
           to_char(c.CD_IDFR_CAR) as VERSAO,
           c.DT_INC_VGC           as DT_INC_VGC,
           c.DT_FIM_VGC           as DT_FIM_VGC,
           c.OG_CAR.sdo_srid      as SRID,
           c.OG_CAR               as GEOM
      from ORASIG.CAR_ORG_EXNO c
     where c.CD_CAR in (&prova_cars)
       and c.OG_CAR is not null
       %if %length(%superq(prova_versoes)) %then
       and c.CD_IDFR_CAR in (&prova_versoes);
       %else
       and c.DT_INC_VGC = (select max(c2.DT_INC_VGC)
                             from ORASIG.CAR_ORG_EXNO c2
                            where c2.CD_CAR = c.CD_CAR);
    %end;
%mend prova_geo_fonte;

%macro prova_geo;

    %local objetos partes;

    %let objetos=;
    %if %sysfunc(exist(work.prova_objetos)) %then %do;
        proc sql noprint;
            select distinct cats("'", ID, "'")
              into :objetos separated by ", "
              from work.prova_objetos
             where prxmatch("/^[0-9]+$/", strip(ID)) > 0;
        quit;
    %end;

    %if not %symexist(prova_cars) %then %let prova_cars=;
    %if not %symexist(prova_versoes) %then %let prova_versoes=;

    %if %length(%superq(objetos)) = 0 and %length(%superq(prova_cars)) = 0 %then %do;
        %put NOTE: Sem gleba nem CAR para desenhar.;
        %return;
    %end;

    /* 1. Quantas fatias de 4.000 a maior geometria precisa. */
    %let partes=0;
    proc sql noprint;
        connect using ORASIG;
        select PARTES into :partes trimmed from connection to ORASIG (
            select nvl(max(ceil(DBMS_LOB.GETLENGTH(SDO_UTIL.TO_WKTGEOMETRY(GEOM)) / 4000)), 0)
                       as PARTES
              from ( %prova_geo_fonte )
        );
        disconnect from ORASIG;
    quit;

    %if %length(%superq(partes)) = 0 %then %let partes=0;
    %put NOTE: Geometria: a maior precisa de &partes fatia(s) de 4.000 caracteres.;
    %if &partes = 0 %then %return;

    /* 2. As fatias, uma por linha. A conversao para WKT fica numa
          subconsulta com ROWNUM, que o Oracle nao funde com a juncao. */
    proc sql;
        connect using ORASIG;

        create table work.prova_geo as
        select * from connection to ORASIG (
            with geo as (
                select TIPO, ID, VERSAO, DT_INC_VGC, DT_FIM_VGC, SRID,
                       SDO_UTIL.TO_WKTGEOMETRY(GEOM) as WKT,
                       rownum as RN
                  from ( %prova_geo_fonte )
            )
            select geo.TIPO,
                   geo.ID,
                   geo.VERSAO,
                   geo.DT_INC_VGC,
                   geo.DT_FIM_VGC,
                   geo.SRID,
                   DBMS_LOB.GETLENGTH(geo.WKT) as TAM_WKT,
                   k.N                         as PARTE,
                   translate(DBMS_LOB.SUBSTR(geo.WKT, 4000, (k.N - 1) * 4000 + 1), ' ', '_')
                                               as WKT_PARTE
              from geo
              join (select level as N from dual connect by level <= &partes) k
                on (k.N - 1) * 4000 < DBMS_LOB.GETLENGTH(geo.WKT)
             order by geo.TIPO, geo.ID, geo.DT_INC_VGC, k.N
        );

        disconnect from ORASIG;
    quit;

%mend prova_geo;

%prova_geo;
