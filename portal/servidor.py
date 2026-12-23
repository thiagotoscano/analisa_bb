"""
O servidor do portal na máquina do analista (etapa 1): só 127.0.0.1, sem
login, só biblioteca padrão (a máquina do banco não instala pacote novo
sem pendrive). Na etapa 2, no servidor da intranet, entra o framework
definitivo; as regras ficam em servico.py e não mudam.

Proteções, mesmo sendo local:
- escuta só em 127.0.0.1;
- confere o Host (contra um site que aponte o próprio nome para 127.0.0.1);
- toda gravação exige o cabeçalho X-Portal: um site aberto no navegador
  não consegue mandá-lo sem permissão (CORS), e o portal não a dá.
"""

from __future__ import annotations

import html
import json
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from portal.captura import Capturas
from portal.pdf import FalhaNaConversao, SemConversor
from portal.servico import EntradaInvalida, NaoEncontrada, Servico

ESTATICO = Path(__file__).resolve().parent / "estatico"
PORTA = 8601
MAX_CORPO = 12 * 1024 * 1024

# (método, padrão) -> nome do tratador
ROTAS = [
    ("GET", r"/", "pagina"),
    ("GET", r"/estatico/(?P<arquivo>[\w.-]+)", "estatico"),
    ("GET", r"/api/analises", "listar"),
    # A captura pelo portal (bloco 1.8): a senha vai no corpo do POST e não fica.
    ("GET", r"/api/capturas", "capturas"),
    ("POST", r"/api/capturas", "iniciar_captura"),
    ("GET", r"/api/capturas/(?P<id>[0-9a-f]{16})", "captura"),
    ("POST", r"/api/analises", "abrir_caso"),
    ("GET", r"/api/analises/(?P<id>[0-9a-f]{16})", "estado"),
    ("GET", r"/api/analises/(?P<id>[0-9a-f]{16})/mapa", "mapa"),
    ("POST", r"/api/analises/(?P<id>[0-9a-f]{16})/figuras", "incluir_figura"),
    ("GET", r"/api/analises/(?P<id>[0-9a-f]{16})/figuras/(?P<arquivo>[0-9a-f]{64}\.\w+)", "figura"),
    # Word e PDF por POST: só a tela do portal pede (cabeçalho X-Portal).
    ("POST", r"/api/analises/(?P<id>[0-9a-f]{16})/documento/(?P<formato>docx|pdf)", "documento"),
    # Medição do caso real (bloco 1.6): o sinal não devolve o estado inteiro.
    ("POST", r"/api/analises/(?P<id>[0-9a-f]{16})/sinal", "sinal"),
    ("GET", r"/api/analises/(?P<id>[0-9a-f]{16})/relatorio", "relatorio"),
    ("POST", r"/api/analises/(?P<id>[0-9a-f]{16})/(?P<acao>[a-z_]+)", "acao"),
]

# Ações que a tela pode chamar, com os argumentos aceitos.
ACOES = {
    "avaliar_item": ("item", "situacao", "explicacao", "levar_ao_parecer"),
    "confirmar_sugestoes": (),
    "escrever_texto": ("texto", "valor", "pronto"),
    "marcar_correto": ("texto",),
    "voltar_a_partida": ("texto",),
    "escolher_entendimento": ("entendimento",),
    "corrigir_campo": ("campo", "valor", "motivo"),
    "restaurar_campo": ("campo",),
    "legendar_figura": ("arquivo", "legenda"),
    "remover_figura": ("arquivo",),
    "gravar_prancha": ("figura", "titulo", "texto", "marcacoes", "ocultas"),
    "anotar_medicao": ("estimativa_min", "observacao"),
}

# A página do QR é gerada aqui, sem script: só estilo embutido e SVG.
CSP_PADRAO = (
    "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; frame-ancestors 'none'"
)
CSP_RELATORIO = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'none'"


class Tratador(BaseHTTPRequestHandler):
    servico: Servico  # definido em criar()
    capturas: Capturas
    server_version = "ANALISA-Pareceres"

    def log_message(self, formato, *args):  # sem dado de cliente no console
        pass

    # ---- respostas ----
    def _responder(self, status: int, corpo: bytes, tipo: str, arquivo: str = "",
                   csp: str = CSP_PADRAO) -> None:
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        if arquivo:
            self.send_header("Content-Disposition", f'attachment; filename="{arquivo}"')
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", csp)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def _json(self, dados, status: int = 200) -> None:
        self._responder(status, json.dumps(dados, ensure_ascii=False).encode("utf-8"),
                        "application/json; charset=utf-8")

    def _erro(self, status: int, mensagem: str) -> None:
        self._json({"erro": mensagem}, status)

    # ---- entrada ----
    def _host_valido(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        return host in ("127.0.0.1", "localhost")

    def _corpo(self) -> bytes:
        tamanho = int(self.headers.get("Content-Length") or 0)
        if tamanho > MAX_CORPO:
            raise EntradaInvalida("envio grande demais")
        self._lido = True
        return self.rfile.read(tamanho) if tamanho else b""

    def _descartar_corpo(self) -> None:
        """
        Lê o corpo que ninguém leu (rota inexistente, recusa). No Windows,
        fechar a conexão com dado não lido derruba a resposta no cliente.
        """
        tamanho = int(self.headers.get("Content-Length") or 0)
        if not getattr(self, "_lido", False) and 0 < tamanho <= MAX_CORPO:
            self.rfile.read(tamanho)
        self._lido = True

    def _despachar(self, metodo: str) -> None:
        if not self._host_valido():
            return self._erro(HTTPStatus.FORBIDDEN, "acesso só por 127.0.0.1")
        if metodo == "POST" and self.headers.get("X-Portal") != "1":
            return self._erro(HTTPStatus.FORBIDDEN, "chamada sem o cabeçalho do portal")

        caminho = urlparse(self.path).path
        for verbo, padrao, nome in ROTAS:
            achado = re.fullmatch(padrao, caminho)
            if achado and verbo == metodo:
                try:
                    return getattr(self, f"_r_{nome}")(**achado.groupdict())
                except NaoEncontrada:
                    return self._erro(HTTPStatus.NOT_FOUND, "não encontrado")
                except EntradaInvalida as erro:
                    return self._erro(HTTPStatus.UNPROCESSABLE_ENTITY, str(erro))
                except json.JSONDecodeError:
                    return self._erro(HTTPStatus.BAD_REQUEST, "JSON inválido")
                except SemConversor as erro:
                    return self._erro(HTTPStatus.SERVICE_UNAVAILABLE, str(erro))
                except FalhaNaConversao as erro:
                    return self._erro(HTTPStatus.BAD_GATEWAY, f"o PDF não saiu: {erro}")
        self._erro(HTTPStatus.NOT_FOUND, "não encontrado")

    def do_GET(self):  # noqa: N802
        self._lido = False
        self._despachar("GET")

    def do_POST(self):  # noqa: N802
        self._lido = False
        try:
            self._despachar("POST")
        finally:
            self._descartar_corpo()

    # ---- rotas ----
    def _r_pagina(self):
        self._responder(200, (ESTATICO / "index.html").read_bytes(), "text/html; charset=utf-8")

    def _r_estatico(self, arquivo):
        caminho = ESTATICO / arquivo
        if not caminho.is_file() or caminho.resolve().parent != ESTATICO.resolve():
            raise NaoEncontrada(arquivo)
        tipo = mimetypes.guess_type(caminho.name)[0] or "application/octet-stream"
        if tipo.startswith("text/") or tipo.endswith("javascript"):
            tipo += "; charset=utf-8"
        self._responder(200, caminho.read_bytes(), tipo)

    def _r_listar(self):
        self._json(self.servico.listar())

    def _r_abrir_caso(self):
        texto = self._corpo().decode("utf-8-sig")
        self._json(self.servico.abrir_caso(texto), HTTPStatus.CREATED)

    def _r_capturas(self):
        self._json(self.capturas.listar())

    def _r_iniciar_captura(self):
        dados = json.loads(self._corpo() or b"{}")
        if not isinstance(dados, dict):
            raise EntradaInvalida("esperava um objeto JSON")
        argumentos = {k: dados[k] for k in ("numero", "usuario", "senha", "car_novo", "tipo", "agencia") if k in dados}
        del dados
        self._json(self.capturas.iniciar(**argumentos), HTTPStatus.ACCEPTED)

    def _r_captura(self, id):  # noqa: A002
        self._json(self.capturas.estado(id))

    def _r_estado(self, id):  # noqa: A002
        self._json(self.servico.estado(id))

    def _r_mapa(self, id):  # noqa: A002
        self._json(self.servico.mapa(id))

    def _r_incluir_figura(self, id):  # noqa: A002
        self._json(self.servico.incluir_figura(id, self._corpo(), self.headers.get("Content-Type", "")))

    def _r_figura(self, id, arquivo):  # noqa: A002
        caminho = self.servico.armazem.caminho_da_figura(id, unquote(arquivo))
        tipo = mimetypes.guess_type(caminho.name)[0] or "application/octet-stream"
        self._responder(200, caminho.read_bytes(), tipo)

    def _r_documento(self, id, formato):  # noqa: A002
        if formato == "docx":
            nome, corpo = self.servico.documento(id)
            tipo = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        else:
            nome, corpo = self.servico.pdf(id)
            tipo = "application/pdf"
        self._responder(200, corpo, tipo, nome)

    def _r_sinal(self, id):  # noqa: A002
        dados = json.loads(self._corpo() or b"{}")
        if not isinstance(dados, dict):
            raise EntradaInvalida("esperava um objeto JSON")
        self._json(self.servico.sinal(id, dados.get("tela")))

    def _r_relatorio(self, id):  # noqa: A002
        texto = self.servico.relatorio_caso_real(id)
        try:
            from diagnostico import qr

            pagina = qr.pagina(texto, "Caso real (bloco 1.6)")
        except ImportError:
            pagina = (
                "<!DOCTYPE html><meta charset='utf-8'><title>Caso real</title>"
                "<p>Sem o segno para o QR. Instale uma vez: "
                "<code>.venv\\Scripts\\python.exe -m pip install --no-index "
                "pacotes\\segno-1.6.6-py3-none-any.whl</code></p><pre>"
                + html.escape(texto) + "</pre>"
            )
        self._responder(200, pagina.encode("utf-8"), "text/html; charset=utf-8", csp=CSP_RELATORIO)

    def _r_acao(self, id, acao):  # noqa: A002
        if acao not in ACOES:
            raise NaoEncontrada(acao)
        dados = json.loads(self._corpo() or b"{}")
        if not isinstance(dados, dict):
            raise EntradaInvalida("esperava um objeto JSON")
        argumentos = {k: dados[k] for k in ACOES[acao] if k in dados}
        try:
            resultado = getattr(self.servico, acao)(id, **argumentos)
        except TypeError as erro:
            raise EntradaInvalida(f"faltam dados para {acao}") from erro
        self._json(resultado)


def criar(servico: Servico | None = None, porta: int = PORTA,
          capturas: Capturas | None = None) -> ThreadingHTTPServer:
    """O servidor, ainda parado. porta=0 escolhe uma livre (testes)."""
    servico = servico or Servico()
    tratador = type("TratadorDoPortal", (Tratador,), {
        "servico": servico, "capturas": capturas or Capturas(servico),
    })
    return ThreadingHTTPServer(("127.0.0.1", porta), tratador)
