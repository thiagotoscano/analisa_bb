"""
Configuracao SASPy do SASApp_ANL08.

O SASPy le este arquivo executando-o como Python, entao a deteccao do
Java pode acontecer aqui.

POR QUE DETECTAR EM VEZ DE FIXAR O CAMINHO
A versao anterior apontava para
C:\\ProgramData\\Oracle\\Java\\javapath\\java.EXE, que deixou de existir
nesta maquina - o Java da Oracle foi desinstalado. Com caminho fixo, a
conexao falha com um erro que nao diz que o problema e o Java.

PREFERENCIA POR JAVA 8
Os JARs do IOM que acompanham o SASPy sao do cliente SAS 9.4 e foram
compilados para Java 8. Em Java 17 e mais novo o sistema de modulos
restringe reflexao de um jeito que costuma quebrar esses JARs. A sessao
validada deste projeto usava Java 1.8.0_144. Por isso a busca comeca
pelas instalacoes 8 e so depois cai para as mais novas.

Para forcar um Java especifico, defina a variavel de ambiente
ANALISA_JAVA com o caminho completo do java.exe.
"""

import os
import shutil
from glob import glob


def _primeiro_existente(padroes):
    for padrao in padroes:
        for caminho in sorted(glob(padrao), reverse=True):
            if os.path.isfile(caminho):
                return caminho
    return None


def _achar_java():
    forcado = os.getenv("ANALISA_JAVA")

    if forcado:
        return forcado

    # Java 8 primeiro: e o que os JARs do IOM esperam.
    java8 = _primeiro_existente(
        [
            r"C:\Program Files (x86)\Java\jre1.8*\bin\java.exe",
            r"C:\Program Files\Java\jre1.8*\bin\java.exe",
            r"C:\Program Files (x86)\Java\jdk1.8*\bin\java.exe",
            r"C:\Program Files\Java\jdk1.8*\bin\java.exe",
        ]
    )

    if java8:
        return java8

    # Sem Java 8, tenta o que houver. Pode nao funcionar com o IOM;
    # o diagnostico em diagnostico/ambiente.py mostra qual foi escolhido.
    qualquer = _primeiro_existente(
        [
            r"C:\Program Files\Eclipse Adoptium\jdk-*\bin\java.exe",
            r"C:\Program Files\Java\*\bin\java.exe",
            r"C:\ProgramData\Oracle\Java\javapath\java.exe",
        ]
    )

    return qualquer or shutil.which("java") or "java"


JAVA = _achar_java()


SAS_config_names = [
    "ANL08",
]

ANL08 = {
    "java": JAVA,
    "iomhost": "sasanlapp8.intranet.bb.com.br",
    "iomport": 8591,
    "encoding": "utf-8",
}

SAS_config_options = {
    "lock_down": True,
    "verbose": True,
}
