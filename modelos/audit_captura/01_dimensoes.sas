/* =====================================================================
   Etapa 1 - tabelas de dominio e as duas macros de leitura em lotes
   ---------------------------------------------------------------------
   Vem das code tasks do .egp: tipo_proposta, Program, Program 2 e
   Tipo Astec. Sao listas fixas, sem parametro e sem fonte externa.

   No Enterprise Guide eram quatro tasks separadas, executadas por
   clique e em qualquer ordem. Juntar as quatro aqui e seguro porque
   nenhuma depende das outras, e reduz de quatro para uma as submissoes.

   POR QUE LER EM LOTES (versao 2.0.0)
   No .egp, cada juncao entre uma tabela da WORK e uma tabela grande do
   DB2 (TCOP117, CLIENTE, CTR_OPR, END_CLI) fazia o SAS trazer a tabela
   do DB2 inteira para juntar do lado de ca: 11 a 65 minutos cada, 2 h 29
   min no total para 24 operacoes (original/egp_atualizado.sas). Aqui a
   lista de chaves vai junto, no WHERE, por SQL direto ao banco: o DB2
   devolve so as linhas das operacoes pedidas. E o que a prova da gleba
   ja faz e a deixa em poucos minutos.

   %audit_chaves     monta WORK.<saida> com a coluna CHAVE (so digitos,
                     sem zero a esquerda) a partir de uma coluna.
   %audit_em_lotes   roda a macro de consulta uma vez por lote de chaves,
                     com a lista em &audit_lista, e junta o que voltou.
                     Lote de 500: a lista cabe folgada numa macro
                     variavel (64 KB) e no IN do DB2. No Oracle o IN aceita
                     ate 1.000 itens; la o lote e 900, como no GerarGlebas.
                     Sem nenhuma chave, roda uma vez com uma chave que nao
                     existe, so para criar a tabela vazia com as colunas
                     certas - as etapas seguintes contam com ela.
   ===================================================================== */

%macro audit_chaves(saida=, de=, coluna=, acrescentar=0);
    data work._audit_novas(keep=CHAVE);
        length CHAVE $20;
        set &de(keep=&coluna);
        /* cats serve para coluna numerica e de texto; as chaves daqui
           (proposta, bem, cliente) cabem com folga nos 15 digitos exatos */
        CHAVE = compress(cats(&coluna), , "kd");
        if verify(CHAVE, "0 ") > 0 then do;
            CHAVE = substr(CHAVE, verify(CHAVE, "0"));
            output;
        end;
    run;

    %if &acrescentar = 1 and %sysfunc(exist(work.&saida)) %then %do;
        proc append base=work.&saida data=work._audit_novas force; run;
    %end;
    %else %do;
        data work.&saida; set work._audit_novas; run;
    %end;
%mend audit_chaves;

%macro audit_em_lotes(chaves=, consulta=, saida=, lote=500, aspas=0);
    %local lotes i;
    %global audit_lista;

    proc sort data=work.&chaves out=work._audit_ch nodupkey;
        by CHAVE;
    run;

    data work._audit_ch;
        set work._audit_ch;
        LOTE = ceil(_n_ / &lote);
    run;

    %let lotes = 0;
    proc sql noprint;
        select coalesce(max(LOTE), 0) into :lotes trimmed from work._audit_ch;
    quit;

    proc datasets lib=work nolist nowarn;
        delete &saida _audit_lote;
    quit;

    %if &lotes = 0 %then %do;
        %if &aspas = 1 %then %let audit_lista = '-1';
        %else %let audit_lista = -1;
        %&consulta;
        data work.&saida;
            set work._audit_lote;
            stop;
        run;
    %end;

    %do i = 1 %to &lotes;
        proc sql noprint;
            select %if &aspas = 1 %then cats("'", CHAVE, "'"); %else CHAVE;
              into :audit_lista separated by ", "
              from work._audit_ch
             where LOTE = &i;
        quit;

        %&consulta;

        proc append base=work.&saida data=work._audit_lote force;
        run;
    %end;

    %put NOTE: AUDIT &saida: &lotes lote(s) de ate &lote chaves.;
%mend audit_em_lotes;

proc sql;
    create table work.dim_tipo_proposta (
        COD_TIPO_PROP num format=best12.,
        Tipo_da_Proposta char(200)
    );

    insert into work.dim_tipo_proposta
        values (0, 'NAO DETERMINADO')
        values (1, 'ALTERACAO DE CONDICOES PACTUADAS')
        values (2, 'AJUSTE COMPOSITORIO')
        values (3, 'CONVENIO')
        values (4, 'ABERTURA DE TETO')
        values (5, 'CREDITO')
        values (6, 'PRORROGACAO DE VENCIMENTO')
        values (7, 'RENOVACAO DE OPERACAO/ITEM')
        values (8, 'UTILIZACAO DE TETO')
        values (9, 'RURAL RAPIDO');

    create table work.dim_situacao_proposta (
        COD_SITU_PROP num format=best12.,
        Situacao_da_Proposta char(200)
    );

    insert into work.dim_situacao_proposta
        values (100, 'EM PRE-ACOLHIMENTO')
        values (1,   'EM ACOLHIMENTO')
        values (2,   'ACOLHIDA')
        values (3,   'ANALISADA')
        values (4,   'DESPACHADA')
        values (5,   'FORMALIZADA')
        values (6,   'CANCELADA')
        values (7,   'COM DESISTENCIA')
        values (8,   'DE OPERACAO LIQUIDADA/CANCELADA')
        values (15,  'PROPOSTA EM PROCESSO DE FORMALIZACAO ASSINCRONA (EM LOTE)')
        values (94,  'DESPACHADA A SER CONDUZIDA EM OUTRO SISTEMA')
        values (95,  'FORMALIZADA E OPERACAO GERADA E CONDUZIDA EM OUTRO SISTEMA')
        values (98,  'DE OPERACAO LIQUIDADA/CANCELADA E CONDUZIDA EM OUTRO SISTEMA');

    create table work.estado_conducao (
        CD_EST_CDU num format=best12.,
        ESTADO_DE_CONDUCAO char(200)
    );

    insert into work.estado_conducao
        values (1,  'Ativa')
        values (2,  'Liquidada Encerrada Inativa')
        values (3,  'Transferida')
        values (4,  'Pendente de deferimento')
        values (5,  'Conta sem movimento')
        values (6,  'Bloqueada')
        values (7,  'Anulada Estornada')
        values (8,  'Cancelada Baixada')
        values (9,  'Recomprada')
        values (10, 'Deferida-Nao formalizada')
        values (11, 'Operacao ativa-Teto cancelado')
        values (12, 'Contas de compensacao')
        values (13, 'Indeferida');

    create table work.tipo_astec (
        COD_TIPO_ASTC num,
        TIPO_ASTEC char(120)
    );

    insert into work.tipo_astec
        values (1,  'ELABORACAO DO PLANO OU PROJETO DE ASSISTENCIA TECNICA (sem acompanhamento)')
        values (17, 'ASSIST.TECNICA PROPRIA - MUTUARIO (O Mutuario eh o tecnico)')
        values (18, 'ASSIST.TECNICA PROPRIA-TECNICO CONTRATADO (O Mutuario contrata um tecnico)')
        values (19, 'ASSIST.TECNICA INDIVIDUAL')
        values (20, 'ASSIST.TECNICA GRUPAL');

    create table work.dimensoes as
    select 'dim_tipo_proposta'     as tabela length=32, count(*) as linhas from work.dim_tipo_proposta
    union all
    select 'dim_situacao_proposta' as tabela length=32, count(*) as linhas from work.dim_situacao_proposta
    union all
    select 'estado_conducao'       as tabela length=32, count(*) as linhas from work.estado_conducao
    union all
    select 'tipo_astec'            as tabela length=32, count(*) as linhas from work.tipo_astec;
quit;
