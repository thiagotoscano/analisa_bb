/* =====================================================================
   Etapa 13 - a identificacao da operacao (provas 0.6.4 a 0.6.6)

   O analista quer ver no topo: o numero unico, a operacao (COP, ou XER com
   o prefixo da agencia) e a dependencia, prefixo e nome.

   0.6.4 achou, pelo catalogo:
   - CDL_RRL tem SG_SIS_CDU_CDL (sistema condutor da cedula) e dois
     prefixos, CD_PRF_OGNL_CDU (original) e CD_PRF_ATU_CDU (atual);
   - CTR_OPR tem CD_PRF_DEPE_CDU, CD_PRF_DEPE_NEGR e CD_PRF_DEPE_EXEC;
   - DSCL_OPR tem NR_OPR (a etapa 7 passa a traze-lo);
   - nomes de dependencia em DB2MST.TAB_DEPE_CFMD_BCRO (NM_DEPE) e
     DB2MST.PTAT (NM_RDZ_PTAT).
   A busca pelo catalogo inteiro levou 1 min 50 s: saiu. Agora o catalogo
   so e lido pelo nome da tabela (indice), e em segundos.

   0.6.5: a chave nao tem SELECT no DB2MST (SQL0551N) e a PTAT so tem
   pontos de atendimento. As duas ficam so no catalogo.

   0.6.6: o dicionario de dados mostra copias da tabela de dependencias
   em schemas que a chave ja le. Cada uma e tentada; a coluna do prefixo
   e a do nome sao escolhidas pelo catalogo (ver %prova_depe_de), e o
   relatorio lista todas as colunas delas, para acertar se a escolha
   errar:
     DB2COP.TB_DEPENDENCIA       "DEPENDENCIA - Base MST"
     DB2MCO.TB_DEPENDENCIA___B   "DEPENDENCIA - Base MST"
     DB2MCI.DEPENDENCIA          "DEPENDENCIA"
     DB2RCO.DEPE                 "DEPENDENCIA"

   0.6.7: o analista achou DB2MCI.TAB_DEPENDENCIA, a mais provavel. Ela
   guarda o historico do nome: vale a linha com DTA_ENCERRAMENTO em
   31/12/9999. E a primeira tentada.

   prova_cat_ident  todas as colunas das tabelas da operacao e das de
                    dependencia (so nomes, nenhum dado).
   prova_cdl_tudo   a cedula inteira (CDL_RRL.*).
   prova_opr_bc_tudo a operacao no Bacen inteira (OPR_NO_BC.*).
   prova_depe       prefixo e nome, de cada tabela de dependencia que
                    responder, para os prefixos das linhas da operacao.
                    Prefixo e nome de agencia nao sao dado de cliente.
   ===================================================================== */

%macro prova_depe_de(dono, tabela, fim=, uf=);
    /* Le o nome da dependencia numa tabela. As colunas vem do catalogo:
         prefixo  a primeira com PRF ou PREF no nome, as com DEPE antes;
         nome     NM_DEPE, NOM_DEPE, ou a primeira de texto NM.../NOM...,
                  as com DEPE antes e as reduzidas (RDZ) depois.
       Prefixo de texto vai com e sem zeros a esquerda.
       fim=  coluna da data de encerramento: so vale a linha em 31/12/9999,
             o nome vigente. DATE() serve para DATE, TIMESTAMP e texto.
       uf=   coluna da sigla da UF da dependencia, se a tabela tiver. */
    %local col_prf tipo_prf tam_prf col_nome valores tem_fim vigente tem_uf col_uf;
    %let col_prf=;
    %let col_nome=;

    proc sql noprint outobs=1;
        select strip(NAME), strip(COLTYPE), LENGTH
          into :col_prf trimmed, :tipo_prf trimmed, :tam_prf trimmed
          from work.prova_cat_ident
         where strip(TBCREATOR) = "&dono" and strip(TBNAME) = "&tabela"
           and (index(NAME, "PRF") > 0 or index(NAME, "PREF") > 0)
         order by case when index(NAME, "DEPE") > 0 then 0 else 1 end, COLNO;
    quit;

    proc sql noprint outobs=1;
        select strip(NAME) into :col_nome trimmed
          from work.prova_cat_ident
         where strip(TBCREATOR) = "&dono" and strip(TBNAME) = "&tabela"
           and strip(COLTYPE) in ("CHAR", "VARCHAR")
           and (NAME like "NM%" or NAME like "NOM%")
         order by case strip(NAME) when "NM_DEPE" then 0 when "NOM_DEPE" then 1 else 2 end,
                  case when index(NAME, "DEPE") > 0 then 0 else 1 end,
                  case when index(NAME, "RDZ") > 0 then 1 else 0 end,
                  COLNO;
    quit;

    %if %length(&col_prf) = 0 or %length(&col_nome) = 0 %then %do;
        %put NOTE: PROVA_DEPE &dono..&tabela sem coluna de prefixo (&col_prf) ou de nome (&col_nome) no catalogo.;
        %return;
    %end;

    %if &tipo_prf = CHAR or &tipo_prf = VARCHAR %then %do;
        %if &tam_prf > 12 %then %let tam_prf = 12;
        proc sql noprint;
            select distinct V into :valores separated by ", "
              from (select cats("'", put(PRF, z&tam_prf..), "'") as V from work.prova_prf
                    union
                    select cats("'", put(PRF, 12. -l), "'") as V from work.prova_prf);
        quit;
    %end;
    %else %let valores = &prefixos;

    %let vigente=;
    %if %length(&fim) %then %do;
        %let tem_fim=0;
        proc sql noprint;
            select count(*) into :tem_fim trimmed
              from work.prova_cat_ident
             where strip(TBCREATOR) = "&dono" and strip(TBNAME) = "&tabela"
               and strip(NAME) = "&fim";
        quit;
        %if &tem_fim > 0 %then %let vigente = and DATE(&fim) = '9999-12-31';
        %else %put NOTE: PROVA_DEPE &dono..&tabela sem a coluna &fim: vale toda linha.;
    %end;

    %let col_uf=;
    %let tem_uf=0;
    %if %length(&uf) %then %do;
        proc sql noprint;
            select count(*) into :tem_uf trimmed
              from work.prova_cat_ident
             where strip(TBCREATOR) = "&dono" and strip(TBNAME) = "&tabela"
               and strip(NAME) = "&uf";
        quit;
        %if &tem_uf > 0 %then %let col_uf = , &uf as UF_BRUTO;
        %else %put NOTE: PROVA_DEPE &dono..&tabela sem a coluna &uf: sem UF.;
    %end;

    %put NOTE: PROVA_DEPE &dono..&tabela: prefixo &col_prf (&tipo_prf), nome &col_nome &vigente..;

    %if %sysfunc(exist(work.prova_depe_1)) %then %do;
        proc delete data=work.prova_depe_1; run;
    %end;

    proc sql;
        connect using DB2COP;
        create table work.prova_depe_1 as
        select * from connection to DB2COP (
            select &col_prf as PRF_BRUTO, &col_nome as NM_BRUTO &col_uf
              from &dono..&tabela
             where &col_prf in (&valores)
                   &vigente
              with ur
        );
        disconnect from DB2COP;
    quit;

    %if not %sysfunc(exist(work.prova_depe_1)) %then %return;

    /* prefixo sempre em texto, sem zero a esquerda: a tabela pode guarda-lo
       como numero ou como texto */
    data work.prova_depe_1(keep=ORIGEM PRF NM_DEPE UF);
        length ORIGEM $60 PRF $12 NM_DEPE $200 UF $2;
        set work.prova_depe_1;
        ORIGEM = "&dono..&tabela..&col_nome";
        PRF = cats(input(compress(cats(PRF_BRUTO), , "kd"), ?? 12.));
        NM_DEPE = strip(NM_BRUTO);
        %if &tem_uf > 0 %then %do;
        UF = upcase(strip(UF_BRUTO));
        %end;
    run;

    proc append base=work.prova_depe data=work.prova_depe_1 force; run;
%mend prova_depe_de;

%macro prova_ident;

    %local lista prefixos n i;

    proc sql;
        connect using DB2COP;

        create table work.prova_cat_ident as
        select * from connection to DB2COP (
            select c.TBCREATOR, c.TBNAME, c.NAME, c.COLTYPE, c.LENGTH, c.COLNO
              from SYSIBM.SYSCOLUMNS c
             where (c.TBCREATOR = 'DB2RCO' and c.TBNAME in ('CDL_RRL', 'OPR_NO_BC'))
                or (c.TBCREATOR = 'DB2COP' and c.TBNAME in ('DSCL_OPR', 'TCOP100'))
                or (c.TBCREATOR = 'DB2OPR' and c.TBNAME = 'CTR_OPR')
                or (c.TBCREATOR = 'DB2MST' and c.TBNAME in ('TAB_DEPE_CFMD_BCRO', 'PTAT'))
                or (c.TBCREATOR = 'DB2COP' and c.TBNAME = 'TB_DEPENDENCIA')
                or (c.TBCREATOR = 'DB2MCO' and c.TBNAME = 'TB_DEPENDENCIA___B')
                or (c.TBCREATOR = 'DB2MCI' and c.TBNAME in ('DEPENDENCIA', 'TAB_DEPENDENCIA'))
                or (c.TBCREATOR = 'DB2RCO' and c.TBNAME = 'DEPE')
             order by c.TBCREATOR, c.TBNAME, c.COLNO
              with ur
        );

        disconnect from DB2COP;
    quit;

    proc sql noprint;
        select distinct compress(NR_UNCO_OPR, , "kd")
          into :lista separated by ", "
          from work.p_operacoes
         where verify(compress(NR_UNCO_OPR, , "kd"), "0 ") > 0;
    quit;

    %if %length(%superq(lista)) = 0 %then %return;

    proc sql;
        connect using DB2RCO;

        create table work.prova_cdl_tudo as
        select * from connection to DB2RCO (
            select DIGITS(C.NR_UNCO_OPR) as OPR_TXT, C.*
              from DB2RCO.CDL_RRL C
             where C.NR_UNCO_OPR in (&lista)
              with ur
        );

        create table work.prova_opr_bc_tudo as
        select * from connection to DB2RCO (
            select DIGITS(O.NR_UNCO_OPR) as OPR_TXT, O.*
              from DB2RCO.OPR_NO_BC O
             where O.NR_UNCO_OPR in (&lista)
              with ur
        );

        disconnect from DB2RCO;
    quit;

    /* Os prefixos: toda coluna numerica CD_PRF... das linhas da operacao. */
    %let n=0;
    proc sql noprint;
        select count(*) into :n trimmed
          from dictionary.columns
         where libname = "WORK"
           and memname in ("PROVA_CDL_TUDO", "PROVA_OPR_BC_TUDO", "PROVA_CTR")
           and upcase(name) like "CD^_PRF%" escape "^"
           and type = "num";
    quit;
    %if &n = 0 %then %do;
        %put NOTE: Nenhuma coluna CD_PRF numerica nas linhas da operacao.;
        %return;
    %end;
    proc sql noprint;
        select memname, name into :ds1-:ds&n, :col1-:col&n
          from dictionary.columns
         where libname = "WORK"
           and memname in ("PROVA_CDL_TUDO", "PROVA_OPR_BC_TUDO", "PROVA_CTR")
           and upcase(name) like "CD^_PRF%" escape "^"
           and type = "num";
    quit;

    data work.prova_prf;
        length PRF 8;
        stop;
    run;
    %do i = 1 %to &n;
        proc sql;
            insert into work.prova_prf
            select distinct &&col&i from work.&&ds&i where &&col&i > 0;
        quit;
    %end;
    %let prefixos=;
    proc sql noprint;
        select distinct put(PRF, 8. -l) into :prefixos separated by ", "
          from work.prova_prf;
    quit;

    %if %length(%superq(prefixos)) = 0 %then %return;

    %if %sysfunc(exist(work.prova_depe)) %then %do;
        proc delete data=work.prova_depe; run;
    %end;
    /* DB2MST.TAB_DEPE_CFMD_BCRO e PTAT: so no catalogo (ver 0.6.5) */
    %prova_depe_de(DB2MCI, TAB_DEPENDENCIA, fim=DTA_ENCERRAMENTO, uf=END_SIGL_UF);
    %prova_depe_de(DB2COP, TB_DEPENDENCIA);
    %prova_depe_de(DB2MCO, TB_DEPENDENCIA___B);
    %prova_depe_de(DB2MCI, DEPENDENCIA);
    %prova_depe_de(DB2RCO, DEPE);

%mend prova_ident;

%prova_ident;
