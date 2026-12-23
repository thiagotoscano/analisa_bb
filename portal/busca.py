"""
A busca do número único pela proposta ou pela operação (ANALISA 1.8.9).

O número único só existe depois da formalização. O analista nem sempre o
tem à mão: pode ter a proposta, a operação do COP ou a do XER com a
agência. A prova 0.6.9 mapeou onde cada um leva ao número único:

    proposta      DB2COP.TCOP183.NRO_PROP, uma linha por proposta, com
                  NRO_UNIC_OPR (preenchido nos XER), NRO_OPER, o sistema
                  (SGL_SIST_RSPV_CNDU), PRF_DEPE e COD_SITU_PROP; e
                  DB2COP.TCOP100.NRO_PROP, com o número único dos COP em
                  NRO_OPER_BASE_OPR
    operação COP  DB2COP.TCOP100.NRO_OPER, que traz NRO_PROP e o número
                  único em NRO_OPER_BASE_OPR
    operação XER  DB2COP.VRC_OPR_ITEM_PPTO (agência CD_PRF_DEPE_VRC e
                  operação NR_OPR_CRD) dá a proposta NR_PRPT_OPR_CRD; se
                  não der, a TCOP183 pela NRO_OPER com PRF_DEPE e o sistema
                  XER. O número do XER na TCOP100 cai em outras operações.

Antes das consultas, o catálogo do DB2 diz se cada chave é número ou
texto, e o valor vai com ou sem aspas conforme o tipo. Os valores são só
dígitos, validados aqui: nada do que o analista digita entra no SQL de
outro jeito.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from nucleo import executor
from portal.armazem import EntradaInvalida

UNICO, PROPOSTA, COP, XER = "unico", "proposta", "cop", "xer"
TIPOS = {
    UNICO: "Número único",
    PROPOSTA: "Proposta",
    COP: "Operação COP",
    XER: "Operação XER",
}
MAX_DIGITOS = 12
MAX_AGENCIA = 4

CHAVES = {
    "TCOP183": ("NRO_PROP", "NRO_OPER", "PRF_DEPE"),
    "TCOP100": ("NRO_PROP", "NRO_OPER"),
    "VRC_OPR_ITEM_PPTO": ("CD_PRF_DEPE_VRC", "NR_OPR_CRD"),
}
TEXTO = ("CHAR", "VARCHAR", "GRAPHIC", "VARG")


def _digitos(texto: Any) -> str:
    return re.sub(r"\D", "", str(texto or ""))


def _sem_zeros(valor: Any) -> str:
    if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return _digitos(valor).lstrip("0")


@dataclass(frozen=True)
class Pedido:
    tipo: str
    numero: str
    agencia: str = ""

    @property
    def rotulo(self) -> str:
        texto = f"{TIPOS[self.tipo]} {self.numero}"
        return texto + (f", agência {self.agencia}" if self.agencia else "")


def validar(tipo: Any, numero: Any, agencia: Any = "") -> Pedido:
    tipo = str(tipo or UNICO).strip().lower()
    if tipo not in TIPOS:
        raise EntradaInvalida("busque por número único, proposta, operação COP ou operação XER")
    digitos = _digitos(numero)
    if tipo == UNICO:
        if len(digitos) != 17:
            raise EntradaInvalida(
                "o número único tem 17 dígitos" + (f" (vieram {len(digitos)})" if digitos else "")
            )
        return Pedido(UNICO, digitos)
    if not digitos.strip("0"):
        raise EntradaInvalida(f"informe o número da {TIPOS[tipo].lower()}")
    if len(digitos) > MAX_DIGITOS:
        raise EntradaInvalida(f"{TIPOS[tipo]} com {len(digitos)} dígitos: são no máximo {MAX_DIGITOS}")
    ag = ""
    if tipo == XER:
        ag = _digitos(agencia).lstrip("0")
        if not ag or len(ag) > MAX_AGENCIA:
            raise EntradaInvalida("a operação XER precisa da agência (prefixo, até 4 dígitos)")
    return Pedido(tipo, digitos.lstrip("0"), ag)


@dataclass
class Achado:
    unico: str = ""
    proposta: str = ""
    operacao: str = ""
    sistema: str = ""
    agencia: str = ""
    situacao: str = ""
    unicos: list[str] = field(default_factory=list)
    consultas: list[str] = field(default_factory=list)

    def resumo(self, sem_proposta: bool = False) -> str:
        partes = []
        if self.proposta and not sem_proposta:
            partes.append(f"proposta {self.proposta}")
        if self.operacao:
            partes.append(f"operação {self.sistema + ' ' if self.sistema else ''}{self.operacao}")
        if self.agencia:
            partes.append(f"agência {self.agencia}")
        if self.situacao:
            partes.append(f"situação da proposta {self.situacao}")
        return ", ".join(partes)


class NaoAchou(Exception):
    """A busca não chegou a um número único só. A mensagem vai à tela."""


def _sql_da_consulta(nome: str, sql: str) -> str:
    return (
        "proc sql;\n"
        "    connect using DB2COP;\n"
        f"    create table work.{nome} as\n"
        "    select * from connection to DB2COP (\n"
        f"        {sql}\n"
        "          with ur\n"
        "    );\n"
        "    disconnect from DB2COP;\n"
        "quit;\n"
    )


def _consultar(sas, nome: str, sql: str, consultas: list[str]) -> pd.DataFrame:
    # a tabela de uma busca anterior nesta sessão não pode passar por resultado
    codigo = f"proc datasets lib=work nolist nowarn; delete {nome}; quit;\n" + _sql_da_consulta(nome, sql)
    executor.verificar_programa(codigo, f"busca {nome}")
    log = sas.submit(codigo, results="TEXT").get("LOG", "")
    if "ERROR:" in log.upper():
        raise NaoAchou(f"A consulta da busca falhou: {executor._erro_do_log(log)}")
    linhas = executor._contar(sas, nome)
    consultas.append(f"{nome}: {linhas or 0} linha(s)")
    if not linhas:
        return pd.DataFrame()
    quadro = sas.sasdata2dataframe(table=nome, libref="WORK")
    quadro.columns = [str(c).strip().upper() for c in quadro.columns]
    return quadro


def _tipos(sas, consultas) -> dict[tuple[str, str], str]:
    condicoes = " or ".join(
        f"(TBNAME = '{tabela}' and NAME in ({', '.join(repr(c) for c in colunas)}))"
        for tabela, colunas in CHAVES.items()
    )
    sql = (
        "select TBNAME, NAME, COLTYPE from SYSIBM.SYSCOLUMNS "
        f"where TBCREATOR = 'DB2COP' and ({condicoes})"
    )
    quadro = _consultar(sas, "busca_tipos", sql, consultas)
    tipos = {}
    for _, linha in quadro.iterrows():
        tipos[(str(linha["TBNAME"]).strip(), str(linha["NAME"]).strip())] = str(linha["COLTYPE"]).strip()
    return tipos


def _valor(tipos, tabela: str, coluna: str, valor: str) -> str:
    """O literal do SQL: com aspas se a coluna for texto. valor só tem dígitos."""
    if not re.fullmatch(r"\d+", valor):
        raise ValueError("valor de busca fora do formato")
    return f"'{valor}'" if tipos.get((tabela, coluna), "").startswith(TEXTO) else valor


def _lista(tipos, tabela, coluna, valores) -> str:
    return ", ".join(_valor(tipos, tabela, coluna, v) for v in sorted(valores))


SELECT_183 = (
    "select DIGITS(NRO_UNIC_OPR) as UNICO, NRO_PROP, NRO_OPER, "
    "SGL_SIST_RSPV_CNDU as SISTEMA, PRF_DEPE, COD_SITU_PROP as SITUACAO "
    "from DB2COP.TCOP183 where "
)
SELECT_100 = (
    "select DIGITS(NRO_OPER_BASE_OPR) as UNICO, NRO_PROP, NRO_OPER, "
    "SGL_SIST_RSPV_CNDU as SISTEMA, PRF_DEPE_CNDU_OPER as PRF_DEPE "
    "from DB2COP.TCOP100 where "
)


def _unico(valor: Any) -> str:
    """17 dígitos, sem os zeros que o DIGITS() põe à esquerda; vazio se não for."""
    digitos = _sem_zeros(valor)
    return digitos if len(digitos) == 17 else ""


def achar(sas, pedido: Pedido) -> Achado:
    """Leva a proposta ou a operação ao número único, no DB2 do COP."""
    achado = Achado()
    consultas = achado.consultas
    tipos = _tipos(sas, consultas)
    r183 = r100 = pd.DataFrame()

    if pedido.tipo == PROPOSTA:
        r183 = _consultar(sas, "busca_183", SELECT_183 + "NRO_PROP = "
                          + _valor(tipos, "TCOP183", "NRO_PROP", pedido.numero), consultas)
        r100 = _consultar(sas, "busca_100", SELECT_100 + "NRO_PROP = "
                          + _valor(tipos, "TCOP100", "NRO_PROP", pedido.numero), consultas)

    elif pedido.tipo == COP:
        r100 = _consultar(sas, "busca_100", SELECT_100 + "NRO_OPER = "
                          + _valor(tipos, "TCOP100", "NRO_OPER", pedido.numero), consultas)
        propostas = {_sem_zeros(p) for p in r100.get("NRO_PROP", [])} - {""}
        if propostas:
            r183 = _consultar(sas, "busca_183", SELECT_183 + "NRO_PROP in ("
                              + _lista(tipos, "TCOP183", "NRO_PROP", propostas) + ")", consultas)

    elif pedido.tipo == XER:
        vrc = _consultar(
            sas, "busca_vrc",
            "select distinct NR_PRPT_OPR_CRD as NRO_PROP from DB2COP.VRC_OPR_ITEM_PPTO where "
            "CD_PRF_DEPE_VRC = " + _valor(tipos, "VRC_OPR_ITEM_PPTO", "CD_PRF_DEPE_VRC", pedido.agencia)
            + " and NR_OPR_CRD = " + _valor(tipos, "VRC_OPR_ITEM_PPTO", "NR_OPR_CRD", pedido.numero),
            consultas,
        )
        propostas = {_sem_zeros(p) for p in vrc.get("NRO_PROP", [])} - {""}
        if propostas:
            r183 = _consultar(sas, "busca_183", SELECT_183 + "NRO_PROP in ("
                              + _lista(tipos, "TCOP183", "NRO_PROP", propostas) + ")", consultas)
        else:
            r183 = _consultar(
                sas, "busca_183", SELECT_183
                + "NRO_OPER = " + _valor(tipos, "TCOP183", "NRO_OPER", pedido.numero)
                + " and PRF_DEPE = " + _valor(tipos, "TCOP183", "PRF_DEPE", pedido.agencia)
                + " and SGL_SIST_RSPV_CNDU = 'XER'",
                consultas,
            )
    else:
        raise ValueError(pedido.tipo)

    for quadro in (r183, r100):
        if not len(quadro):
            continue
        linha = quadro.iloc[0]
        achado.proposta = achado.proposta or _sem_zeros(linha.get("NRO_PROP"))
        achado.operacao = achado.operacao or _sem_zeros(linha.get("NRO_OPER"))
        achado.sistema = achado.sistema or str(linha.get("SISTEMA") or "").strip()
        achado.agencia = achado.agencia or _sem_zeros(linha.get("PRF_DEPE"))
        if "SITUACAO" in quadro.columns and not achado.situacao:
            achado.situacao = _sem_zeros(linha.get("SITUACAO")) or str(linha.get("SITUACAO") or "").strip()

    unicos = sorted({_unico(u) for q in (r183, r100) for u in q.get("UNICO", [])} - {""})
    achado.unicos = unicos

    if not len(r183) and not len(r100):
        raise NaoAchou(f"{pedido.rotulo}: não encontrada no COP. Confira o número"
                       + (" e a agência." if pedido.tipo == XER else "."))
    if not unicos:
        raise NaoAchou(
            f"{pedido.rotulo}: encontrada ({achado.resumo(sem_proposta=pedido.tipo == PROPOSTA)}), "
            "mas ainda sem número único. "
            "Ele só existe depois da formalização, e a análise de desclassificação precisa dele."
        )
    if len(unicos) > 1:
        raise NaoAchou(
            f"{pedido.rotulo}: leva a {len(unicos)} números únicos ({', '.join(unicos)}). "
            "Capture pelo número único da operação que quer analisar."
        )
    achado.unico = unicos[0]
    return achado
