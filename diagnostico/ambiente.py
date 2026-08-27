from __future__ import annotations

import os
import platform
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import saspy


SERVIDORES = [
    ("sasanlapp8.intranet.bb.com.br", 8591),
    ("sasanalitico.intranet.bb.com.br", 8561),
]


def executar_comando(comando: list[str]) -> None:
    print()
    print("Comando:", " ".join(comando))

    try:
        resultado = subprocess.run(
            comando,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

        if resultado.stdout:
            print(resultado.stdout)

        if resultado.stderr:
            print(resultado.stderr)

        print("Return code:", resultado.returncode)

    except Exception as erro:
        print("Erro ao executar comando:", erro)


def testar_servidor(host: str, porta: int) -> None:
    print()
    print("-" * 70)
    print(f"Servidor: {host}:{porta}")
    print("-" * 70)

    try:
        ip = socket.gethostbyname(host)

        print("DNS: OK")
        print("IP:", ip)

    except Exception as erro:
        print("DNS: FALHOU")
        print(erro)
        return

    try:
        with socket.create_connection(
            (host, porta),
            timeout=10,
        ):
            print("TCP: OK")

    except Exception as erro:
        print("TCP: FALHOU")
        print(erro)


def listar_jars_saspy() -> None:
    pasta_saspy = Path(saspy.__file__).resolve().parent
    pasta_iom = pasta_saspy / "java" / "iomclient"

    print()
    print("=" * 70)
    print("COMPONENTES IOM DO SASPY")
    print("=" * 70)

    print("Pasta SASPy:", pasta_saspy)
    print("Pasta IOM:  ", pasta_iom)

    if not pasta_iom.exists():
        print("Diretório iomclient não encontrado.")
        return

    jars = sorted(pasta_iom.glob("*.jar"))

    if not jars:
        print("Nenhum arquivo JAR encontrado.")
        return

    for jar in jars:
        print(jar.name)

    esperados_criptografia = [
        "sas.rutil.jar",
        "sas.rutil.nls.jar",
        "sastpj.rutil.jar",
    ]

    nomes = {jar.name.lower() for jar in jars}

    print()
    print("JARs adicionais de criptografia:")

    for nome in esperados_criptografia:
        if nome.lower() in nomes:
            print(f"[OK]      {nome}")
        else:
            print(f"[AUSENTE] {nome}")


def main() -> None:
    print("=" * 70)
    print("DIAGNÓSTICO DO AMBIENTE SASPY")
    print("=" * 70)

    print()
    print("Python executable:", sys.executable)
    print("Python version:   ", sys.version)
    print("Arquitetura:      ", platform.architecture())
    print("Sistema:          ", platform.platform())
    print("SASPy version:    ", saspy.__version__)
    print("SASPy file:       ", saspy.__file__)

    java = shutil.which("java")

    print()
    print("Java localizado:", java)

    if java:
        executar_comando([java, "-version"])
    else:
        print("Java não foi encontrado no PATH.")

    for host, porta in SERVIDORES:
        testar_servidor(host, porta)

    listar_jars_saspy()

    print()
    print("=" * 70)
    print("FIM DO DIAGNÓSTICO")
    print("=" * 70)


if __name__ == "__main__":
    main()