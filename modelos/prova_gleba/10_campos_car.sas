/* =====================================================================
   Etapa 10 - colunas de CAR nos schemas da operacao

   Um parecer favoravel diz que "um outro CAR foi habilitado na operacao".
   Se isso fica gravado, ha uma coluna de CAR ligada a operacao ou a
   cedula. Esta etapa le so o catalogo do DB2, nenhum dado de cliente: as
   colunas com CAR no nome e, para cada tabela, a chave que a liga a
   operacao, se houver.

   O diagnostico/prova_gleba.py usa esta lista para ler os valores das
   operacoes da prova.
   ===================================================================== */

proc sql;
    connect using DB2COP;

    create table work.prova_cat_car as
    select * from connection to DB2COP (
        select
            c.TBCREATOR,
            c.TBNAME,
            c.NAME,
            c.COLTYPE,
            c.LENGTH,
            (select min(k.NAME)
               from SYSIBM.SYSCOLUMNS k
              where k.TBCREATOR = c.TBCREATOR
                and k.TBNAME = c.TBNAME
                and k.NAME in ('NR_UNCO_OPR', 'NR_UNCO_CTR_OPR', 'NR_CAD_CDL_RRL'))
                as CHAVE
          from SYSIBM.SYSCOLUMNS c
         where c.TBCREATOR in ('DB2RCO', 'DB2COP', 'DB2GST', 'DB2OPR')
           and c.NAME like '%CAR%'
         order by c.TBCREATOR, c.TBNAME, c.NAME
         with ur
    );

    disconnect from DB2COP;
quit;
