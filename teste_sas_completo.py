from __future__ import annotations

import getpass
import socket
import sys
import traceback
from pathlib import Path

import saspy


# ============================================================
# CONFIGURAÇÕES
# ============================================================

PASTA_PROJETO = Path(__file__).resolve().parent
ARQUIVO_CONFIG = PASTA_PROJETO / "sas_config.py"

HOST_DIRETO = "sasanlapp8.intranet.bb.com.br"
PORTA_DIRETA = 8591

HOST_METADATA = "sasanalitico.intranet.bb.com.br"
PORTA_METADATA = 8561


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def titulo(texto: str) -> None:
    print()
    print("=" * 70)
    print(texto)
    print("=" * 70)


def testar_dns(host: str) -> bool:
    """
    Verifica se o nome do servidor pode ser resolvido pelo DNS.
    """

    print(f"\nTestando DNS de: {host}")

    try:
        ip = socket.gethostbyname(host)

        print("DNS resolvido com sucesso.")
        print(f"Host: {host}")
        print(f"IP:   {ip}")

        return True

    except Exception as erro:
        print("Falha ao resolver o nome do servidor.")
        print(f"Erro: {erro}")

        return False


def testar_porta(host: str, porta: int, timeout: int = 10) -> bool:
    """
    Testa uma conexão TCP simples com o servidor.
    """

    print()
    print(f"Testando conexão TCP: {host}:{porta}")

    try:
        with socket.create_connection(
            (host, porta),
            timeout=timeout,
        ):
            print("Porta acessível.")
            return True

    except Exception as erro:
        print("Não foi possível acessar a porta.")
        print(f"Erro: {erro}")

        return False


def extrair_log_erro(erro: Exception) -> None:
    """
    Mostra os detalhes disponíveis na exceção.
    """

    print()
    print("--- DETALHES DO ERRO ---")
    print(f"Tipo:      {type(erro).__name__}")
    print(f"Descrição: {erro}")

    print()
    print("--- TRACEBACK ---")
    traceback.print_exc()


def executar_teste_sas(sas) -> dict:
    """
    Executa um programa simples depois de criar a sessão.
    """

    programa = r"""
        options nosyntaxcheck;

        %put NOTE: ==============================================;
        %put NOTE: TESTE DE CONEXAO SASPY;
        %put NOTE: ==============================================;
        %put NOTE: HOST SAS     = &SYSHOSTNAME;
        %put NOTE: USUARIO SAS  = &SYSUSERID;
        %put NOTE: VERSAO SAS   = &SYSVLONG;
        %put NOTE: ==============================================;

        proc sql;
            create table work.py_teste_libraries as
            select
                libname,
                engine,
                path
            from dictionary.libnames
            order by libname;
        quit;

        proc print data=work.py_teste_libraries noobs;
        run;
    """

    return sas.submit(
        programa,
        results="TEXT",
    )


# ============================================================
# CONEXÃO DIRETA
# ============================================================

def conectar_diretamente(usuario: str, senha: str):
    """
    Tenta conectar diretamente ao endpoint IOM do ANL08.

    Esta configuração utiliza:
        user
        pw

    Não utiliza:
        appserver
        omruser
        omrpw
    """

    titulo("TESTE 1: CONEXÃO DIRETA AO SASAPP_ANL08")

    print(f"Configuração: ANL08_DIRETO")
    print(f"Servidor:     {HOST_DIRETO}")
    print(f"Porta:        {PORTA_DIRETA}")
    print(f"Config file:  {ARQUIVO_CONFIG}")

    if not testar_dns(HOST_DIRETO):
        print("\nTeste direto cancelado por falha de DNS.")
        return None

    if not testar_porta(HOST_DIRETO, PORTA_DIRETA):
        print("\nTeste direto cancelado por falha de rede.")
        return None

    try:
        print()
        print("Iniciando sessão SASPy direta...")

        sas = saspy.SASsession(
            cfgname="ANL08_DIRETO",
            cfgfile=str(ARQUIVO_CONFIG),
            user=usuario,
            pw=senha,
            prompt=False,
        )

        print()
        print("CONEXÃO DIRETA ESTABELECIDA.")

        resultado = executar_teste_sas(sas)

        print()
        print("--- LOG SAS ---")
        print(resultado.get("LOG", ""))

        print()
        print("--- RESULTADO SAS ---")
        print(resultado.get("LST", ""))

        return sas

    except Exception as erro:
        print()
        print("A CONEXÃO DIRETA FALHOU.")

        extrair_log_erro(erro)

        return None


# ============================================================
# CONEXÃO VIA METADATA
# ============================================================

def conectar_via_metadata(usuario: str, senha: str):
    """
    Tenta conectar ao Metadata Server e solicitar o
    Application Server SASApp_ANL08.

    Esta configuração utiliza:
        appserver
        omruser
        omrpw
    """

    titulo("TESTE 2: CONEXÃO VIA SAS METADATA SERVER")

    print(f"Configuração: ANL08_METADATA")
    print(f"Metadata:     {HOST_METADATA}")
    print(f"Porta:        {PORTA_METADATA}")
    print(f"App Server:   SASApp_ANL08")
    print(f"Config file:  {ARQUIVO_CONFIG}")

    if not testar_dns(HOST_METADATA):
        print("\nTeste Metadata cancelado por falha de DNS.")
        return None

    if not testar_porta(HOST_METADATA, PORTA_METADATA):
        print("\nTeste Metadata cancelado por falha de rede.")
        return None

    try:
        print()
        print("Iniciando sessão SASPy pelo Metadata Server...")

        sas = saspy.SASsession(
            cfgname="ANL08_METADATA",
            cfgfile=str(ARQUIVO_CONFIG),
            omruser=usuario,
            omrpw=senha,
            prompt=False,
        )

        print()
        print("CONEXÃO VIA METADATA ESTABELECIDA.")

        resultado = executar_teste_sas(sas)

        print()
        print("--- LOG SAS ---")
        print(resultado.get("LOG", ""))

        print()
        print("--- RESULTADO SAS ---")
        print(resultado.get("LST", ""))

        return sas

    except Exception as erro:
        print()
        print("A CONEXÃO VIA METADATA FALHOU.")

        extrair_log_erro(erro)

        return None


# ============================================================
# TESTE DE TRANSFERÊNCIA SAS PARA PANDAS
# ============================================================

def testar_dataframe(sas) -> None:
    """
    Transfere o dataset de diagnóstico do SAS para Pandas.
    """

    titulo("TESTE DE TRANSFERÊNCIA SAS PARA PANDAS")

    try:
        dataframe = sas.sasdata2dataframe(
            table="py_teste_libraries",
            libref="WORK",
        )

        print("Dataset SAS transferido para Pandas.")
        print()
        print(dataframe.to_string(index=False))

        arquivo_csv = PASTA_PROJETO / "teste_libraries.csv"

        dataframe.to_csv(
            arquivo_csv,
            index=False,
            encoding="utf-8-sig",
        )

        print()
        print(f"CSV criado em: {arquivo_csv}")

    except Exception as erro:
        print("A conexão SAS funcionou, mas a transferência falhou.")
        extrair_log_erro(erro)


# ============================================================
# ENCERRAMENTO
# ============================================================

def encerrar_sas(sas) -> None:
    """
    Encerra a sessão SAS com tratamento de erro.
    """

    if sas is None:
        return

    try:
        print()
        print("Encerrando sessão SAS...")

        sas.endsas()

        print("Sessão SAS encerrada.")

    except Exception as erro:
        print("Não foi possível encerrar a sessão normalmente.")
        print(erro)


# ============================================================
# PROGRAMA PRINCIPAL
# ============================================================

def main() -> int:
    titulo("DIAGNÓSTICO SASPY - SASAPP_ANL08")

    print(f"Python:        {sys.executable}")
    print(f"Versão Python: {sys.version}")
    print(f"SASPy:         {saspy.__version__}")
    print(f"Configuração:  {ARQUIVO_CONFIG}")

    if not ARQUIVO_CONFIG.exists():
        print()
        print("ERRO: sas_config.py não foi encontrado.")
        print(f"Caminho esperado: {ARQUIVO_CONFIG}")

        return 1

    print()
    usuario = input("Usuário SAS: ").strip()
    senha = getpass.getpass("Senha SAS: ")

    if not usuario:
        print("Usuário não informado.")
        return 1

    if not senha:
        print("Senha não informada.")
        return 1

    # --------------------------------------------------------
    # TENTATIVA 1: CONEXÃO DIRETA
    # --------------------------------------------------------

    sas = conectar_diretamente(
        usuario=usuario,
        senha=senha,
    )

    if sas is not None:
        titulo("RESULTADO FINAL")

        print("Método funcional: CONEXÃO DIRETA")
        print(f"Servidor: {HOST_DIRETO}:{PORTA_DIRETA}")
        print("Credenciais utilizadas: user / pw")

        testar_dataframe(sas)
        encerrar_sas(sas)

        return 0

    # --------------------------------------------------------
    # TENTATIVA 2: CONEXÃO VIA METADATA
    # --------------------------------------------------------

    print()
    print("A conexão direta não funcionou.")
    print("Iniciando automaticamente o teste via Metadata Server.")

    sas = conectar_via_metadata(
        usuario=usuario,
        senha=senha,
    )

    if sas is not None:
        titulo("RESULTADO FINAL")

        print("Método funcional: METADATA SERVER")
        print(f"Metadata:   {HOST_METADATA}:{PORTA_METADATA}")
        print("App Server: SASApp_ANL08")
        print("Credenciais utilizadas: omruser / omrpw")

        testar_dataframe(sas)
        encerrar_sas(sas)

        return 0

    # --------------------------------------------------------
    # NENHUM MÉTODO FUNCIONOU
    # --------------------------------------------------------

    titulo("RESULTADO FINAL")

    print("Nenhuma das configurações conseguiu criar uma sessão SAS.")
    print()
    print("Os dois métodos foram testados:")
    print()
    print(
        f"1. Direto:   {HOST_DIRETO}:{PORTA_DIRETA}"
    )
    print(
        f"2. Metadata: {HOST_METADATA}:{PORTA_METADATA}"
    )
    print()
    print("Consulte as mensagens exibidas antes do traceback.")
    print()
    print("Possíveis causas:")
    print("- definição incorreta do Object Spawner;")
    print("- nome incorreto do Application Server no Metadata;")
    print("- criptografia SASProprietary;")
    print("- componentes IOM adicionais ausentes;")
    print("- restrição do Object Spawner para clientes externos;")
    print("- autenticação ou domínio de autenticação;")
    print("- bloqueio de rede após a conexão TCP inicial.")

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
