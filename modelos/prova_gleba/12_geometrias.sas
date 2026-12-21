/* =====================================================================
   Etapa 12 - geometria da gleba e do CAR, para os mapas do parecer

   prova_geo     o WKT de cada gleba da prova e das versoes do CAR que
                 interessam ao parecer: a vigente em alguma data de emissao
                 da prova (o CAR na contratacao) e a mais recente de cada
                 CAR (o CAR hoje, e o CAR novo da defesa).
   prova_geo_col o tamanho declarado de TX_EST_CAR no Oracle: a 0.5.3
                 mostrou "Cancelad", e falta saber se o corte e da coluna.
   prova_geo_cat colunas do RCO com cara de geometria (WKT, coordenada,
                 LOB): a COR0001 e a COR0005 levam a gleba em WKT ao Bacen,
                 e o RCO pode guardar a geometria por mensagem.

   UMA FATIA POR LINHA. A consulta_car traz o WKT em oito colunas de 4.000
   caracteres e corta acima de 32.000. Aqui cada fatia e uma linha
   (PARTE 1, 2, 3...), e o Python junta as fatias pela ordem: nao ha teto
   de 32.767 do SAS. TAM_WKT e o tamanho total no Oracle, para conferir
   que nada se perdeu no caminho.

   A conversao para WKT e feita uma vez por geometria: o ROWNUM na
   subconsulta impede o Oracle de fundi-la com a juncao das fatias, o que
   refaria a conversao para cada fatia. Nao se usa a dica MATERIALIZE
   porque, dentro de macro, o SAS apaga o comentario que a carrega.

   As medidas continuam vindo do Oracle (etapas 6 e 9). O WKT serve para
   desenhar.
   ===================================================================== */

%macro prova_geo;

    %local objetos datas;

    /* Datas de emissao das cedulas da prova, como literais do Oracle. Uma
       data por linha: a versao do CAR vigente em qualquer uma delas entra.
       Funciona com DT_EMS em data ou em data e hora. */
    %let datas=;
    %if %sysfunc(exist(work.prova_cdl)) %then %do;
        proc sql noprint;
            select distinct
                   cats("select to_date('",
                        put(ifn(DT_EMS > 1e6, datepart(DT_EMS), DT_EMS), yymmdd10.),
                        "', 'YYYY-MM-DD') as D from dual")
              into :datas separated by " union all "
              from work.prova_cdl
             where not missing(DT_EMS);
        quit;
    %end;
    %if %length(%superq(datas)) = 0 %then
        %let datas=select cast(null as date) as D from dual;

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

    %if %length(%superq(objetos)) = 0 and %length(%superq(prova_cars)) = 0 %then %do;
        %put NOTE: Sem gleba nem CAR para desenhar.;
        %return;
    %end;

    proc sql;
        connect using ORASIG;

        create table work.prova_geo as
        select * from connection to ORASIG (
            with datas as (
                &datas
            ),
            geo as (
                select TIPO, ID, VERSAO, DT_INC_VGC, DT_FIM_VGC, SRID,
                       SDO_UTIL.TO_WKTGEOMETRY(GEOM) as WKT,
                       rownum as RN
                  from (
                    %if %length(%superq(objetos)) %then %do;
                    select 'GLEBA'                         as TIPO,
                           to_char(g.cd_obj_espa_glba)     as ID,
                           cast(null as varchar2(40))      as VERSAO,
                           cast(null as date)              as DT_INC_VGC,
                           cast(null as date)              as DT_FIM_VGC,
                           g.gem_dois_dim_obj_espa.sdo_srid as SRID,
                           g.gem_dois_dim_obj_espa         as GEOM
                      from orasig.obj_espa_cptd_glba g
                     where g.cd_obj_espa_glba in (&objetos)
                       and g.gem_dois_dim_obj_espa is not null
                    %end;
                    %if %length(%superq(objetos)) and %length(%superq(prova_cars)) %then %do;
                    union all
                    %end;
                    %if %length(%superq(prova_cars)) %then %do;
                    select 'CAR',
                           c.CD_CAR,
                           to_char(c.CD_IDFR_CAR),
                           c.DT_INC_VGC,
                           c.DT_FIM_VGC,
                           c.OG_CAR.sdo_srid,
                           c.OG_CAR
                      from ORASIG.CAR_ORG_EXNO c
                     where c.CD_CAR in (&prova_cars)
                       and c.OG_CAR is not null
                       and (exists (select 1 from datas
                                     where trunc(c.DT_INC_VGC) <= datas.D
                                       and (c.DT_FIM_VGC is null or c.DT_FIM_VGC > datas.D))
                            or c.DT_INC_VGC = (select max(c2.DT_INC_VGC)
                                                 from ORASIG.CAR_ORG_EXNO c2
                                                where c2.CD_CAR = c.CD_CAR))
                    %end;
                  )
            )
            select geo.TIPO,
                   geo.ID,
                   geo.VERSAO,
                   geo.DT_INC_VGC,
                   geo.DT_FIM_VGC,
                   geo.SRID,
                   DBMS_LOB.GETLENGTH(geo.WKT)                          as TAM_WKT,
                   k.N                                                  as PARTE,
                   DBMS_LOB.SUBSTR(geo.WKT, 4000, (k.N - 1) * 4000 + 1) as WKT_PARTE
              from geo
              join (select level as N from dual connect by level <= 250) k
                on (k.N - 1) * 4000 < DBMS_LOB.GETLENGTH(geo.WKT)
             order by geo.TIPO, geo.ID, geo.DT_INC_VGC, k.N
        );

        create table work.prova_geo_col as
        select * from connection to ORASIG (
            select TABLE_NAME, COLUMN_NAME, DATA_TYPE, DATA_LENGTH, CHAR_LENGTH, CHAR_USED
              from ALL_TAB_COLUMNS
             where OWNER = 'ORASIG'
               and TABLE_NAME = 'CAR_ORG_EXNO'
               and COLUMN_NAME = 'TX_EST_CAR'
        );

        disconnect from ORASIG;
    quit;

%mend prova_geo;

%prova_geo;

/* So o catalogo do DB2: nenhum dado de cliente. */
proc sql;
    connect using DB2RCO;

    create table work.prova_geo_cat as
    select * from connection to DB2RCO (
        select c.TBNAME, c.NAME, c.COLTYPE, c.LENGTH
          from SYSIBM.SYSCOLUMNS c
         where c.TBCREATOR = 'DB2RCO'
           and (c.NAME like '%WKT%'
                or c.NAME like '%GEO%'
                or c.NAME like '%CRD%'
                or c.NAME like '%LAT%'
                or c.NAME like '%LGTD%'
                or c.NAME like '%PLGN%'
                or c.COLTYPE in ('CLOB', 'BLOB', 'DBCLOB'))
         order by c.TBNAME, c.COLNO
         with ur
    );

    disconnect from DB2RCO;
quit;
