"""
Navegacao pelo filesystem do servidor SAS.

Vem de sas_programs.files_program(), sem mudanca de comportamento. O
caminho continua sendo texto livre - nao existe forma de validar um
caminho de diretorio com uma lista de nomes permitidos - entao o escape
de aspa simples e a defesa, e o data step trata diretorio inacessivel
como resultado, nao como erro.
"""

from __future__ import annotations

import pandas as pd


def escapar_texto(valor: str) -> str:
    """Dobra a aspa simples, que e o escape do SAS para literais."""
    return (valor or "").replace("'", "''")


def listar(sas, caminho: str) -> pd.DataFrame:
    """Lista arquivos e subdiretorios de um caminho no servidor."""
    seguro = escapar_texto(caminho)

    codigo = f"""
filename analisa_d '{seguro}';
data work.analisa_arquivos;
    length nome $512 caminho_completo $2048 tipo $12;
    did = dopen('analisa_d');

    if did <= 0 then do;
        nome = 'ERRO: diretorio inacessivel';
        caminho_completo = '{seguro}';
        tipo = 'ERRO';
        output;
        stop;
    end;

    do i = 1 to dnum(did);
        nome = dread(did, i);
        caminho_completo = catx('/', '{seguro}', nome);
        rc = filename('analisa_i', caminho_completo);
        item = dopen('analisa_i');

        if item > 0 then do;
            tipo = 'DIRETORIO';
            rc2 = dclose(item);
        end;
        else tipo = 'ARQUIVO';

        rc = filename('analisa_i');
        output;
    end;

    rc = dclose(did);
    keep nome caminho_completo tipo;
run;
filename analisa_d clear;
"""

    sas.submit(codigo, results="TEXT")

    return sas.sasdata2dataframe(table="analisa_arquivos", libref="WORK")
