"""
Validacao e materializacao de parametros.

Aqui esta a decisao tecnica central da plataforma.

Escalar - uma data, uma safra, um MCI - vira macro variavel, depois de
convertido para o tipo declarado. Lista NAO vira macro variavel: vira
dataset em WORK, e o programa SAS junta contra ele.

O motivo e concreto. O modelo Audit recebe uma lista de operacoes - 47
na execucao de referencia, e o modelo admite ate 5000. Uma clausula
IN (&lista) montada por concatenacao de texto tem dois defeitos graves:
estoura o limite de tamanho de macro variavel do SAS, e abre injecao de
codigo pelo formulario. O join contra dataset nao tem nenhum dos dois, e
ainda empurra o filtro para o DB2 na maioria dos casos.

O proprio projeto Enterprise Guide ja funciona assim - le a lista de
RESULTS.NR_UNCO_OPR e faz INNER JOIN. A plataforma so troca a planilha
colada a mao pelo formulario.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import pandas as pd

from nucleo.catalogo import validar_nome
from nucleo.consulta import MESES_SAS
from nucleo.modelo import Modelo, Parametro


class ParametroInvalido(ValueError):
    """Valor que nao serve para o parametro declarado."""


@dataclass
class Materializacao:
    """O que foi preparado no SAS antes da primeira etapa rodar."""

    macros: dict[str, str]
    datasets: dict[str, pd.DataFrame]

    def resumo(self) -> str:
        partes = [f"{k}={v}" for k, v in sorted(self.macros.items())]
        partes += [f"{k}: {len(v)} itens" for k, v in sorted(self.datasets.items())]
        return "; ".join(partes) if partes else "sem parametros"


# ============================================================
# CONVERSAO POR TIPO
# ============================================================

def _inteiro(valor: Any, onde: str) -> int:
    try:
        return int(str(valor).strip().replace(".", "").replace(" ", ""))
    except (TypeError, ValueError) as erro:
        raise ParametroInvalido(f"{onde}: {valor!r} nao e um numero inteiro") from erro


def _numero(valor: Any, onde: str) -> float:
    """
    Numero com casas decimais.

    Existe separado de _inteiro porque _inteiro remove o ponto - ele trata
    o ponto como separador de milhar, que e o certo para um numero de
    operacao digitado como 1.234.567. Aplicado a um valor monetario, isso
    transformaria 1234.56 em 123456, silenciosamente.
    """
    limpo = str(valor).strip().replace(" ", "")

    # decimal com virgula e o que sai de planilha em portugues
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")

    try:
        return float(limpo)
    except (TypeError, ValueError) as erro:
        raise ParametroInvalido(f"{onde}: {valor!r} nao e um numero") from erro


def _texto(valor: Any, onde: str) -> str:
    limpo = str(valor).strip()

    if not limpo:
        raise ParametroInvalido(f"{onde}: texto vazio")

    return limpo


def _data(valor: Any, onde: str) -> date:
    if isinstance(valor, datetime):
        return valor.date()

    if isinstance(valor, date):
        return valor

    raise ParametroInvalido(
        f"{onde}: informe a data pelo seletor, nao como texto ({valor!r})"
    )


def _itens(valor: Any) -> list[str]:
    """Aceita lista pronta, Series do pandas, ou texto separado."""
    if isinstance(valor, pd.Series):
        bruto: list[Any] = valor.dropna().tolist()
    elif isinstance(valor, (list, tuple, set)):
        bruto = list(valor)
    else:
        bruto = str(valor or "").replace("\n", ",").replace(";", ",").split(",")

    return [str(item).strip() for item in bruto if str(item).strip()]


def _macro_data(valor: date) -> str:
    """Literal de data SAS, o mesmo formato usado nos filtros."""
    return f"'{valor.day:02d}{MESES_SAS[valor.month - 1]}{valor.year}'d"


# ============================================================
# VALIDACAO
# ============================================================

def validar(modelo: Modelo, valores: dict[str, Any]) -> Materializacao:
    """
    Converte os valores do formulario para o que o SAS vai receber.

    Nada e submetido aqui - esta funcao so valida e prepara. Um parametro
    que nao converte impede a execucao inteira, antes de qualquer sessao
    ser ocupada.
    """
    macros: dict[str, str] = {}
    datasets: dict[str, pd.DataFrame] = {}

    for parametro in modelo.parametros:
        bruto = valores.get(parametro.id)
        onde = parametro.titulo

        if parametro.e_lista:
            itens = _itens(bruto)

            if not itens:
                if parametro.obrigatorio:
                    raise ParametroInvalido(f"{onde}: obrigatorio, mas nenhum item informado")
                continue

            if len(itens) > parametro.max_itens:
                raise ParametroInvalido(
                    f"{onde}: {len(itens)} itens, acima do limite de "
                    f"{parametro.max_itens} declarado no modelo"
                )

            datasets[parametro.dataset] = _montar_dataset(parametro, itens)
            macros[f"n_{parametro.id}"] = str(len(itens))
            continue

        vazio = bruto is None or (isinstance(bruto, str) and not bruto.strip())

        if vazio:
            if parametro.obrigatorio:
                raise ParametroInvalido(f"{onde}: obrigatorio")
            continue

        if parametro.tipo == "inteiro":
            macros[parametro.id] = str(_inteiro(bruto, onde))
        elif parametro.tipo == "numero":
            macros[parametro.id] = repr(_numero(bruto, onde))
        elif parametro.tipo == "data":
            macros[parametro.id] = _macro_data(_data(bruto, onde))
        else:
            macros[parametro.id] = f"'{_texto(bruto, onde)}'"

    return Materializacao(macros=macros, datasets=datasets)


def _montar_dataset(parametro: Parametro, itens: list[str]) -> pd.DataFrame:
    """
    Monta o DataFrame que vira dataset em WORK.

    O nome da coluna vem do modelo (coluna_planilha) e passa por
    validar_nome, porque vai virar nome de variavel no SAS.
    """
    coluna = validar_nome(
        parametro.coluna_planilha or parametro.id,
        f"coluna do parametro {parametro.id}",
    )

    if parametro.tipo == "lista_inteiros":
        convertidos: list[Any] = [
            _inteiro(item, f"{parametro.titulo}, item {ordem}")
            for ordem, item in enumerate(itens, start=1)
        ]
    else:
        convertidos = itens

    unicos = list(dict.fromkeys(convertidos))

    return pd.DataFrame({coluna: unicos})


# ============================================================
# MATERIALIZACAO NO SAS
# ============================================================

def materializar(sas, preparado: Materializacao) -> list[str]:
    """
    Cria as macro variaveis e sobe os datasets de parametro para WORK.

    Devolve as linhas de diagnostico, para o registro de execucao.
    """
    diagnostico: list[str] = []

    if preparado.macros:
        linhas = "\n".join(
            f"%let {nome} = {valor};" for nome, valor in preparado.macros.items()
        )
        sas.submit(linhas, results="TEXT")
        diagnostico.append(f"{len(preparado.macros)} macro variaveis definidas")

    for tabela, dados in preparado.datasets.items():
        sas.dataframe2sasdata(dados, table=tabela, libref="WORK")
        diagnostico.append(f"WORK.{tabela}: {len(dados)} linhas")

    return diagnostico


def ler_planilha(arquivo, coluna: str) -> list[str]:
    """
    Le uma coluna de uma planilha enviada pela tela.

    E o caminho que substitui o gesto atual: hoje a lista de operacoes e
    colada num .xlsx e o Enterprise Guide importa esse arquivo.
    """
    dados = pd.read_excel(arquivo)

    if dados.empty:
        raise ParametroInvalido("a planilha esta vazia")

    procurada = (coluna or "").strip().upper()
    encontrada = next(
        (c for c in dados.columns if str(c).strip().upper() == procurada),
        None,
    )

    if encontrada is None:
        # Uma planilha de uma coluna so pode ser usada mesmo sem cabecalho certo.
        if len(dados.columns) == 1:
            encontrada = dados.columns[0]
        else:
            raise ParametroInvalido(
                f"coluna {coluna!r} nao encontrada. A planilha tem: "
                + ", ".join(str(c) for c in dados.columns)
            )

    return _itens(dados[encontrada])
