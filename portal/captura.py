"""
A captura dentro do portal (bloco 1.8).

O analista digita o número único (e, se já tiver, o CAR novo da defesa),
a chave e a senha do SAS. Desde o 1.8.9 pode digitar a proposta ou a
operação (COP, ou XER com a agência): um passo a mais acha o número único
no DB2 do COP (portal/busca.py). O portal abre a sessão, atribui as libraries,
roda a prova operação → gleba → CAR passo a passo, monta o caso e abre a
análise. É o mesmo caminho do ANALISA (Executar modelo, "Caso para o
parecer"), sem o arquivo no meio.

A SENHA NÃO FICA. Ela só passa da requisição para a abertura da sessão,
como argumento: não vai para a Captura, nem para o estado que a tela lê,
nem para disco. A chave fica só na memória, para o estado dizer quem
rodou; também não vai para disco. A senha do Oracle SIGRO é a salva em
Configurações do ANALISA (DPAPI), como na prova.

CONTINUA DEPOIS DE UM ERRO. Como a prova (diagnostico/prova_gleba.py), e
não como o executor do ANALISA: a etapa de identificação, por exemplo,
falha no banco por falta de permissão numa tabela de dependências, e o
resto do caso vem assim mesmo. O que a etapa traria vira pendência.

Uma captura por vez: a sessão SAS é uma só e a prova leva minutos.
"""

from __future__ import annotations

import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

import pandas as pd

from contrato import caso as ct
from nucleo import envio, executor, libnames, parametros
from nucleo import modelo as mod
from nucleo.catalogo import validar_nome
from portal import busca
from portal.armazem import EntradaInvalida, NaoEncontrada

RAIZ = Path(__file__).resolve().parent.parent
MODELO = RAIZ / "modelos" / "prova_gleba"
CONFIG = RAIZ / "sas_config.py"
SERVIDOR_PADRAO = "ANL08"

# As libraries que a prova usa; o resto do padrão da DIRAG não precisa.
LIBRARIES = ("RESULTS", "DB2COP", "DB2RCO", "DB2GST", "DB2OPR")

# Guardadas na memória, para a tela reabrir o andamento. Só as últimas.
MAX_GUARDADAS = 20

# Etapas de diagnostico da prova, que a captura de um caso nao precisa.
# A 14 (proposta) le a RESULTS.TCOP183_TXT inteira so para contar.
SO_NA_PROVA = frozenset({"proposta"})


def _etapas_da_captura(modelo) -> list:
    return [e for e in mod.ordenar(modelo.etapas) if e.id not in SO_NA_PROVA]

A_FAZER, RODANDO, OK, FALHOU, PULADO = "a fazer", "rodando", "ok", "falhou", "pulado"


@dataclass
class Passo:
    id: str
    titulo: str
    situacao: str = A_FAZER
    segundos: float = 0.0
    detalhe: str = ""

    def para_tela(self) -> dict:
        return {
            "id": self.id, "titulo": self.titulo, "situacao": self.situacao,
            "segundos": round(self.segundos, 1), "detalhe": self.detalhe,
        }


@dataclass
class Captura:
    id: str
    numero_unico: str
    car_novo: str
    usuario: str
    passos: list[Passo]
    situacao: str = RODANDO        # rodando | pronta | falhou
    iniciada_em: datetime = field(default_factory=datetime.now)
    comeco: float = field(default_factory=time.monotonic)
    fim: Optional[float] = None
    analise_id: str = ""
    mesma_operacao: list[str] = field(default_factory=list)
    erro: str = ""
    avisos: list[str] = field(default_factory=list)
    busca: str = ""        # "Proposta 123", quando não veio o número único
    achado: str = ""       # o que a busca achou: proposta, operação, agência

    def passo(self, id_: str) -> Passo:
        return next(p for p in self.passos if p.id == id_)

    def para_tela(self) -> dict:
        fim = self.fim if self.fim is not None else time.monotonic()
        return {
            "id": self.id,
            "numero_unico": self.numero_unico,
            "car_novo": self.car_novo,
            "situacao": self.situacao,
            "iniciada_em": self.iniciada_em.isoformat(timespec="seconds"),
            "segundos": round(fim - self.comeco, 1),
            "passos": [p.para_tela() for p in self.passos],
            "analise_id": self.analise_id,
            "mesma_operacao": self.mesma_operacao,
            "erro": self.erro,
            "avisos": self.avisos,
            "busca": self.busca,
            "achado": self.achado,
        }


def _abrir_sessao(usuario: str, senha: str, servidor: str):
    import saspy  # só na máquina do banco; os testes passam um conectar falso

    return saspy.SASsession(
        cfgname=servidor, cfgfile=str(CONFIG),
        omruser=usuario, omrpw=senha, prompt=False,
    )


def _configuracoes():
    from nucleo import configuracoes

    return configuracoes.carregar()


def numero_unico(texto: Any) -> str:
    """Os 17 dígitos do número único; pontos, traços e espaços saem."""
    digitos = re.sub(r"\D", "", str(texto or ""))
    if len(digitos) != 17:
        raise EntradaInvalida(
            "o número único tem 17 dígitos"
            + (f" (vieram {len(digitos)})" if digitos else "")
        )
    return digitos


def _preparar(modelo, numero: str, car: str):
    try:
        return parametros.validar(modelo, {"operacoes": [numero], "cars": [car] if car else []})
    except parametros.ParametroInvalido as erro:
        raise EntradaInvalida(str(erro)) from erro


def _curto(texto: str, limite: int = 300) -> str:
    return " ".join(str(texto).split())[:limite]


class Capturas:
    """As capturas desta execução do portal. Uma roda por vez."""

    def __init__(
        self,
        servico,
        conectar: Callable[[str, str, str], Any] = _abrir_sessao,
        configuracoes: Callable[[], Any] = _configuracoes,
        pasta_modelo: Path = MODELO,
        em_segundo_plano: bool = True,
    ):
        self.servico = servico
        self._conectar = conectar
        self._configuracoes = configuracoes
        self._pasta_modelo = pasta_modelo
        self._em_segundo_plano = em_segundo_plano
        self._trava = threading.Lock()
        self._capturas: dict[str, Captura] = {}

    # ---- para o servidor ----
    def iniciar(self, numero: Any = "", usuario: Any = "", senha: Any = "",
                car_novo: Any = "", tipo: Any = busca.UNICO, agencia: Any = "") -> dict:
        pedido = busca.validar(tipo, numero, agencia)
        numero = pedido.numero if pedido.tipo == busca.UNICO else ""
        usuario = str(usuario or "").strip()
        if not usuario or not senha:
            raise EntradaInvalida("informe a chave e a senha do SAS")
        if not isinstance(senha, str):
            raise EntradaInvalida("senha inválida")
        car = ""
        if str(car_novo or "").strip():
            car = envio.normalizar_car(car_novo)
            if not car:
                raise EntradaInvalida(
                    "o CAR novo não tem o formato UF-1234567-32 caracteres"
                )

        modelo = mod.carregar(self._pasta_modelo)
        # Pela proposta ou pela operação, o número único só vem na rodada;
        # aqui os parâmetros são conferidos com um número no formato.
        preparado = _preparar(modelo, numero or "2" * 17, car)

        with self._trava:
            if any(c.situacao == RODANDO for c in self._capturas.values()):
                raise EntradaInvalida(
                    "já há uma captura rodando; espere ela terminar"
                )
            captura = Captura(
                id=secrets.token_hex(8), numero_unico=numero, car_novo=car,
                usuario=usuario, passos=self._passos(modelo, pedido.tipo != busca.UNICO),
                busca="" if pedido.tipo == busca.UNICO else pedido.rotulo,
            )
            self._capturas[captura.id] = captura
            self._esquecer_antigas()

        if self._em_segundo_plano:
            threading.Thread(
                target=self._rodar, args=(captura, modelo, preparado, senha, pedido),
                name=f"captura-{captura.id}", daemon=True,
            ).start()
        else:
            self._rodar(captura, modelo, preparado, senha, pedido)
        return captura.para_tela()

    def estado(self, id_: str) -> dict:
        captura = self._capturas.get(id_)
        if captura is None:
            raise NaoEncontrada(id_)
        return captura.para_tela()

    def listar(self) -> list[dict]:
        return [c.para_tela() for c in sorted(
            self._capturas.values(), key=lambda c: c.comeco, reverse=True)]

    # ---- a rodada ----
    @staticmethod
    def _passos(modelo, com_busca: bool = False) -> list[Passo]:
        return (
            [Passo("sessao", "Sessão SAS"), Passo("libraries", "Libraries")]
            + ([Passo("busca", "Achar o número único")] if com_busca else [])
            + [Passo(e.id, e.descricao or e.id) for e in _etapas_da_captura(modelo)]
            + [Passo("saidas", "Trazer as saídas"), Passo("caso", "Montar o caso e abrir a análise")]
        )

    def _esquecer_antigas(self) -> None:
        terminadas = sorted(
            (c for c in self._capturas.values() if c.situacao != RODANDO),
            key=lambda c: c.comeco,
        )
        for velha in terminadas[: max(0, len(self._capturas) - MAX_GUARDADAS)]:
            del self._capturas[velha.id]

    def _rodar(self, captura: Captura, modelo, preparado, senha: str,
               pedido: busca.Pedido | None = None) -> None:
        try:
            self._etapas(captura, modelo, preparado, senha, pedido)
        except Exception as erro:  # nada pode deixar a captura "rodando" para sempre
            captura.situacao = FALHOU
            captura.erro = captura.erro or _curto(f"{type(erro).__name__}: {erro}")
            for p in captura.passos:
                if p.situacao == RODANDO:
                    p.situacao = FALHOU
        finally:
            for p in captura.passos:
                if p.situacao == A_FAZER:
                    p.situacao = PULADO
            captura.fim = time.monotonic()

    def _etapas(self, captura: Captura, modelo, preparado, senha: str,
                pedido: busca.Pedido | None = None) -> None:
        cfg = self._configuracoes()
        servidor = cfg.servidor or SERVIDOR_PADRAO

        passo = captura.passo("sessao")
        passo.situacao = RODANDO
        comeco = time.monotonic()
        try:
            sas = self._conectar(captura.usuario, senha, servidor)
        except Exception as erro:
            passo.situacao, passo.segundos = FALHOU, time.monotonic() - comeco
            passo.detalhe = _curto(f"{type(erro).__name__}: {erro}")
            captura.situacao = FALHOU
            captura.erro = "Não abriu a sessão SAS. Confira a chave e a senha."
            return
        finally:
            del senha
        passo.situacao, passo.segundos = OK, time.monotonic() - comeco
        passo.detalhe = f"servidor {servidor}"

        try:
            self._libraries(captura, sas, cfg)
            if pedido is not None and pedido.tipo != busca.UNICO:
                if not self._buscar(captura, sas, pedido):
                    return
                preparado = _preparar(modelo, captura.numero_unico, captura.car_novo)
            parametros.materializar(sas, preparado)
            self._modelo(captura, sas, modelo)
            quadros = self._saidas(captura, sas, modelo)
        finally:
            try:
                sas.endsas()
            except Exception:
                pass

        self._caso(captura, modelo, quadros, servidor)

    def _buscar(self, captura: Captura, sas, pedido: busca.Pedido) -> bool:
        passo = captura.passo("busca")
        passo.situacao = RODANDO
        comeco = time.monotonic()
        try:
            achado = busca.achar(sas, pedido)
        except busca.NaoAchou as erro:
            passo.situacao, passo.segundos = FALHOU, time.monotonic() - comeco
            passo.detalhe = _curto(str(erro))
            captura.situacao, captura.erro = FALHOU, _curto(str(erro), 500)
            return False
        passo.situacao, passo.segundos = OK, time.monotonic() - comeco
        passo.detalhe = f"número único {achado.unico}"
        captura.numero_unico = achado.unico
        captura.achado = achado.resumo()
        return True

    def _libraries(self, captura: Captura, sas, cfg) -> None:
        passo = captura.passo("libraries")
        passo.situacao = RODANDO
        comeco = time.monotonic()

        preambulo, todas = libnames.ler_programa()
        if preambulo:
            sas.submit(preambulo, results="TEXT")

        oracle = {k: v for k, v in (cfg.conexoes or {}).items() if k.startswith("oracle_")}
        if not oracle.get("oracle_password"):
            captura.avisos.append(
                "Sem a senha do Oracle SIGRO salva em Configurações do ANALISA: "
                "a gleba, o CAR e a geometria não vêm."
            )

        falharam = []
        precisa = [t for t in todas if t[0] in LIBRARIES]
        try:
            opcionais = libnames.montar_opcionais(oracle)
        except ValueError as erro:  # Configurações incompletas: segue sem o Oracle
            opcionais = []
            falharam.append(f"ORASIG ({_curto(str(erro), 120)})")
        for libref, engine, comando in precisa + opcionais:
            if not libnames.atribuir_uma(sas, libref, engine, comando).atribuida:
                falharam.append(libref)

        passo.segundos = time.monotonic() - comeco
        passo.situacao = FALHOU if falharam else OK
        passo.detalhe = (
            "não atribuídas: " + ", ".join(falharam) if falharam
            else f"{len(precisa)} libraries" + (" e o Oracle SIGRO" if opcionais else "")
        )

    def _modelo(self, captura: Captura, sas, modelo) -> None:
        for etapa in _etapas_da_captura(modelo):
            passo = captura.passo(etapa.id)
            passo.situacao = RODANDO
            comeco = time.monotonic()
            codigo = modelo.sas_da_etapa(etapa)
            try:
                executor.verificar_programa(codigo, etapa.id)
                log = sas.submit(codigo, results="TEXT").get("LOG", "")
            except Exception as erro:
                passo.situacao = FALHOU
                passo.detalhe = _curto(f"{type(erro).__name__}: {erro}")
            else:
                if "ERROR:" in log.upper():
                    passo.situacao = FALHOU
                    passo.detalhe = _curto(executor._erro_do_log(log))
                else:
                    passo.situacao = OK
            passo.segundos = time.monotonic() - comeco

    def _saidas(self, captura: Captura, sas, modelo) -> dict[str, pd.DataFrame]:
        passo = captura.passo("saidas")
        passo.situacao = RODANDO
        comeco = time.monotonic()
        quadros: dict[str, pd.DataFrame] = {}
        grandes = []

        for saida in modelo.saidas:
            linhas = executor._contar(sas, saida.dataset)
            if not linhas:
                continue
            if linhas > modelo.max_registros:
                grandes.append(saida.dataset)
                continue
            quadros[saida.dataset] = sas.sasdata2dataframe(
                table=validar_nome(saida.dataset, "dataset"), libref="WORK",
            )

        passo.situacao = OK
        passo.segundos = time.monotonic() - comeco
        passo.detalhe = f"{len(quadros)} quadros com linhas"
        if grandes:
            passo.detalhe += "; acima do limite: " + ", ".join(grandes)
        return quadros

    def _caso(self, captura: Captura, modelo, quadros, servidor: str) -> None:
        passo = captura.passo("caso")
        passo.situacao = RODANDO
        comeco = time.monotonic()

        def falhar(motivo: str) -> None:
            passo.situacao, passo.detalhe = FALHOU, motivo
            passo.segundos = time.monotonic() - comeco
            captura.situacao, captura.erro = FALHOU, motivo

        if not envio.pode_montar(quadros) or captura.numero_unico not in envio.operacoes_da_captura(quadros):
            return falhar(
                "A captura não trouxe a cédula e as mensagens do RCO deste número único. "
                "Confira o número e as etapas que falharam."
            )

        try:
            caso = envio.montar_caso(
                captura.numero_unico, quadros,
                modelo=modelo.id, versao=modelo.versao,
                executada_em=captura.iniciada_em, servidor=servidor,
                car_novo=captura.car_novo,
            )
            aberta = self.servico.abrir_caso(ct.para_json(caso))
        except (envio.SemDados, ct.ContratoInvalido, EntradaInvalida) as erro:
            return falhar(f"Não deu para montar o caso: {_curto(str(erro))}")

        captura.analise_id = aberta["id"]
        captura.mesma_operacao = aberta.get("mesma_operacao", [])
        pendencias = caso.pendencias()
        passo.situacao = OK
        passo.segundos = time.monotonic() - comeco
        passo.detalhe = f"{len(caso.campos)} campos, {len(pendencias)} pendências"

        falhas = [p.titulo for p in captura.passos if p.situacao == FALHOU]
        if falhas:
            captura.avisos.append(
                ("Uma etapa falhou: " if len(falhas) == 1 else f"{len(falhas)} etapas falharam: ")
                + "; ".join(falhas)
                + ". O que ela traria ficou como pendência no caso, para você informar."
            )
        captura.situacao = "pronta"
