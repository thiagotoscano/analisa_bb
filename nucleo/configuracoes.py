"""
Configuracoes de conexao, guardadas na maquina do usuario.

Servidor, conjunto de libraries, area de trabalho e conexoes opcionais
mudam raramente e eram redigitados a cada sessao. Aqui eles viram um
arquivo local, editavel pela secao Configuracoes.

ONDE FICA
Em %LOCALAPPDATA%/ANALISA/configuracoes.json, fora do repositorio: assim
nao ha como uma senha ir parar num commit ou no pacote de exportacao.
ANALISA_CONFIG aponta para outra pasta.

COMO AS SENHAS SAO GUARDADAS
Cifradas pela DPAPI do Windows, com chave ligada ao usuario do Windows. O
arquivo copiado para outra maquina ou aberto por outro usuario nao abre.
O limite disso: qualquer programa rodando como o proprio usuario consegue
decifrar. Protege o arquivo, nao uma sessao do Windows ja comprometida.

Fora do Windows nao ha DPAPI, e entao a senha NAO e gravada. Gravar em
texto claro em silencio seria pior do que pedir de novo.

O QUE NAO FICA AQUI
A senha do SAS/OMR (Sisbb). Ela e pedida a cada conexao.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Campo:
    """Um campo de conexao opcional. O id e o marcador usado no .tmpl."""

    id: str
    conexao: str
    rotulo: str
    padrao: str = ""
    segredo: bool = False
    ajuda: str = ""


CAMPOS: tuple[Campo, ...] = (
    Campo("db2i1481_user", "DB2I1481", "Usuário", "DB2I1481"),
    Campo("db2i1481_password", "DB2I1481", "Senha", segredo=True),
    Campo("exporta_user", "EXPORTA", "Usuário", "leitor"),
    Campo("exporta_password", "EXPORTA", "Senha", segredo=True),
    Campo("silo_user", "SILO", "Usuário", "leitor"),
    Campo("silo_password", "SILO", "Senha", segredo=True),
    Campo("oracle_user", "Oracle SIGRO", "Usuário", "ORASIGRO0001"),
    Campo("oracle_password", "Oracle SIGRO", "Senha", segredo=True),
    Campo("oracle_host", "Oracle SIGRO", "Host", "exa02-scan.servicos.bb.com.br"),
    Campo("oracle_port", "Oracle SIGRO", "Porta", "1521"),
    Campo("oracle_service", "Oracle SIGRO", "Service", "sp3e06sig001"),
    # O Hive autentica por ticket Kerberos: e identificador, nao segredo.
    Campo(
        "hive_ticket", "Hive M4E", "Ticket", "M1E1723",
        ajuda=(
            "Identificador passado para tickets_m7.sh no servidor. "
            "Em branco, a library HIVEM4E não é atribuída."
        ),
    ),
)


@dataclass
class Configuracoes:
    servidor: str = ""
    conjunto: str = ""
    area: str = ""
    conexoes: dict[str, str] = field(default_factory=dict)

    salvas: bool = False
    """Se vieram do disco, ou se sao so os valores padrao."""

    avisos: list[str] = field(default_factory=list)
    """O que nao deu para ler, em linguagem de tela."""


class SemProtecao(RuntimeError):
    """O sistema nao oferece como cifrar, ou nao conseguiu decifrar."""


# ============================================================
# DPAPI
# ============================================================

def _dpapi(dados: bytes, cifrar: bool) -> bytes:
    if sys.platform != "win32":
        raise SemProtecao("proteção de senhas disponível só no Windows")

    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [
            ("tamanho", wintypes.DWORD),
            ("dados", ctypes.POINTER(ctypes.c_char)),
        ]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]

    funcao = crypt32.CryptProtectData if cifrar else crypt32.CryptUnprotectData
    funcao.argtypes = [
        ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob),
    ]
    funcao.restype = wintypes.BOOL

    memoria = ctypes.create_string_buffer(dados, len(dados))
    entrada = Blob(len(dados), ctypes.cast(memoria, ctypes.POINTER(ctypes.c_char)))
    saida = Blob()

    # 1 = CRYPTPROTECT_UI_FORBIDDEN: falhar em vez de abrir janela
    if not funcao(
        ctypes.byref(entrada), None, None, None, None, 1, ctypes.byref(saida)
    ):
        raise SemProtecao(f"DPAPI recusou a operação (erro {ctypes.get_last_error()})")

    try:
        return ctypes.string_at(saida.dados, saida.tamanho)
    finally:
        kernel32.LocalFree(saida.dados)


def proteger(texto: str) -> str:
    return base64.b64encode(_dpapi(texto.encode("utf-8"), True)).decode("ascii")


def desproteger(cifrado: str) -> str:
    try:
        return _dpapi(base64.b64decode(cifrado), False).decode("utf-8")
    except (ValueError, TypeError) as erro:
        raise SemProtecao("senha gravada em formato irreconhecível") from erro


# ============================================================
# DISCO
# ============================================================

def pasta() -> Path:
    escolhida = os.getenv("ANALISA_CONFIG")

    if escolhida:
        return Path(escolhida)

    local = os.getenv("LOCALAPPDATA")

    return Path(local) / "ANALISA" if local else Path.home() / ".analisa"


def arquivo() -> Path:
    return pasta() / "configuracoes.json"


def _padrao() -> Configuracoes:
    return Configuracoes(
        area=os.getenv("ANALISA_AREA", ""),
        conexoes={c.id: c.padrao for c in CAMPOS},
    )


def carregar() -> Configuracoes:
    """
    Le o que esta salvo, por cima dos padroes.

    Nunca levanta: um arquivo estragado nao pode impedir a pessoa de abrir
    a tela onde ela o corrigiria.
    """
    cfg = _padrao()

    if not arquivo().exists():
        return cfg

    try:
        bruto = json.loads(arquivo().read_text(encoding="utf-8"))
        if not isinstance(bruto, dict):
            raise ValueError("conteúdo inesperado")
        conexoes = dict(bruto.get("conexoes") or {})
        segredos = dict(bruto.get("segredos") or {})
    except (OSError, ValueError, TypeError) as erro:
        cfg.avisos.append(
            f"Não foi possível ler as configurações salvas ({erro}). "
            "Estão valendo os valores padrão."
        )
        return cfg

    cfg.salvas = True
    cfg.servidor = str(bruto.get("servidor", ""))
    cfg.conjunto = str(bruto.get("conjunto", ""))
    cfg.area = str(bruto.get("area", ""))

    for campo in CAMPOS:
        if not campo.segredo:
            # em branco e escolha ("nao vou usar"); so ausencia cai no padrao
            cfg.conexoes[campo.id] = str(conexoes.get(campo.id, campo.padrao))
        elif segredos.get(campo.id):
            try:
                cfg.conexoes[campo.id] = desproteger(segredos[campo.id])
            except SemProtecao:
                cfg.avisos.append(
                    f"A senha salva de {campo.conexao} não pôde ser aberta neste "
                    "usuário do Windows. Digite-a de novo."
                )

    return cfg


def salvar(cfg: Configuracoes) -> list[str]:
    """
    Grava em disco. Devolve as conexoes cuja senha NAO pode ser gravada.

    Escreve num arquivo ao lado e troca no fim: uma queda no meio nao
    deixa um arquivo pela metade.
    """
    segredos: dict[str, str] = {}
    de_fora: list[str] = []

    for campo in CAMPOS:
        valor = cfg.conexoes.get(campo.id, "")

        if campo.segredo and valor:
            try:
                segredos[campo.id] = proteger(valor)
            except SemProtecao:
                de_fora.append(campo.conexao)

    conteudo = {
        "servidor": cfg.servidor,
        "conjunto": cfg.conjunto,
        "area": cfg.area,
        "conexoes": {
            c.id: cfg.conexoes.get(c.id, "") for c in CAMPOS if not c.segredo
        },
        "segredos": segredos,
    }

    destino = arquivo()
    destino.parent.mkdir(parents=True, exist_ok=True)
    provisorio = destino.with_suffix(".tmp")
    provisorio.write_text(
        json.dumps(conteudo, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    provisorio.replace(destino)

    return de_fora
