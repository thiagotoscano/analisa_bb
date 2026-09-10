"""
Construcao de filtros tipados.

Este e o modulo onde mora o risco: tudo aqui vem de campo de formulario e
termina dentro de uma clausula WHERE do SAS, onde nao existe parametro
ligado. A regra e uma so - o valor nunca e concatenado como texto sem
antes ser convertido para o tipo declarado da coluna.

Numero vira int ou float via Python, e se nao converter, o filtro e
recusado. Data vira literal SAS a partir de um objeto date, nunca de
texto. Texto e o unico caso que precisa de escape, e o escape do SAS para
aspas simples e dobrar a aspa.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any


MAX_ITENS_LISTA = 500


class FiltroInvalido(ValueError):
    """Filtro que nao pode ser convertido com seguranca."""


# ============================================================
# OPERADORES POR TIPO
# ============================================================

OPERADORES_TEXTO = {
    "igual a": "=",
    "diferente de": "ne",
    "contem": "contains",
    "comeca com": "=:",
    "esta na lista": "in",
    "esta vazio": "is null",
    "nao esta vazio": "is not null",
}

OPERADORES_NUMERO = {
    "igual a": "=",
    "diferente de": "ne",
    "maior que": ">",
    "maior ou igual a": ">=",
    "menor que": "<",
    "menor ou igual a": "<=",
    "entre": "between",
    "esta na lista": "in",
    "esta vazio": "is null",
    "nao esta vazio": "is not null",
}

OPERADORES_DATA = {
    "igual a": "=",
    "a partir de": ">=",
    "ate": "<=",
    "entre": "between",
    "esta vazio": "is null",
    "nao esta vazio": "is not null",
}

SEM_VALOR = {"is null", "is not null"}
DOIS_VALORES = {"between"}

MESES_SAS = [
    "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
]


def operadores_para(tipo: str) -> dict[str, str]:
    """Operadores validos para um tipo de coluna."""
    if tipo == "numero":
        return OPERADORES_NUMERO
    if tipo == "data":
        return OPERADORES_DATA
    return OPERADORES_TEXTO


def tipo_da_coluna(tipo_sas: str, formato: str = "") -> str:
    """
    Traduz o tipo do dicionario do SAS para o tipo de filtro.

    O SAS guarda data como numero; o que distingue uma data de um valor
    numerico qualquer e o formato aplicado a coluna.
    """
    formato = (formato or "").upper()

    if (tipo_sas or "").lower().startswith("num"):
        marcas = ("DATE", "DDMMYY", "MMDDYY", "YYMMDD", "JULIAN", "DATETIME", "E8601")
        if any(marca in formato for marca in marcas):
            return "data"
        return "numero"

    return "texto"


# ============================================================
# CONVERSAO SEGURA DE VALORES
# ============================================================

def _texto_sas(valor: Any) -> str:
    """Literal de texto. O escape do SAS para aspa simples e dobra-la."""
    return "'" + str(valor).replace("'", "''") + "'"


def _numero_sas(valor: Any) -> str:
    """
    Literal numerico.

    A conversao e a defesa: se o valor nao vira numero em Python, ele nao
    chega ao SAS. Nao ha escape a fazer, porque nao ha texto.
    """
    try:
        numero = float(str(valor).strip().replace(",", "."))
    except (TypeError, ValueError) as erro:
        raise FiltroInvalido(
            f"{valor!r} nao e numero, e esta coluna e numerica no SAS - por isso "
            f"o filtro nao aceita letras. Se o dado gravado tem letras, a "
            f"metadata da tabela e que esta divergindo: confirme com "
            f"diagnostico/colunas.py LIBREF.TABELA --coluna NOME"
        ) from erro

    return str(int(numero)) if numero.is_integer() else repr(numero)


def _data_sas(valor: Any) -> str:
    """
    Literal de data no formato '01JAN2026'd.

    Aceita apenas date/datetime. Texto e recusado de proposito: interpretar
    "01/02/2026" exigiria adivinhar entre dia/mes e mes/dia, e a interface
    ja entrega um seletor de data.
    """
    if isinstance(valor, date):
        return f"'{valor.day:02d}{MESES_SAS[valor.month - 1]}{valor.year}'d"

    raise FiltroInvalido(f"data invalida: {valor!r} (informe pelo seletor de data)")


def _converter(valor: Any, tipo: str) -> str:
    if tipo == "numero":
        return _numero_sas(valor)
    if tipo == "data":
        return _data_sas(valor)
    return _texto_sas(valor)


# ============================================================
# FILTRO
# ============================================================

@dataclass
class Filtro:
    """Uma condicao sobre uma coluna."""

    coluna: str
    tipo: str
    operador: str
    valor: Any = None
    valor_final: Any = None
    alias: str = ""
    """
    Tabela a que a coluna pertence, quando a consulta tem mais de uma.

    Sem isso, um filtro sobre uma coluna que existe em duas tabelas do
    join sai ambiguo e o SAS recusa. Vazio em consulta de tabela unica,
    onde qualificar seria ruido.
    """

    parametro: str = ""
    """
    Id do parametro do modelo que preenche este filtro, quando ele foi
    promovido a ajustavel.

    Vazio e o caso normal: o valor esta congelado no SQL. Preenchido, o
    valor sai do SQL e passa a vir do formulario na hora de executar - e
    o que separa um modelo reutilizavel de uma foto de uma consulta.

    A troca nao e so de origem do valor. Um filtro de lista promovido
    deixa de ser IN (...) com os itens escritos no codigo e vira uma
    subconsulta contra o dataset de parametro, que parametros.py cria em
    WORK. E o que permite 5000 itens onde a clausula IN aceita 500.
    """

    def para_sas(self) -> str:
        from nucleo.catalogo import validar_nome

        coluna = validar_nome(self.coluna, "coluna")

        if self.alias:
            coluna = f"{validar_nome(self.alias, 'alias')}.{coluna}"
        operador = operadores_para(self.tipo).get(self.operador)

        if operador is None:
            raise FiltroInvalido(
                f"operador {self.operador!r} nao vale para o tipo {self.tipo}"
            )

        if operador in SEM_VALOR:
            return f"{coluna} {operador}"

        if self.parametro:
            return self._para_sas_parametrizado(coluna, operador)

        if operador in DOIS_VALORES:
            inicio = _converter(self.valor, self.tipo)
            fim = _converter(self.valor_final, self.tipo)
            return f"{coluna} between {inicio} and {fim}"

        if operador == "in":
            itens = self._itens()

            if not itens:
                raise FiltroInvalido(f"lista vazia em {coluna}")

            if len(itens) > MAX_ITENS_LISTA:
                raise FiltroInvalido(
                    f"{len(itens)} itens em {coluna}: acima do limite de "
                    f"{MAX_ITENS_LISTA}. Listas grandes devem virar dataset "
                    f"de parametro, nao clausula IN."
                )

            valores = ", ".join(_converter(item, self.tipo) for item in itens)
            return f"{coluna} in ({valores})"

        if operador == "contains":
            return f"{coluna} contains {_texto_sas(self.valor)}"

        if self.valor is None or str(self.valor).strip() == "":
            raise FiltroInvalido(f"informe um valor para {coluna}")

        return f"{coluna} {operador} {_converter(self.valor, self.tipo)}"

    def _para_sas_parametrizado(self, coluna: str, operador: str) -> str:
        """
        A condicao quando o valor vem do formulario, nao do codigo.

        Escalar vira referencia a macro variavel. Nao ha aspas aqui de
        proposito: parametros.py ja entrega o valor convertido e citado
        conforme o tipo declarado - texto entre aspas, data como literal
        SAS. Repetir a citacao aqui produziria ''texto''.

        Lista vira subconsulta contra o dataset de parametro. E a mesma
        decisao que o modelo Audit ja tomava: join contra dataset em vez
        de IN concatenado, porque nao estoura o limite de macro variavel,
        nao abre injecao pelo formulario, e ainda empurra o filtro para o
        banco na maioria dos casos.
        """
        from nucleo.catalogo import validar_nome

        nome = validar_nome(self.parametro, "parametro")

        if operador == "in":
            # o mesmo nome que Parametro.dataset monta, e a coluna de
            # dentro dele e a propria coluna filtrada
            return (
                f"{coluna} in "
                f"(select {validar_nome(self.coluna, 'coluna')} "
                f"from WORK.p_{nome.lower()})"
            )

        if operador in DOIS_VALORES:
            return f"{coluna} between &{nome.lower()} and &{nome.lower()}_final"

        if operador == "contains":
            return f"{coluna} contains &{nome.lower()}"

        return f"{coluna} {operador} &{nome.lower()}"

    def _itens(self) -> list[str]:
        """Aceita lista pronta ou texto separado por virgula ou quebra de linha."""
        if isinstance(self.valor, (list, tuple, set)):
            bruto = list(self.valor)
        else:
            bruto = str(self.valor or "").replace("\n", ",").split(",")

        return [str(item).strip() for item in bruto if str(item).strip()]


def montar_where(filtros: list[Filtro]) -> str:
    """
    Junta os filtros preenchidos com AND.

    Filtro opcional em branco e omitido, nao gera clausula vazia. E o que
    evita produzir coisas como `IN ()`, que o SAS recusa.
    """
    partes: list[str] = []

    for filtro in filtros:
        if filtro is None:
            continue

        operador = operadores_para(filtro.tipo).get(filtro.operador)
        vazio = filtro.valor is None or str(filtro.valor).strip() == ""

        # Filtro promovido a parametro nao tem valor no momento em que o
        # SQL e montado - o valor so existe na execucao. Descarta-lo aqui
        # publicaria um modelo sem a condicao que o usuario acabou de
        # declarar, e sem aviso nenhum.
        if operador not in SEM_VALOR and vazio and not filtro.parametro:
            continue

        partes.append(filtro.para_sas())

    return " and ".join(partes)
