/* =====================================================================
   Etapa 1 - tabelas de dominio
   ---------------------------------------------------------------------
   Vem das code tasks do .egp: tipo_proposta, Program, Program 2 e
   Tipo Astec. Sao listas fixas, sem parametro e sem fonte externa.

   No Enterprise Guide eram quatro tasks separadas, executadas por
   clique e em qualquer ordem. Juntar as quatro aqui e seguro porque
   nenhuma depende das outras, e reduz de quatro para uma as submissoes.
   ===================================================================== */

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
