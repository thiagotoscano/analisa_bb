"""
Onde o portal guarda as análises, na etapa 1: uma pasta por análise em
portal_dados/, fora do Git (tem dados de cliente).

    portal_dados/analises/<id>/analise.json    estado atual da análise
    portal_dados/analises/<id>/historico.jsonl  cada mudança, só acréscimo
    portal_dados/analises/<id>/figuras/<hash>   imagens, nome pelo hash
    portal_dados/analises/<id>/medicao.json     tempo por tela e anotações do
                                                caso real (bloco 1.6)

O id é aleatório, não sequencial: quando houver pareceres restritos, um
número pulado denunciaria o que foi ocultado (PROPOSTA.md).

Só biblioteca padrão. Na etapa 2 o banco passa a ser SQLite no servidor;
quem usa este módulo não muda.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import secrets
import threading
from datetime import datetime
from pathlib import Path

from contrato import caso as ct
from portal import motor

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "portal_dados"

TIPOS_DE_IMAGEM = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}
MAX_IMAGEM = 10 * 1024 * 1024
ID_VALIDO = re.compile(r"^[0-9a-f]{16}$")
ARQUIVO_VALIDO = re.compile(r"^[0-9a-f]{64}\.(png|jpg|gif|webp)$")


class NaoEncontrada(LookupError):
    pass


class EntradaInvalida(ValueError):
    pass


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclasses.dataclass
class Registro:
    """A análise com o que o armazém acrescenta: id e datas."""

    id: str
    modelo_id: str
    analise: motor.Analise
    criada_em: str
    atualizada_em: str


class Armazem:
    def __init__(self, pasta: Path = PASTA):
        self.pasta = Path(pasta) / "analises"
        # O sinal de presença chega de várias abas ao mesmo tempo.
        self.trava_medicao = threading.Lock()

    # ---- caminhos ----
    def _dir(self, id_: str) -> Path:
        if not ID_VALIDO.match(id_ or ""):
            raise NaoEncontrada(id_)
        return self.pasta / id_

    # ---- gravar e ler ----
    def criar(self, modelo_id: str, analise: motor.Analise) -> Registro:
        while True:
            id_ = secrets.token_hex(8)
            if not (self.pasta / id_).exists():
                break
        agora = _agora()
        registro = Registro(id_, modelo_id, analise, agora, agora)
        (self.pasta / id_ / "figuras").mkdir(parents=True)
        self._gravar(registro)
        self.anotar(id_, "criou a análise", {"modelo": modelo_id, "versao": analise.modelo_versao})
        return registro

    def _gravar(self, registro: Registro) -> None:
        a = registro.analise
        dados = {
            "id": registro.id,
            "modelo_id": registro.modelo_id,
            "criada_em": registro.criada_em,
            "atualizada_em": registro.atualizada_em,
            "modelo_versao": a.modelo_versao,
            "entendimento": a.entendimento,
            "itens": {k: dataclasses.asdict(v) for k, v in a.itens.items()},
            "textos": {k: dataclasses.asdict(v) for k, v in a.textos.items()},
            "figuras": [dataclasses.asdict(f) for f in a.figuras],
            "pranchas": a.pranchas,
            "caso": ct.para_dict(a.caso),
        }
        destino = self._dir(registro.id) / "analise.json"
        temporario = destino.with_suffix(".tmp")
        temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temporario, destino)  # nunca fica meio arquivo

    def salvar(self, registro: Registro, o_que: str, detalhe: dict | None = None) -> None:
        registro.atualizada_em = _agora()
        self._gravar(registro)
        self.anotar(registro.id, o_que, detalhe or {})

    def ler(self, id_: str) -> Registro:
        arquivo = self._dir(id_) / "analise.json"
        if not arquivo.exists():
            raise NaoEncontrada(id_)
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        analise = motor.Analise(
            modelo_versao=dados["modelo_versao"],
            caso=ct.de_dict(dados["caso"]),
            entendimento=dados.get("entendimento", ""),
            itens={k: motor.AvaliacaoItem(**v) for k, v in dados.get("itens", {}).items()},
            textos={k: motor.EstadoTexto(**v) for k, v in dados.get("textos", {}).items()},
            figuras=[motor.Figura(**f) for f in dados.get("figuras", [])],
            pranchas=dados.get("pranchas", {}),
        )
        return Registro(dados["id"], dados["modelo_id"], analise, dados["criada_em"], dados["atualizada_em"])

    def listar(self) -> list[Registro]:
        if not self.pasta.exists():
            return []
        registros = []
        for pasta in self.pasta.iterdir():
            if ID_VALIDO.match(pasta.name) and (pasta / "analise.json").exists():
                registros.append(self.ler(pasta.name))
        return sorted(registros, key=lambda r: r.atualizada_em, reverse=True)

    # ---- histórico ----
    def anotar(self, id_: str, o_que: str, detalhe: dict) -> None:
        linha = {"quando": _agora(), "quem": os.environ.get("USERNAME", ""), "o_que": o_que, **detalhe}
        with open(self._dir(id_) / "historico.jsonl", "a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(linha, ensure_ascii=False) + "\n")

    def historico(self, id_: str) -> list[dict]:
        arquivo = self._dir(id_) / "historico.jsonl"
        if not arquivo.exists():
            return []
        return [json.loads(l) for l in arquivo.read_text(encoding="utf-8").splitlines() if l.strip()]

    # ---- medição do caso real (bloco 1.6) ----
    def ler_medicao(self, id_: str) -> dict:
        arquivo = self._dir(id_) / "medicao.json"
        if not arquivo.exists():
            return {}
        try:
            return json.loads(arquivo.read_text(encoding="utf-8"))
        except ValueError:
            return {}

    def gravar_medicao(self, id_: str, dados: dict) -> None:
        destino = self._dir(id_) / "medicao.json"
        temporario = destino.with_suffix(".tmp")
        temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temporario, destino)

    # ---- figuras ----
    def guardar_figura(self, id_: str, conteudo: bytes, tipo: str) -> str:
        extensao = TIPOS_DE_IMAGEM.get((tipo or "").split(";")[0].strip().lower())
        if extensao is None:
            raise EntradaInvalida("só imagens PNG, JPEG, GIF ou WebP")
        if not conteudo or len(conteudo) > MAX_IMAGEM:
            raise EntradaInvalida("imagem vazia ou maior que 10 MB")
        nome = f"{hashlib.sha256(conteudo).hexdigest()}.{extensao}"
        destino = self._dir(id_) / "figuras" / nome
        if not destino.exists():
            destino.write_bytes(conteudo)
        return nome

    def caminho_da_figura(self, id_: str, nome: str) -> Path:
        if not ARQUIVO_VALIDO.match(nome or ""):
            raise NaoEncontrada(nome)
        caminho = self._dir(id_) / "figuras" / nome
        if not caminho.exists():
            raise NaoEncontrada(nome)
        return caminho
