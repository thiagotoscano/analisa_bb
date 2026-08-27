from __future__ import annotations

import os
from pathlib import Path
import pandas as pd
import streamlit as st
import saspy

from sas_programs import (
    build_libnames_program,
    columns_program,
    files_program,
    tables_program,
)

APP_DIR = Path(__file__).resolve().parent
CFG_FILE = APP_DIR / 'sas_config.py'

st.set_page_config(page_title='SAS ANL08 Explorer', page_icon='🗄️', layout='wide')
st.title('SAS ANL08 Explorer')
st.caption('SASApp_ANL08 | Libraries, tabelas, colunas e arquivos do servidor')


def reset_session() -> None:
    sas = st.session_state.pop('sas', None)
    if sas is not None:
        try:
            sas.endsas()
        except Exception:
            pass
    for key in ('libraries', 'tables', 'columns', 'connected_user'):
        st.session_state.pop(key, None)


def submit(sas, code: str, results: str = 'TEXT') -> dict:
    result = sas.submit(code, results=results)
    log = result.get('LOG', '')
    if 'ERROR:' in log.upper():
        raise RuntimeError(log)
    return result


def sas_df(sas, table: str, libref: str = 'WORK') -> pd.DataFrame:
    return sas.sasdata2dataframe(table=table, libref=libref)


with st.sidebar:
    st.header("Conexão SAS")
    st.text_input(
        "Servidor",
        value="SASApp_ANL08",
        disabled=True,
    )
    st.text_input(
        "Host IOM",
        value="sasanlapp8.intranet.bb.com.br",
        disabled=True,
    )
    st.text_input(
        "Porta IOM",
        value="8591",
        disabled=True,
    )

    user = st.text_input('Usuário SAS', value=os.getenv('SAS_USER', ''))
    password = st.text_input('Senha SAS', type='password')

    with st.expander('Conexões opcionais', expanded=False):
        st.caption('DB2 via authdomain DB2SAGRO não precisa de senha adicional.')
        db2_user = st.text_input('DB2I1481 usuário', value='DB2I1481')
        db2_password = st.text_input('DB2I1481 senha', type='password')
        exporta_user = st.text_input('EXPORTA usuário', value='leitor')
        exporta_password = st.text_input('EXPORTA senha', type='password')
        silo_user = st.text_input('SILO usuário', value='leitor')
        silo_password = st.text_input('SILO senha', type='password')

    connect = st.button('Conectar e executar THIAGO LIBNAMES', type='primary', use_container_width=True)
    disconnect = st.button('Desconectar', use_container_width=True)

if disconnect:
    reset_session()
    st.rerun()

if connect:
    reset_session()
    if not user or not password:
        st.error('Informe o usuário e a senha do SAS.')
    else:
        try:
            with st.spinner('Conectando ao SASApp_ANL08...'):
                sas = saspy.SASsession(
                    cfgname="ANL08",
                    cfgfile=str(CFG_FILE),
                    omruser=user,
                    omrpw=password,
                    prompt=False,
                )
                program = build_libnames_program(
                    db2_user=db2_user,
                    db2_password=db2_password,
                    exporta_user=exporta_user,
                    exporta_password=exporta_password,
                    silo_user=silo_user,
                    silo_password=silo_password,
                )
                result = sas.submit(program, results='TEXT')
                st.session_state.sas = sas
                st.session_state.connected_user = user
                st.session_state.last_log = result.get('LOG', '')
                st.session_state.libraries = sas_df(sas, 'py_libraries')
            st.success('Sessão SAS criada e programa THIAGO LIBNAMES executado.')
            st.rerun()
        except Exception as exc:
            reset_session()
            st.exception(exc)

sas = st.session_state.get('sas')
if sas is None:
    st.info('Use a barra lateral para conectar ao SASApp_ANL08.')
    st.stop()

st.success(f"Conectado como {st.session_state.get('connected_user', '')}")

tab_libs, tab_tables, tab_files, tab_sas, tab_log = st.tabs(
    ['Libraries', 'Tabelas e colunas', 'Files', 'Executar SAS', 'Log']
)

with tab_libs:
    libraries = st.session_state.get('libraries', pd.DataFrame())
    st.subheader('Libraries atribuídas')
    st.dataframe(libraries, use_container_width=True, hide_index=True)
    st.download_button(
        'Baixar inventário CSV',
        libraries.to_csv(index=False).encode('utf-8-sig'),
        file_name='anl08_libraries.csv',
        mime='text/csv',
    )

with tab_tables:
    libraries = st.session_state.get('libraries', pd.DataFrame())
    lib_col = next((c for c in libraries.columns if c.upper() == 'LIBNAME'), None)
    lib_options = sorted(libraries[lib_col].dropna().astype(str).unique()) if lib_col else []
    selected_lib = st.selectbox('Library', lib_options, key='selected_lib')

    if selected_lib and st.button('Carregar tabelas/views'):
        try:
            submit(sas, tables_program(selected_lib))
            st.session_state.tables = sas_df(sas, 'py_tables')
        except Exception as exc:
            st.exception(exc)

    tables = st.session_state.get('tables', pd.DataFrame())
    if not tables.empty:
        st.dataframe(tables, use_container_width=True, hide_index=True)
        mem_col = next((c for c in tables.columns if c.upper() == 'MEMNAME'), None)
        members = sorted(tables[mem_col].dropna().astype(str).unique()) if mem_col else []
        selected_member = st.selectbox('Tabela/view', members)
        c1, c2 = st.columns(2)
        if c1.button('Carregar colunas'):
            try:
                submit(sas, columns_program(selected_lib, selected_member))
                st.session_state.columns = sas_df(sas, 'py_columns')
            except Exception as exc:
                st.exception(exc)
        sample_n = c2.number_input('Linhas da amostra', min_value=1, max_value=1000, value=20)
        if st.button('Visualizar amostra'):
            try:
                df = sas.sasdata2dataframe(
                    table=selected_member,
                    libref=selected_lib,
                    dsopts={'obs': int(sample_n)},
                )
                st.dataframe(df, use_container_width=True, hide_index=True)
                st.download_button(
                    'Baixar amostra CSV',
                    df.to_csv(index=False).encode('utf-8-sig'),
                    file_name=f'{selected_lib}_{selected_member}_amostra.csv',
                    mime='text/csv',
                )
            except Exception as exc:
                st.exception(exc)

    columns = st.session_state.get('columns', pd.DataFrame())
    if not columns.empty:
        st.subheader('Colunas')
        st.dataframe(columns, use_container_width=True, hide_index=True)

with tab_files:
    path = st.text_input('Diretório no servidor SAS', value='/dados/sasdados/paa7ddfb')
    if st.button('Listar diretório'):
        try:
            submit(sas, files_program(path))
            file_df = sas_df(sas, 'py_files')
            st.session_state.files = file_df
        except Exception as exc:
            st.exception(exc)
    file_df = st.session_state.get('files', pd.DataFrame())
    if not file_df.empty:
        st.dataframe(file_df, use_container_width=True, hide_index=True)

with tab_sas:
    st.warning('O código abaixo será executado com suas permissões no SASApp_ANL08. Prefira consultas somente leitura.')
    code = st.text_area('Código SAS', value='proc sql; select * from dictionary.libnames; quit;', height=260)
    if st.button('Executar código SAS'):
        try:
            result = sas.submit(code, results='TEXT')
            st.session_state.last_log = result.get('LOG', '')
            st.subheader('Resultado')
            st.text(result.get('LST', '') or 'Sem saída textual.')
        except Exception as exc:
            st.exception(exc)

with tab_log:
    st.code(st.session_state.get('last_log', 'Sem log.'), language='text')
