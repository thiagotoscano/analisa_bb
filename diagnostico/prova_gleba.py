"""
Prova da etapa 0 dos pareceres: da operacao a gleba, e da gleba ao CAR.

Roda o modelo modelos/prova_gleba com os casos de um gabarito e compara
com o que esta escrito nos pareceres. Diferente da tela, NAO para na
primeira etapa com erro: cada ida a maquina do banco custa caro, e um
caminho que falha nao pode esconder o resultado do outro.

Tambem lista as colunas das tabelas que os proximos blocos vao usar.

O relatorio sai sem nome, CPF ou numero completo: numeros longos e codigos
de CAR aparecem so com o final. Pode ser levado para fora da maquina do
banco. Os CSVs de --guardar tem numeros completos e NAO podem.

Gabarito: um CSV com ponto e virgula, em referencias/gabarito.csv (pasta
fora do Git). So NR_UNCO_OPR e obrigatoria:

    NR_UNCO_OPR;CONTRATO;PROPOSTA;REF_BACEN;DATA;GLEBA_UTILIZADA;GLEBA_INFORMADA;CAR;CAR_NOVO

CAR_NOVO e o CAR apresentado na defesa do cliente, quando houver. DATA aceita 18/02/2025 ou 02/2025. Salve como texto: o Excel corta numero
de 17 digitos.

Uso:
    python diagnostico/prova_gleba.py
    python diagnostico/prova_gleba.py --guardar
    python diagnostico/prova_gleba.py --qr          relatorio em QR code
    python diagnostico/prova_gleba.py --colunas     inclui as colunas das tabelas
    python diagnostico/prova_gleba.py --car-na-base le as colunas de CAR do catalogo

O relatorio traz o tempo de cada etapa, de cada leitura e o total: a 0.6.0
levou uns 20 minutos, e a 0.6.1 cortou o que ja estava respondido. A 0.6.1
mostrou que 25 dos 28 minutos eram da etapa 12; a 0.6.2 a refez em duas
consultas curtas.
"""

from __future__ import annotations

import argparse
import getpass
import re
import sys
import time
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from nucleo import configuracoes, executor, libnames, parametros  # noqa: E402
from nucleo.catalogo import validar_nome  # noqa: E402
from nucleo.envio import estados_da_mensagem  # noqa: E402
from nucleo import dominios, envio, geo  # noqa: E402
from portal import mapas  # noqa: E402
from nucleo import modelo as mod  # noqa: E402

CONFIG = RAIZ / "sas_config.py"
MODELO = RAIZ / "modelos" / "prova_gleba"
GABARITO = RAIZ / "referencias" / "gabarito.csv"
SAIDAS = RAIZ / "saidas"

LIBRARIES = ("RESULTS", "DB2COP", "DB2RCO", "DB2GST", "DB2OPR")

CAMPOS = (
    "NR_UNCO_OPR", "CONTRATO", "PROPOSTA", "REF_BACEN", "DATA",
    "GLEBA_UTILIZADA", "GLEBA_INFORMADA", "CAR", "CAR_NOVO",
)

# Tabelas dos proximos blocos. O dicionario traz a descricao, nao as colunas.
TABELAS = (
    ("DB2COP", "LCZC_GEO_EPRD_OBJ"),
    ("DB2COP", "OPR_RRL_DSCF"),
    ("DB2COP", "MTR_OPR_RRL_DSCF"),
    ("DB2COP", "DSCL_OPR"),
    ("DB2COP", "DSCL_ITEM_FNCD"),
    ("DB2RCO", "CDL_RRL"),
    ("DB2RCO", "MSG"),
    ("DB2RCO", "LCZC_EPRD_DTNC_MSG"),
    ("DB2RCO", "PRT_BEM_RLCD_MSG"),
    ("DB2RCO", "OPR_NO_BC"),
    ("DB2RCO", "EPRD_OPR_NO_BC"),
    ("DB2GST", "OPR_FCH_SRVC_TCN"),
    ("DB2GST", "FCH_SRVC_TCN"),
    ("DB2GST", "RLZC_SRVC_TCN"),
    ("DB2GST", "RSM_SRVC_TCN"),
    ("ORASIG", "UTZO_GER_OBJ_NEG_CRD"),
    ("ORASIG", "HST_UTZO_GER_OBJ"),
    ("ORASIG", "CAR_ORG_EXNO"),
)


# ============================================================
# NORMALIZACAO
# ============================================================

def digitos(valor) -> str:
    """So os digitos, sem zeros a esquerda. Vazio quando nao ha nada."""
    if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
        return ""

    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)

    return re.sub(r"\D", "", str(valor)).lstrip("0")


def normalizar_car(texto: str) -> str:
    """
    UF-1234567-32 caracteres, com hifens.

    Os pareceres escrevem o codigo com e sem hifen, as vezes os dois no
    mesmo documento. O Oracle guarda com.
    """
    limpo = re.sub(r"[^A-Z0-9]", "", (texto or "").upper())
    achado = re.fullmatch(r"([A-Z]{2})(\d{7})([A-F0-9]{32})", limpo)

    return "-".join(achado.groups()) if achado else ""


def mascarar(texto: str) -> str:
    """Troca numero longo e codigo de CAR pelo final, no relatorio inteiro."""
    texto = re.sub(
        r"\b([A-Z]{2})-?\d{7}-?[A-F0-9]{28}([A-F0-9]{4})\b", r"\1-...\2", texto
    )
    # CPF e CNPJ com pontuacao escapavam da regra dos numeros longos: os
    # grupos tem menos de 7 digitos. Saem inteiros, sem final.
    texto = re.sub(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)", "CPF ***", texto)
    texto = re.sub(r"(?<!\d)\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}(?!\d)", "CNPJ ***", texto)
    return re.sub(r"\d{3,}(\d{4})(?!\d)", r"...\1", texto)


def ler_gabarito(caminho: Path) -> list[dict[str, str]]:
    dados = pd.read_csv(
        caminho, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig"
    )
    dados.columns = [str(c).strip().upper() for c in dados.columns]

    if "NR_UNCO_OPR" not in dados.columns:
        raise ValueError("o gabarito precisa da coluna NR_UNCO_OPR, separada por ;")

    casos = []

    for linha, (_, bruto) in enumerate(dados.iterrows(), start=2):
        caso = {c: str(bruto.get(c, "")).strip() for c in CAMPOS}

        if not any(caso.values()):
            continue

        if not re.fullmatch(r"\d{17}", caso["NR_UNCO_OPR"]):
            raise ValueError(
                f"linha {linha}: NR_UNCO_OPR precisa de 17 dígitos. "
                "Se o arquivo passou pelo Excel, o número pode ter sido cortado."
            )

        for campo in ("CAR", "CAR_NOVO"):
            if caso[campo]:
                car = normalizar_car(caso[campo])
                if not car:
                    raise ValueError(f"linha {linha}: código de {campo} incompleto")
                caso[campo] = car

        if caso["CAR_NOVO"] and not caso["CAR"]:
            raise ValueError(f"linha {linha}: CAR_NOVO sem o CAR informado na operação")

        casos.append(caso)

    if not casos:
        raise ValueError("o gabarito não tem nenhum caso")

    return casos


# ============================================================
# COMPARACAO
# ============================================================

def _linhas(quadros: dict, nome: str, coluna: str, valor: str) -> pd.DataFrame:
    """Linhas de um quadro em que a coluna, normalizada, e o valor."""
    quadro = quadros.get(nome)

    if quadro is None or coluna not in quadro.columns or not valor:
        return pd.DataFrame()

    return quadro[quadro[coluna].map(digitos) == valor]


def _confere(rotulo: str, esperado: str, obtidos: set[str]) -> str:
    obtidos = {o for o in obtidos if o}

    if not obtidos:
        return f"{rotulo}: NÃO VEIO"
    if not esperado:
        return f"{rotulo}: veio, sem valor no gabarito para comparar"
    if esperado in obtidos:
        extra = f" (e mais {len(obtidos) - 1})" if len(obtidos) > 1 else ""
        return f"{rotulo}: BATE{extra}"

    return f"{rotulo}: NÃO BATE, veio " + "; ".join(
        _diferenca(esperado, o) for o in sorted(obtidos)
    )


def _diferenca(esperado: str, obtido: str) -> str:
    """
    O valor que veio, e como ele difere do esperado.

    O relatorio mascara numero longo, entao "veio ...1101" sozinho nao diz
    nada quando o esperado tambem termina em 1101. Tamanho e posicao dizem:
    o codigo pode ter digito verificador, prefixo ou outro formato.
    """
    if esperado in obtido:
        relacao = "contém o esperado"
    elif obtido in esperado:
        relacao = "está dentro do esperado"
    else:
        relacao = "outro número"

    return f"{obtido} ({len(obtido)} dígitos, esperado {len(esperado)}; {relacao})"


def _data(valor):
    """Timestamp, ou None. Aceita o que o SAS devolve."""
    data = pd.to_datetime(valor, errors="coerce")
    return None if pd.isna(data) else data


def data_do_gabarito(texto: str):
    """(data, so_mes). 02/2025 vira o primeiro dia do mes, com a marca."""
    for formato, so_mes in (("%d/%m/%Y", False), ("%m/%Y", True)):
        data = pd.to_datetime(texto, format=formato, errors="coerce")
        if not pd.isna(data):
            return data, so_mes

    return None, False


def versao_vigente(versoes: pd.DataFrame, data) -> pd.DataFrame:
    """Versoes do CAR que valiam na data. Sem fim de vigencia = ainda vale."""
    if versoes.empty or data is None:
        return versoes.iloc[0:0]

    inicio = pd.to_datetime(versoes["DT_INC_VGC"], errors="coerce")
    fim = pd.to_datetime(versoes["DT_FIM_VGC"], errors="coerce")
    data = data.normalize()

    return versoes[(inicio.dt.normalize() <= data) & (fim.isna() | (fim > data))]


def _percentual(linha) -> str:
    area, dentro = linha["AREA_GLEBA_HA"], linha["AREA_DENTRO_HA"]

    if pd.isna(area) or pd.isna(dentro) or area <= 0:
        return "sem área para calcular"

    return f"{100 * dentro / area:.2f}% da gleba ({dentro:.2f} de {area:.2f} ha)"


def _confere_data(rotulo: str, data, esperada, so_mes: bool) -> str:
    if data is None:
        return f"{rotulo}: NÃO VEIO"
    if esperada is None:
        return f"{rotulo}: {data:%d/%m/%Y}, sem valor no gabarito para comparar"

    igual = (data.year, data.month) == (esperada.year, esperada.month) and (
        so_mes or data.day == esperada.day
    )

    if not igual:
        return f"{rotulo}: NÃO BATE, veio {data:%d/%m/%Y}"

    return f"{rotulo}: BATE" + (f", {data:%d/%m/%Y} (o parecer só traz mês e ano)" if so_mes else "")


# Onde procurar a data escrita no parecer: quadro e coluna que liga a operacao.
FONTES_DE_DATA = (
    ("prova_base", "NR_UNCO_OPR", "TCOP183"),
    ("prova_cdl", "OPR_TXT", "CDL_RRL"),
    ("prova_opr_bc", "OPR_TXT", "OPR_NO_BC"),
    ("prova_ctr", "OPR_TXT", "CTR_OPR"),
)


def onde_esta_a_data(operacao: str, quadros, esperada, so_mes: bool) -> list[str]:
    """
    Todas as colunas de data, das tabelas da operacao, que tem a data do
    parecer. Serve para descobrir de onde a area tira a formalizacao, sem
    adivinhar o nome da coluna.
    """
    if esperada is None:
        return []

    achadas = []

    for nome, chave, rotulo in FONTES_DE_DATA:
        linhas = _linhas(quadros, nome, chave, operacao)

        for coluna in linhas.columns:
            valores = linhas[coluna]
            if not pd.api.types.is_datetime64_any_dtype(valores):
                continue
            for valor in valores.dropna():
                igual = (valor.year, valor.month) == (esperada.year, esperada.month) and (
                    so_mes or valor.day == esperada.day
                )
                if igual:
                    achadas.append(f"{rotulo}.{coluna}")
                    break

    return achadas


def comparar(caso: dict[str, str], quadros: dict[str, pd.DataFrame]) -> list[str]:
    """As linhas do relatorio para um caso."""
    operacao = digitos(caso["NR_UNCO_OPR"])
    utilizada = digitos(caso["GLEBA_UTILIZADA"])
    informada = digitos(caso["GLEBA_INFORMADA"])
    texto: list[str] = []

    # ---- cadastro: RESULTS.TCOP183_TXT e a cedula no RCO ----
    base = _linhas(quadros, "prova_base", "NR_UNCO_OPR", operacao)
    cdl = _linhas(quadros, "prova_cdl", "OPR_TXT", operacao)
    esperada, so_mes = data_do_gabarito(caso["DATA"])
    opr_bc = _linhas(quadros, "prova_opr_bc", "OPR_TXT", operacao)
    formalizacao = _data(opr_bc.iloc[0]["DT_FRMZ_OPR"]) if len(opr_bc) else None
    emissao = _data(cdl.iloc[0]["DT_EMS"]) if len(cdl) else None
    prevista = _data(base.iloc[0]["DTA_PARA_FORM"]) if len(base) else None

    if base.empty:
        texto.append("TCOP183 (RESULTS): operação NÃO VEIO")
    else:
        for rotulo, campo, coluna in (
            ("Proposta", "PROPOSTA", "NRO_PROP"),
            ("Contrato", "CONTRATO", "NRO_OPER"),
            ("Ref. Bacen no TCOP183", "REF_BACEN", "NR_REF_RCR"),
        ):
            texto.append(
                _confere(rotulo, digitos(caso[campo]), set(base[coluna].map(digitos)))
            )

    if cdl.empty:
        texto.append("Cédula (RCO): NÃO VEIO")
    else:
        texto.append(_confere(
            "Ref. Bacen na cédula", digitos(caso["REF_BACEN"]),
            set(cdl["REF_BC_TXT"].map(digitos)),
        ))

    # OPR_NO_BC veio vazia para as sete operacoes na segunda execucao.
    # Fica calada quando nao traz nada, para nao repetir sete linhas inuteis.
    if len(opr_bc):
        texto.append(_confere(
            "Ref. Bacen na operação", digitos(caso["REF_BACEN"]),
            set(opr_bc["REF_BC_TXT"].map(digitos)),
        ))
        texto.append(_confere_data("Formalização (Bacen)", formalizacao, esperada, so_mes))
    texto.append(_confere_data("Emissão da cédula", emissao, esperada, so_mes))

    if prevista is not None:
        texto.append(_confere_data("Data para formalização (TCOP183)", prevista, esperada, so_mes))

    if esperada is not None:
        onde = onde_esta_a_data(operacao, quadros, esperada, so_mes)
        texto.append(
            "Data do parecer aparece em: " + (", ".join(onde) or "NENHUMA coluna de data")
        )

    # A versao do CAR e escolhida pela data mais confiavel que houver.
    data = formalizacao or emissao or prevista or esperada

    dscl = quadros.get("prova_dscl", pd.DataFrame())
    if len(cdl) and len(dscl):
        desc = dscl[dscl["CDL_TXT"].map(digitos).isin(set(cdl["CDL_TXT"].map(digitos)))]
        for _, linha in desc.iterrows():
            quando = _data(linha["DT_DSCL_OPR"])
            texto.append(
                "Desclassificação: "
                + (f"{quando:%d/%m/%Y}" if quando is not None else "sem data")
                + f", motivo {dominios.descrever('desclassificacao_motivo', linha['CD_MTV_DSCL_OPR'])[0]}"
                + f", tipo {dominios.descrever('desclassificacao_tipo', linha['CD_TIP_DSCL_OPR'])[0]}"
                + f", estado {dominios.descrever('desclassificacao_estado', linha['CD_EST_DSCL_OPR'])[0]}"
            )

    # ---- os dois caminhos ----
    cop = _linhas(quadros, "prova_cop", "NR_UNCO_OPR", operacao)
    rco = _linhas(quadros, "prova_rco", "OPR_TXT", operacao)
    achadas: set[str] = set()

    for rotulo, linhas in (("Caminho A (COP)", cop), ("Caminho B (RCO)", rco)):
        glebas = set(linhas["UTZO_TXT"].map(digitos)) - {""} if len(linhas) else set()
        achadas |= glebas
        texto.append(_confere(f"{rotulo}, gleba utilizada", utilizada, glebas))

    if len(cop):
        contagem = cop["ORIGEM"].value_counts()
        texto.append(
            "  chave que casou no COP: "
            + ", ".join(f"{k} ({v})" for k, v in contagem.items())
        )

        if "GLBA_TXT" in cop.columns:
            gleba_cop = set(cop["GLBA_TXT"].map(digitos)) - {""}
            texto.append(_confere("Caminho A (COP), gleba informada", informada, gleba_cop))

    if len(rco) and "INFD_TXT" in rco.columns:
        gleba_rco = set(rco["INFD_TXT"].map(digitos)) - {""}
        texto.append(_confere("Caminho B (RCO), gleba informada", informada, gleba_rco))

    # ---- Oracle ----
    objetos: set[str] = set()

    for linhas, coluna in ((cop, "GLBA_TXT"), (rco, "INFD_TXT")):
        if len(linhas) and coluna in linhas.columns:
            objetos |= set(linhas[coluna].map(digitos)) - {""}

    # Uma linha por situacao, e nao por utilizacao: na segunda execucao
    # foram 668 linhas iguais, e o relatorio virou 75 QR codes.
    situacoes: dict[str, list[str]] = {}

    for gleba in sorted(achadas | ({utilizada} - {""})):
        linhas = _linhas(quadros, "prova_utzo", "NR_UTZO_GER", gleba)
        historico = _linhas(quadros, "prova_utzo_hst", "NR_UTZO_GER", gleba)

        if linhas.empty and len(historico):
            situacao = "só no HISTÓRICO, deixou de valer"
            objetos |= set(historico["CD_OBJ_ESPA"].map(digitos)) - {""}
        elif linhas.empty:
            situacao = "NÃO EXISTE"
        else:
            com = int((linhas["TEM_GEOMETRIA"] == 1).sum())
            situacao = "existe, " + ("com geometria" if com else "SEM geometria")
            objetos |= set(linhas["CD_OBJ_ESPA"].map(digitos)) - {""}

        situacoes.setdefault(situacao, []).append(gleba)

    for situacao, glebas in situacoes.items():
        if len(glebas) <= 3:
            for gleba in glebas:
                texto.append(f"Oracle, utilização {gleba}: {situacao}")
        else:
            marca = " (inclui a do gabarito)" if utilizada in glebas else ""
            texto.append(f"Oracle, {len(glebas)} utilizações{marca}: {situacao}")

    if informada:
        if informada in objetos:
            texto.append("Gleba informada: É a gleba por trás da utilizada")
        elif len(_linhas(quadros, "prova_obj", "CD_OBJ_ESPA_GLBA", informada)):
            texto.append("Gleba informada: existe no Oracle, mas é OUTRA gleba")
        elif len(_linhas(quadros, "prova_utzo", "NR_UTZO_GER", informada)):
            texto.append("Gleba informada: é um número de utilização, não de gleba")
        else:
            texto.append("Gleba informada: NÃO ENCONTRADA no Oracle")

    texto += car_gravado(caso, quadros)
    texto += mensagens_rco(caso, quadros)

    # ---- CAR ----
    if not caso["CAR"]:
        texto.append("CAR: sem código no gabarito")
        return texto

    texto += _car_informado(caso, quadros, objetos, data)

    if caso["CAR_NOVO"]:
        texto += _car_novo(caso, quadros, objetos, data)

    return texto


def _car_informado(caso, quadros, objetos, data) -> list[str]:
    """Versoes do CAR da operacao e quanto da gleba estava dentro dele."""
    texto: list[str] = []

    carros = quadros.get("prova_car", pd.DataFrame())
    versoes = (
        carros[carros["CD_CAR"].str.strip() == caso["CAR"]] if len(carros) else carros
    )

    if versoes.empty:
        texto.append("CAR informado: NÃO VEIO do Oracle")
        return texto

    vigentes = versao_vigente(versoes, data)
    texto.append(
        f"CAR informado: {len(versoes)} versões, {len(vigentes)} vigente(s) na contratação"
        + (f" ({data:%d/%m/%Y})" if data is not None else "")
    )

    if "TX_EST_CAR" in versoes.columns:
        for rotulo, quando in (("na contratação", data), ("hoje", pd.Timestamp.now())):
            situacao = sorted(set(
                versao_vigente(versoes, quando)["TX_EST_CAR"].astype(str).str.strip()
            ))
            texto.append(f"Situação do CAR {rotulo}: {', '.join(situacao) or 'sem versão vigente'}")

    sobrep = quadros.get("prova_sobrep", pd.DataFrame())

    if not objetos:
        texto.append("Sobreposição: sem gleba desta operação para calcular")
        return texto

    if sobrep.empty:
        texto.append("Sobreposição: NÃO CALCULADA")
        return texto

    do_caso = sobrep[
        (sobrep["CD_CAR"].str.strip() == caso["CAR"])
        & sobrep["CD_OBJ_ESPA_GLBA"].map(digitos).isin(objetos)
    ]

    for rotulo, quando in (("na contratação", data), ("hoje", pd.Timestamp.now())):
        partes = versao_vigente(do_caso, quando)

        if partes.empty:
            texto.append(f"Gleba dentro do CAR {rotulo}: sem versão vigente")

        for _, linha in partes.iterrows():
            texto.append(f"Gleba dentro do CAR {rotulo}: {_percentual(linha)}")

    return texto


def _car_novo(caso, quadros, objetos, data) -> list[str]:
    """
    O CAR apresentado na defesa. Os favoraveis de referencia pedem duas
    contas: quanto do CAR antigo o novo incorpora, e quanto da gleba esta
    dentro do novo (o GST aceita acima de 95%).
    """
    novo, antigo = caso["CAR_NOVO"], caso["CAR"]
    agora = pd.Timestamp.now()
    texto: list[str] = []

    carros = quadros.get("prova_car", pd.DataFrame())
    versoes = carros[carros["CD_CAR"].str.strip() == novo] if len(carros) else carros

    if versoes.empty:
        texto.append("CAR novo (defesa): NÃO VEIO do Oracle")
        return texto

    vigentes = versao_vigente(versoes, agora)
    situacao = sorted(set(vigentes["TX_EST_CAR"].astype(str).str.strip())) if len(vigentes) else []
    texto.append(
        f"CAR novo (defesa): {len(versoes)} versões, situação hoje: "
        + (", ".join(situacao) or "sem versão vigente")
    )

    sobrep = quadros.get("prova_sobrep", pd.DataFrame())
    if objetos and len(sobrep):
        do_novo = sobrep[
            (sobrep["CD_CAR"].str.strip() == novo)
            & sobrep["CD_OBJ_ESPA_GLBA"].map(digitos).isin(objetos)
        ]
        partes = versao_vigente(do_novo, agora)
        if partes.empty:
            texto.append("Gleba dentro do CAR novo hoje: sem versão vigente")
        for _, linha in partes.iterrows():
            texto.append(f"Gleba dentro do CAR novo hoje: {_percentual(linha)}")

    pares = quadros.get("prova_car_novo", pd.DataFrame())
    if len(pares):
        pares = pares[
            (pares["CD_ANTIGO"].str.strip() == antigo) & (pares["CD_NOVO"].str.strip() == novo)
        ]

    if pares.empty:
        texto.append("CAR informado dentro do CAR novo: NÃO CALCULADO")
        return texto

    pares = _so_a_versao_vigente_do_novo(pares, vigentes)

    # Na contratacao, ou a ultima versao do antigo, se ele ja foi trocado.
    escolhas = [("na contratação", versao_vigente(pares, data))]
    ultima = pares.sort_values("DT_INC_VGC").tail(1)
    escolhas.append(("na última versão", ultima))

    for rotulo, linhas in escolhas:
        if linhas.empty:
            texto.append(f"CAR informado {rotulo} dentro do CAR novo: sem versão vigente")
        for _, linha in linhas.iterrows():
            texto.append(f"CAR informado {rotulo} dentro do CAR novo: {_incorporado(linha)}")

    return texto


def _so_a_versao_vigente_do_novo(pares: pd.DataFrame, vigentes: pd.DataFrame) -> pd.DataFrame:
    """
    Do CAR novo, so a versao vigente hoje, a mesma da conta da gleba.

    O Oracle deixa varias versoes do novo sem fim de vigencia, e o passo 9
    cruza o antigo com todas: a quinta execucao deu ate nove linhas por
    caso, de 0% a 100%. Sem versao vigente, fica a mais recente.
    """
    if "NOVO_INC_VGC" not in pares.columns:
        return pares

    inicio_novo = pd.to_datetime(pares["NOVO_INC_VGC"], errors="coerce")
    alvo = pd.NaT

    if len(vigentes) and "DT_INC_VGC" in vigentes.columns:
        alvo = pd.to_datetime(vigentes["DT_INC_VGC"], errors="coerce").max()

    if pd.isna(alvo) or not (inicio_novo == alvo).any():
        alvo = inicio_novo.max()

    return pares[inicio_novo == alvo]


def _incorporado(linha) -> str:
    area, comum = linha["AREA_ANTIGO_HA"], linha["AREA_COMUM_HA"]

    if pd.isna(area) or pd.isna(comum) or area <= 0:
        return "sem área para calcular"

    return f"{100 * comum / area:.2f}% do antigo ({comum:.2f} de {area:.2f} ha)"


def car_gravado(caso, quadros) -> list[str]:
    """
    O que as colunas de CAR da base trazem para a operacao, comparado com
    o CAR informado e com o CAR novo do parecer. Uma linha por coluna.
    """
    gravados = quadros.get("prova_car_base")
    if gravados is None or gravados.empty:
        # Sem --car-na-base: o CAR da operacao hoje vem da etapa 11.
        bem = quadros.get("prova_prt_bem")
        if bem is None or bem.empty or "NR_CAR" not in bem.columns:
            return []
        gravados = pd.DataFrame({
            "OPR": bem["OPR_TXT"].map(digitos),
            "ORIGEM": "DB2RCO.PRT_BEM.NR_CAR",
            "VALOR": bem["NR_CAR"].map(lambda v: str(v or "").strip()),
        })

    operacao = digitos(caso["NR_UNCO_OPR"])
    linhas = gravados[gravados["OPR"] == operacao]
    texto = []

    for origem, grupo in linhas.groupby("ORIGEM", sort=True):
        achados = []
        for valor in dict.fromkeys(grupo["VALOR"]):
            car = normalizar_car(valor)
            if car and car == caso["CAR_NOVO"]:
                achados.append(f"{car} (É O CAR NOVO do parecer)")
            elif car and car == caso["CAR"]:
                achados.append(f"{car} (é o informado)")
            else:
                achados.append(f"{car or valor} (outro)")
        texto.append(f"CAR na base, {origem}: {'; '.join(achados)}")

    return texto


def _quando_da_mensagem(codigo: str) -> str:
    """O numero da mensagem comeca por AAAAMMDDHHMM. Vazio se nao comecar."""
    numero = digitos(codigo)
    quando = pd.to_datetime(numero[:12], format="%Y%m%d%H%M", errors="coerce")
    return "" if pd.isna(quando) else f"{quando:%d/%m/%Y %H:%M}"


def _qual_car(car: str, caso) -> str:
    if not car:
        return "sem CAR"
    if car == caso["CAR_NOVO"]:
        return f"{car} (É O CAR NOVO do parecer)"
    if car == caso["CAR"]:
        return f"{car} (é o informado)"
    return f"{car} (outro)"


TABELA_PRT_MSG = "PRT_BEM_RLCD_MSG"
QUADROS_PRT_MSG = ("prova_prt_msg", "prova_prt_cod", "prova_prt_car")


def _cedulas_do_caso(caso, quadros) -> set[str]:
    cdl = _linhas(quadros, "prova_cdl", "OPR_TXT", digitos(caso["NR_UNCO_OPR"]))
    return {digitos(c) for c in cdl.get("CDL_TXT", [])} - {""}


def _cars_do_caso(caso, quadros) -> set[str]:
    cars = {caso["CAR"], caso["CAR_NOVO"]}
    gravados = quadros.get("prova_car_base")
    if gravados is not None and len(gravados):
        do_caso = gravados[gravados["OPR"] == digitos(caso["NR_UNCO_OPR"])]
        cars |= {normalizar_car(v) for v in do_caso["VALOR"]}
    return cars - {""}


def coluna_da_mensagem(prt: pd.DataFrame, codigos) -> str:
    """
    A coluna do proprietario cujos valores sao numeros de mensagem. A 0.5.0
    supunha CD_MSG; a 0.5.1 procura em todas. Vazio se nenhuma casa.
    """
    procurados = {digitos(c) for c in codigos} - {""}
    if prt is None or prt.empty or not procurados:
        return ""

    acertos = {}
    for coluna in prt.columns:
        if coluna == "OPR_TXT":
            continue
        valores = prt[coluna].map(digitos)
        acertos[coluna] = int(valores.isin(procurados).sum())

    # Empate: o CD_MSG primeiro, depois a ordem das colunas.
    melhor = max(acertos, key=lambda c: (acertos[c], c == "CD_MSG"), default="")
    return melhor if melhor and acertos[melhor] > 0 else ""


def proprietario_do_caso(caso, quadros) -> pd.DataFrame:
    """
    As linhas de PRT_BEM_RLCD_MSG do caso, das tres buscas: pela cedula
    (OPR_TXT), pelo numero da mensagem e pelo CAR. As duas ultimas nao
    trazem a operacao; a linha e do caso se casar com uma mensagem, a
    cedula ou um CAR dele.
    """
    operacao = digitos(caso["NR_UNCO_OPR"])
    msg = _linhas(quadros, "prova_msg", "OPR_TXT", operacao)
    codigos = {digitos(c) for c in msg.get("CD_MSG", [])} - {""}
    cedulas = _cedulas_do_caso(caso, quadros)
    cars = _cars_do_caso(caso, quadros)
    partes = []

    for nome in QUADROS_PRT_MSG:
        quadro = quadros.get(nome)
        if quadro is None or quadro.empty:
            continue
        quadro = quadro.copy()
        quadro.columns = [str(c).strip().upper() for c in quadro.columns]

        if "OPR_TXT" in quadro.columns:
            partes.append(quadro[quadro["OPR_TXT"].map(digitos) == operacao])
            continue

        do_caso = pd.Series(False, index=quadro.index)
        for coluna in quadro.columns:
            valores = quadro[coluna].map(digitos)
            do_caso |= valores.isin(codigos) | (
                valores.isin(cedulas) if coluna == "NR_CAD_CDL_RRL" else False
            )
        if "NR_CAR" in quadro.columns:
            do_caso |= quadro["NR_CAR"].map(normalizar_car).isin(cars)
        partes.append(quadro[do_caso])

    partes = [p for p in partes if len(p)]
    if not partes:
        return pd.DataFrame()

    return pd.concat(partes, ignore_index=True).drop_duplicates(
        subset=[c for c in partes[0].columns if c != "OPR_TXT"]
    )


def _numero(valor) -> str:
    numero = pd.to_numeric(valor, errors="coerce")
    return "?" if pd.isna(numero) else f"{numero:,.0f}".replace(",", ".")


def diagnostico_proprietario(casos, quadros) -> list[str]:
    """
    Secao do relatorio: por que o CAR por mensagem nao veio. Catalogo,
    tamanho da tabela, faixa de cedulas e qual coluna casa com as mensagens.
    """
    cat = quadros.get("prova_msg_cat")
    tam = quadros.get("prova_prt_tam")
    if (cat is None or cat.empty) and (tam is None or tam.empty):
        return []

    # A 0.5.1 devolveu a contagem com os nomes em outra caixa: "?" no relatorio.
    if cat is not None:
        cat = cat.rename(columns=lambda c: str(c).strip().upper())
    if tam is not None:
        tam = tam.rename(columns=lambda c: str(c).strip().upper())

    texto = ["", f"PROPRIETÁRIO POR MENSAGEM (DB2RCO.{TABELA_PRT_MSG})"]

    if cat is not None and len(cat):
        cat = cat.assign(
            _T=cat["TBNAME"].astype(str).str.strip().str.upper(),
            _N=cat["NAME"].astype(str).str.strip().str.upper(),
        )
        for tabela, grupo in cat.groupby("_T", sort=True):
            grupo = grupo.sort_values("COLNO") if "COLNO" in grupo else grupo
            cardf = grupo["CARDF"].iloc[0] if "CARDF" in grupo else None
            texto.append(
                f"  {tabela}: {len(grupo)} colunas, {_numero(cardf)} linhas pelo catálogo"
            )
            if tabela in (TABELA_PRT_MSG, "MSG"):
                # Em MSG se procura a coluna do retorno do Bacen: "Respondida"
                # (estado 5) nao diz se a alteracao foi aceita.
                texto.append(f"    colunas: {', '.join(grupo['_N'])}")
        em_comum = sorted(
            set(cat.loc[cat["_T"] == TABELA_PRT_MSG, "_N"])
            & set(cat.loc[cat["_T"] == "MSG", "_N"])
        )
        texto.append(
            f"  colunas em comum com MSG: {', '.join(em_comum) or 'nenhuma'}"
        )

    cedulas = set()
    for caso in casos:
        cedulas |= _cedulas_do_caso(caso, quadros)

    if tam is not None and len(tam):
        # A 0.5.3 ainda deu "?": o union all do DB2 pode chegar sem os nomes.
        # Sem eles, vale a ordem do select (tabela, linhas, menor, maior).
        if "TABELA" not in tam.columns and tam.shape[1] >= 4:
            tam = tam.set_axis(
                ["TABELA", "LINHAS", "MENOR_CDL", "MAIOR_CDL", *tam.columns[4:]], axis=1
            )
        for _, linha in tam.iterrows():
            menor, maior = digitos(linha.get("MENOR_CDL")), digitos(linha.get("MAIOR_CDL"))
            faixa = ""
            if menor and maior and cedulas:
                dentro = sum(int(menor) <= int(c) <= int(maior) for c in cedulas)
                faixa = f", cédulas da prova dentro da faixa: {dentro} de {len(cedulas)}"
            texto.append(
                f"  {str(linha.get('TABELA', '')).strip()}: "
                f"{_numero(linha.get('LINHAS'))} linhas contadas{faixa}"
            )

    codigos = set()
    msg = quadros.get("prova_msg")
    if msg is not None and "CD_MSG" in msg.columns:
        codigos = {digitos(c) for c in msg["CD_MSG"]} - {""}

    rotulos = {
        "prova_prt_msg": "pela cédula",
        "prova_prt_cod": "pelo número da mensagem",
        "prova_prt_car": "pelo CAR",
    }
    for nome, rotulo in rotulos.items():
        quadro = quadros.get(nome)
        if quadro is None or quadro.empty:
            texto.append(f"  busca {rotulo}: 0 linhas")
            continue
        quadro = quadro.copy()
        quadro.columns = [str(c).strip().upper() for c in quadro.columns]
        partes = [f"  busca {rotulo}: {len(quadro)} linhas"]
        chave = coluna_da_mensagem(quadro, codigos)
        if chave:
            casam = int(quadro[chave].map(digitos).isin(codigos).sum())
            partes.append(f"a coluna {chave} casa com o número da mensagem em {casam}")
        else:
            partes.append("nenhuma coluna casa com o número da mensagem")
        if "NR_CAD_CDL_RRL" in quadro.columns and cedulas:
            daqui = int(quadro["NR_CAD_CDL_RRL"].map(digitos).isin(cedulas).sum())
            partes.append(f"{daqui} com a cédula da prova")
        texto.append(", ".join(partes))

    return texto


def diagnostico_geometria(casos, quadros) -> list[str]:
    """
    Secao do relatorio: a geometria da etapa 12 chegou inteira e se le?
    Sem coordenada nenhuma: so tamanhos, contagens e as medidas que o portal
    tira dela (distancia e deslocamento), para conferir com o Oracle.
    """
    bruto = quadros.get("prova_geo")
    col = quadros.get("prova_geo_col")
    cat = quadros.get("prova_geo_cat")
    if bruto is None and col is None and cat is None:
        return []

    texto = ["", "GEOMETRIA (etapa 12)"]
    geometrias = geo.juntar_fatias(bruto)
    if bruto is not None:
        texto.append(
            f"  {len(bruto)} fatias, {len(geometrias)} geometrias: "
            f"{sum(g.tipo == 'GLEBA' for g in geometrias)} glebas, "
            f"{sum(g.tipo == 'CAR' for g in geometrias)} versões de CAR"
        )
    for g in geometrias:
        if g.tipo == "CAR":
            fim = _data(g.fim)
            nome = (f"CAR {g.id} versão {g.versao} (de {_data(g.inicio):%d/%m/%Y}"
                    f"{f' a {fim:%d/%m/%Y}' if fim is not None else ', vigente'})"
                    if _data(g.inicio) is not None else f"CAR {g.id} versão {g.versao}")
        else:
            nome = f"Gleba {g.id}"
        try:
            poligonos = geo.ler_wkt(g.wkt)
            vertices = sum(len(anel) for pol in poligonos for anel in pol)
            leitura = f"{len(poligonos)} polígono(s), {vertices} vértices"
        except geo.GeometriaInvalida as erro:
            leitura = f"NÃO LÊ: {erro}"
        texto.append(
            f"  {nome}: {len(g.wkt)} caracteres, SRID {g.srid or '?'}, "
            f"{'completa' if g.completa else 'INCOMPLETA'}, {leitura}"
        )

    if col is not None and len(col):
        c = col.rename(columns=lambda x: str(x).strip().upper()).iloc[0]
        texto.append(
            f"  TX_EST_CAR no Oracle: {str(c.get('DATA_TYPE', '')).strip()}"
            f"({_numero(c.get('CHAR_LENGTH'))} {'caracteres' if str(c.get('CHAR_USED', '')).strip() == 'C' else 'bytes'}, "
            f"{_numero(c.get('DATA_LENGTH'))} bytes)"
        )
    if cat is not None:
        c = cat.rename(columns=lambda x: str(x).strip().upper())
        if len(c):
            achadas = [
                f"{str(r.get('TBNAME', '')).strip()}.{str(r.get('NAME', '')).strip()} "
                f"({str(r.get('COLTYPE', '')).strip()} {_numero(r.get('LENGTH'))})"
                for _, r in c.iterrows()
            ]
            texto.append(f"  RCO, colunas com cara de geometria: {len(achadas)}")
            texto += [f"    {a}" for a in achadas]
        else:
            texto.append("  RCO, colunas com cara de geometria: nenhuma")

    # As figuras do portal, montadas pelo mesmo codigo, caso a caso.
    if geometrias and envio.pode_montar(quadros):
        for ordem, caso in enumerate(casos, start=1):
            try:
                montado = envio.montar_caso(
                    caso["NR_UNCO_OPR"], quadros, modelo="prova_gleba", versao="",
                    executada_em=pd.Timestamp.now().to_pydatetime(),
                    car_novo=caso.get("CAR_NOVO", ""),
                )
                tela = mapas.para_tela(montado)
            except Exception as erro:  # noqa: BLE001 - o relatorio segue
                texto.append(f"  Caso {ordem}: mapa não montou ({erro})")
                continue
            for f in tela["figuras"]:
                desenhadas = [c["legenda"] for c in f["camadas"]]
                planas = [f"{m['rotulo']}: {m['valor']}" for m in f["medidas"]
                          if m["origem"] == mapas.ORIGEM_PLANO]
                faltas = f["faltas"]
                texto.append(
                    f"  Caso {ordem}, {f['titulo']}: {len(desenhadas)} camada(s)"
                    + (f"; {'; '.join(planas)}" if planas else "")
                    + (f"; falta: {'; '.join(faltas)}" if faltas else "")
                )
    return texto


def mensagens_rco(caso, quadros) -> list[str]:
    """
    As mensagens do RCO da operacao, da mais antiga para a mais nova, com
    o CAR e a gleba utilizada de cada uma.

    A inclusao traz o CAR e a gleba da contratacao. Se a agencia alterou a
    operacao depois da defesa, o CAR novo aparece nas alteracoes, e o
    PRT_BEM (estado atual) passa a trazer o novo: foi o caso 6.
    """
    msg = _linhas(quadros, "prova_msg", "OPR_TXT", digitos(caso["NR_UNCO_OPR"]))
    if msg.empty:
        return []

    msg = msg.assign(_COD=msg["CD_MSG"].astype(str).str.strip())
    msg = msg.drop_duplicates("_COD").sort_values("_COD")

    # CAR por mensagem: pela coluna do proprietario que casa com o numero
    # da mensagem, qualquer que seja o nome dela.
    car_da: dict[str, list[str]] = {}
    prt = proprietario_do_caso(caso, quadros)
    chave = coluna_da_mensagem(prt, msg["_COD"])
    if chave and "NR_CAR" in prt.columns:
        por_digito = {digitos(c): c for c in msg["_COD"]}
        for valor_chave, valor in zip(prt[chave], prt["NR_CAR"]):
            cod = por_digito.get(digitos(valor_chave))
            car = normalizar_car(valor)
            if cod and car and car not in car_da.setdefault(cod, []):
                car_da[cod].append(car)

    gleba_da: dict[str, list[str]] = {}
    rco = quadros.get("prova_rco", pd.DataFrame())
    if len(rco) and "CD_MSG" in rco.columns:
        do_caso = rco[rco["OPR_TXT"].map(digitos) == digitos(caso["NR_UNCO_OPR"])]
        for cod, utzo in zip(do_caso["CD_MSG"].astype(str).str.strip(), do_caso["UTZO_TXT"]):
            gleba = digitos(utzo)
            if gleba and gleba not in gleba_da.setdefault(cod, []):
                gleba_da[cod].append(gleba)

    estados = estados_da_mensagem(quadros)
    texto = [f"Mensagens do RCO: {len(msg)}, da mais antiga para a mais nova"]

    for _, linha in msg.iterrows():
        cod = linha["_COD"]
        tipo = str(linha.get("CD_TIP_MSG", "") or "").strip()
        inclusao = str(linha.get("IN_MSG_INCL", "") or "").strip().upper() == "S"
        rotulo = ", ".join(p for p in ("inclusão" if inclusao else "", tipo) if p) or "sem tipo"
        estado = linha.get("CD_EST_MSG")
        tem_estado = isinstance(estado, (int, float)) and not pd.isna(estado)
        texto_estado = estados.get(int(estado), "") if tem_estado else ""
        partes = [
            f"Mensagem {cod} ({_quando_da_mensagem(cod) or 'sem data no número'})",
            rotulo,
            (f"estado {estado:g}" + (f" ({texto_estado})" if texto_estado else ""))
            if tem_estado else "",
        ]
        if car_da.get(cod):
            partes.append("CAR " + "; ".join(_qual_car(c, caso) for c in car_da[cod]))
        if gleba_da.get(cod):
            partes.append("gleba utilizada " + ", ".join(gleba_da[cod]))
        texto.append("  " + ", ".join(p for p in partes if p))

    if not car_da:
        if len(prt) and "NR_CAR" in prt.columns:
            cars = sorted({c for c in prt["NR_CAR"].map(normalizar_car) if c})
            texto.append(
                "CAR por mensagem: nenhuma coluna do proprietário casa com o número "
                "da mensagem; CARs dela: "
                + ("; ".join(_qual_car(c, caso) for c in cars) or "nenhum")
            )
        else:
            texto.append("CAR por mensagem: NÃO VEIO")
        return texto

    # A inclusao e a primeira com CAR, se o indicador faltar.
    incluidas = msg[msg.get("IN_MSG_INCL", pd.Series("", index=msg.index))
                    .astype(str).str.strip().str.upper() == "S"]["_COD"].tolist()
    com_car = [c for c in msg["_COD"] if car_da.get(c)]
    primeira = next((c for c in incluidas if car_da.get(c)), com_car[0] if com_car else "")
    ultima = com_car[-1] if com_car else ""

    if primeira:
        texto.append(f"CAR na inclusão: {'; '.join(_qual_car(c, caso) for c in car_da[primeira])}")
    if ultima and ultima != primeira:
        texto.append(
            f"CAR na última mensagem: {'; '.join(_qual_car(c, caso) for c in car_da[ultima])}"
        )

    return texto


# Tabelas cujas colunas a etapa 13 lista (0.6.4 a 0.6.6), e o que procurar nelas.
TABELAS_DA_IDENTIFICACAO = (
    ("DB2RCO", "CDL_RRL"), ("DB2RCO", "OPR_NO_BC"), ("DB2COP", "DSCL_OPR"),
    ("DB2OPR", "CTR_OPR"), ("DB2COP", "TCOP100"),
    ("DB2MST", "TAB_DEPE_CFMD_BCRO"), ("DB2MST", "PTAT"),
    # 0.6.6: copias da tabela de dependencias nos schemas que a chave le;
    # 0.6.7: a TAB_DEPENDENCIA do MCI, achada pelo analista
    ("DB2MCI", "TAB_DEPENDENCIA"), ("DB2COP", "TB_DEPENDENCIA"), ("DB2MCO", "TB_DEPENDENCIA___B"),
    ("DB2MCI", "DEPENDENCIA"), ("DB2RCO", "DEPE"),
)
# Listadas por inteiro: a 0.6.6 escolhe a coluna do prefixo e a do nome pelo
# catalogo, e se errar, a lista mostra qual era a certa.
INTEIRAS = ("DSCL_OPR", "PTAT", "TAB_DEPENDENCIA", "TB_DEPENDENCIA", "TB_DEPENDENCIA___B", "DEPENDENCIA", "DEPE")
COLUNA_DE_IDENTIFICACAO = re.compile(r"PRF|DEPE|_AG\b|_AG_|SIS|NR_OPR|EST|TIP|UNCO")
COLUNA_DE_NOME = re.compile(r"PRF|PREF|^NM|^NOM")


def _prefixos_da_linha(quadro, operacao) -> list[str]:
    """'CD_PRF_ATU_CDU 2009' de cada coluna de prefixo com valor. Prefixo não é dado de cliente."""
    if quadro is None or not len(quadro) or "OPR_TXT" not in quadro.columns:
        return []
    linhas = quadro[quadro["OPR_TXT"].map(digitos) == operacao]
    if not len(linhas):
        return []
    linha = linhas.iloc[0]
    return [f"{c} {digitos(linha[c])}" for c in linhas.columns
            if str(c).upper().startswith(("CD_PRF", "PRF_")) and digitos(linha[c])]


def diagnostico_identificacao(casos, quadros) -> list[str]:
    """
    De onde vem a operacao (COP/XER), o prefixo e o nome da dependencia.
    So nomes de coluna, prefixo e nome da agencia: nada do cliente. O
    numero da operacao sai mascarado, como todo numero longo.
    """
    texto = ["", "IDENTIFICAÇÃO (etapa 13)"]
    cat = quadros.get("prova_cat_ident")
    if cat is None or not len(cat):
        texto.append("  o catálogo não veio")
    else:
        cat = cat.copy()
        cat.columns = [str(c).upper() for c in cat.columns]
        for dono, tabela in TABELAS_DA_IDENTIFICACAO:
            nomes = [str(n).strip() for n in cat[(cat["TBCREATOR"].astype(str).str.strip() == dono)
                                                 & (cat["TBNAME"].astype(str).str.strip() == tabela)]["NAME"]]
            if not nomes:
                texto.append(f"  {dono}.{tabela}: não está no catálogo")
                continue
            if tabela in INTEIRAS and len(nomes) <= 40:
                mostrar = nomes
            elif tabela in INTEIRAS:  # copia larga da base do MST: prefixo e nome bastam
                mostrar = [n for n in nomes if COLUNA_DE_NOME.search(n)]
            else:
                mostrar = [n for n in nomes if COLUNA_DE_IDENTIFICACAO.search(n)]
            texto.append(f"  {dono}.{tabela} ({len(nomes)} colunas): {', '.join(mostrar) or 'nenhuma de prefixo ou sistema'}")

    depe = quadros.get("prova_depe")
    if depe is not None and len(depe):
        por_origem = depe.groupby(depe["ORIGEM"].astype(str).str.strip()).size()
        texto.append("  nomes de dependência: " + ", ".join(f"{o} {n} linhas" for o, n in por_origem.items()))
        nomes = {}
        for _, linha in depe.iterrows():
            uf = str(linha.get("UF", "") or "").strip().upper()
            uf = f" – {uf}" if len(uf) == 2 and uf.isalpha() else ""
            nomes.setdefault(digitos(linha["PRF"]), []).append(envio.nome_proprio(str(linha["NM_DEPE"])) + uf)
        texto += [f"    {prf}: {' | '.join(dict.fromkeys(n))}" for prf, n in sorted(nomes.items(), key=lambda x: int(x[0] or 0))]
    else:
        texto.append("  nomes de dependência: não vieram")

    for ordem, caso in enumerate(casos, start=1):
        operacao = digitos(caso["NR_UNCO_OPR"])
        cdl = quadros.get("prova_cdl_tudo")
        sistema = ""
        if cdl is not None and len(cdl) and "SG_SIS_CDU_CDL" in cdl.columns:
            linhas = cdl[cdl["OPR_TXT"].map(digitos) == operacao]
            sistema = str(linhas.iloc[0]["SG_SIS_CDU_CDL"]).strip() if len(linhas) else ""
        texto.append(f"  caso {ordem}: sistema condutor {sistema or 'não veio'}")
        texto.append(f"    prefixos na cédula: {', '.join(_prefixos_da_linha(cdl, operacao)) or 'nenhum'}")
        texto.append(f"    prefixos no contrato: {', '.join(_prefixos_da_linha(quadros.get('prova_ctr'), operacao)) or 'nenhum'}")
        try:
            montado = envio.montar_caso(
                caso["NR_UNCO_OPR"], quadros, modelo="prova_gleba", versao="",
                executada_em=pd.Timestamp.now().to_pydatetime(),
            )
        except envio.SemDados:
            texto.append("    sem cédula, o caso não monta")
            continue
        for nome in ("operacao", "dependencia"):
            c = montado.campos.get(nome)
            if c is None or c.valor is None:
                texto.append(f"    no caso, {nome}: não veio")
            else:
                coluna = ".".join(x for x in (c.fonte.tabela, c.fonte.coluna) if x)
                nota = f"; {c.fonte.observacao}" if c.fonte.observacao else ""
                texto.append(f"    no caso, {nome}: {c.valor} ({coluna}{nota})")
    return texto


TABELAS_DA_PROPOSTA = ("TCOP183", "TCOP100", "TCOP406P", "OPR_VCLD", "VRC_OPR_ITEM_PPTO")
TABELAS_DA_PROPOSTA_INTEIRAS = ("TCOP183", "TCOP100")
COLUNA_DE_CHAVE = re.compile(r"PROP|PRPT|OPER|OPR|UNCO|UNIC|CTR|SIS|SGL")
# codigos curtos que dizem em que fase a proposta esta: nada do cliente
COLUNA_DE_FASE = re.compile(r"^(COD_SITU|CD_SITU|COD_EST|CD_EST|SGL_SIST|SG_SIS|COD_TIPO_OPER|CD_TIP_OPR)")


def _milhar(valor) -> str:
    try:
        return f"{int(valor):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "?"


def _dia(valor) -> str:
    """Data em dd/mm/aaaa, venha como data, numero do SAS ou texto."""
    if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
        return "sem data"
    if isinstance(valor, (int, float)):
        base = pd.Timestamp("1960-01-01")
        valor = float(valor)
        valor = base + pd.to_timedelta(valor, unit="D" if abs(valor) < 200_000 else "s")
    if isinstance(valor, str):
        so = re.sub(r"\D", "", valor)
        if len(so) == 8:
            return f"{so[6:8]}/{so[4:6]}/{so[:4]}" if so[:2] in ("19", "20") else f"{so[:2]}/{so[2:4]}/{so[4:]}"
        return valor.strip()[:10]
    try:
        return pd.Timestamp(valor).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return "?"


def _chaves_do_caso(caso, quadros) -> dict[str, tuple[str, str]]:
    """Proposta e operacao conhecidas do caso, com a coluna de onde vieram."""
    unico = digitos(caso["NR_UNCO_OPR"])
    chaves = {"unico": (unico, "lista da prova")}
    base = _linhas(quadros, "prova_base", "NR_UNCO_OPR", unico)
    if len(base):
        linha = base.iloc[0]
        if digitos(linha.get("NRO_PROP")):
            chaves["proposta"] = (digitos(linha.get("NRO_PROP")), "TCOP183_TXT.NRO_PROP")
        if digitos(linha.get("NRO_OPER")):
            chaves["operacao"] = (digitos(linha.get("NRO_OPER")), "TCOP183_TXT.NRO_OPER")
    dscl = quadros.get("prova_dscl")
    cedulas = _cedulas_do_caso(caso, quadros)
    if dscl is not None and len(dscl) and "CDL_TXT" in dscl.columns:
        linhas = dscl[dscl["CDL_TXT"].map(digitos).isin(cedulas)]
        if len(linhas):
            linha = linhas.iloc[0]
            if "proposta" not in chaves and digitos(linha.get("NR_PRPT")):
                chaves["proposta"] = (digitos(linha.get("NR_PRPT")), "DSCL_OPR.NR_PRPT")
            if digitos(linha.get("NR_OPR")):
                chaves["operacao"] = (digitos(linha.get("NR_OPR")), "DSCL_OPR.NR_OPR")
    return chaves


def _o_que_bate(quadro, chaves) -> list[str]:
    """Para as linhas achadas: em que colunas aparece cada numero do caso."""
    if quadro is None or not len(quadro):
        return []
    texto = []
    for por, linhas in quadro.groupby(quadro["ACHADA_POR"].astype(str).str.strip()):
        valor = {"PROPOSTA": "proposta", "OPERACAO": "operacao", "UNICO": "unico"}.get(por)
        if valor not in chaves:
            continue
        coluna = str(linhas["CHAVE_COL"].iloc[0]).strip()
        achadas = linhas[linhas[coluna].map(digitos) == chaves[valor][0]] if coluna in linhas.columns else linhas.iloc[0:0]
        linha = f"pela {coluna} ({valor}): {len(achadas)} linha(s)"
        if len(achadas):
            onde = []
            for nome, (numero, _) in chaves.items():
                cols = [c for c in achadas.columns if c not in ("ACHADA_POR", "CHAVE_COL")
                        and achadas[c].map(digitos).eq(numero).any()]
                onde.append(f"{nome} em {', '.join(cols) or 'nenhuma'}")
            fase = []
            for c in achadas.columns:
                if COLUNA_DE_FASE.match(str(c)):
                    v = str(achadas[c].iloc[0]).strip()
                    if v and v.lower() != "nan" and len(v) <= 8:
                        fase.append(f"{c}={v.removesuffix('.0')}")
            linha += "; " + "; ".join(onde)
            if fase:
                linha += "; " + ", ".join(fase)
        texto.append(linha)
    return texto


def diagnostico_proposta(casos, quadros) -> list[str]:
    """
    Como achar a operacao sem o numero unico, que so existe depois da
    formalizacao: pela proposta (TCOP183) e pela operacao (TCOP100). So
    nomes de coluna, contagens e codigos de situacao.
    """
    texto = ["", "PROPOSTA E OPERAÇÃO (etapa 14)"]
    cat = quadros.get("prova_cat_prop")
    if cat is None or not len(cat):
        texto.append("  o catálogo não veio")
    else:
        cat = cat.copy()
        cat.columns = [str(c).upper() for c in cat.columns]
        for tabela in TABELAS_DA_PROPOSTA:
            nomes = [str(n).strip() for n in cat[cat["TBNAME"].astype(str).str.strip() == tabela]["NAME"]]
            if not nomes:
                texto.append(f"  DB2COP.{tabela}: não está no catálogo")
                continue
            mostrar = nomes if tabela in TABELAS_DA_PROPOSTA_INTEIRAS or len(nomes) <= 40 else [
                n for n in nomes if COLUNA_DE_CHAVE.search(n)]
            texto.append(f"  DB2COP.{tabela} ({len(nomes)} colunas): {', '.join(mostrar)}")

    contagem = quadros.get("prova_prop_sem_unico")
    if contagem is not None and len(contagem):
        linha = contagem.iloc[0]
        linha.index = [str(c).upper() for c in linha.index]
        texto.append(
            f"  RESULTS.TCOP183_TXT: {_milhar(linha.get('TOTAL'))} linhas, "
            f"{_milhar(linha.get('SEM_UNICO'))} sem número único; "
            f"última proposta {_dia(linha.get('ULTIMA_PROP'))}, "
            f"última sem número único {_dia(linha.get('ULTIMA_SEM_UNICO'))}"
        )
    else:
        texto.append("  RESULTS.TCOP183_TXT: a contagem não veio")

    for ordem, caso in enumerate(casos, start=1):
        chaves = _chaves_do_caso(caso, quadros)
        conhecidas = ", ".join(f"{n} {v} ({o})" for n, (v, o) in chaves.items() if n != "unico")
        texto.append(f"  caso {ordem}: {conhecidas or 'sem proposta nem operação conhecidas'}")
        for rotulo, nome in (("TCOP183", "prova_prop_183"), ("TCOP100", "prova_opr_100")):
            achado = _o_que_bate(quadros.get(nome), chaves)
            if not achado:
                texto.append(f"    {rotulo}: nada achado")
            texto += [f"    {rotulo} {linha}" for linha in achado]
    return texto


def montar_relatorio(casos, quadros, etapas, colunas) -> str:
    texto = ["PROVA DA ETAPA 0: OPERAÇÃO, GLEBA E CAR", "", "ETAPAS"]

    for etapa, situacao, linhas, detalhe in etapas:
        texto.append(f"  {etapa:14} {situacao:7} {linhas}")
        if detalhe:
            texto.append(f"                 {detalhe}")

    catalogo_car = quadros.get("prova_cat_car")
    if catalogo_car is not None and len(catalogo_car):
        ligadas = colunas_de_car(catalogo_car)
        texto += ["", f"COLUNAS DE CAR NO DB2 ({len(catalogo_car)} com CAR no nome)"]
        for (dono, tabela, chave), nomes in ligadas.items():
            texto.append(f"  {dono}.{tabela}: {', '.join(nomes)} (pela {chave})")
        if not ligadas:
            texto.append("  nenhuma com código de CAR e chave da operação ou da cédula")
        soltas = colunas_de_car_sem_chave(catalogo_car)
        if soltas:
            # O dicionario do RCO aponta o PROPRIETARIO DO IMOVEL DO
            # EMPREENDIMENTO, que parece ir pela Referencia Bacen: a coluna
            # nao e lida aqui, mas precisa aparecer.
            texto.append("  sem a chave da operação ou da cédula (não lidas):")
            texto += [f"    {dono}.{tabela}: {', '.join(nomes)}" for (dono, tabela), nomes in soltas.items()]

    texto += diagnostico_proprietario(casos, quadros)

    estados = estados_da_mensagem(quadros)
    if estados:
        origem = "DB2RCO.TIP_EST_MSG" if "prova_tip_est" in quadros else "dicionário do RCO"
        texto += ["", f"ESTADOS DA MENSAGEM ({origem})"]
        texto += [f"  {codigo}: {descricao}" for codigo, descricao in sorted(estados.items())]

    texto += diagnostico_geometria(casos, quadros)
    texto += diagnostico_identificacao(casos, quadros)
    texto += diagnostico_proposta(casos, quadros)

    for ordem, caso in enumerate(casos, start=1):
        texto += ["", f"CASO {ordem} (final {caso['NR_UNCO_OPR'][-4:]})"]
        texto += [f"  {linha}" for linha in comparar(caso, quadros)]

    if colunas:
        texto += ["", "COLUNAS DAS TABELAS DOS PRÓXIMOS BLOCOS"]
        texto += [f"  {tabela}: {lista}" for tabela, lista in colunas]

    return mascarar("\n".join(texto)) + "\n"


# ============================================================
# EXECUCAO
# ============================================================

SCHEMAS_DB2 = ("DB2RCO", "DB2COP", "DB2GST", "DB2OPR")
CHAVES_DA_OPERACAO = ("NR_UNCO_OPR", "NR_UNCO_CTR_OPR", "NR_CAD_CDL_RRL")
MAX_TABELAS_CAR = 20


def colunas_de_car(catalogo_car: pd.DataFrame) -> dict[tuple[str, str, str], list[str]]:
    """
    Das colunas com CAR no nome, as que podem guardar o codigo (texto de
    40 posicoes ou mais) em tabelas ligadas a operacao ou a cedula.
    """
    ligadas: dict[tuple[str, str, str], list[str]] = {}

    for _, linha in catalogo_car.iterrows():
        nome = str(linha["NAME"]).strip().upper()
        chave = str(linha.get("CHAVE", "") or "").strip().upper()
        dono = str(linha["TBCREATOR"]).strip().upper()
        tipo = str(linha["COLTYPE"]).strip().upper()
        tamanho = pd.to_numeric(linha["LENGTH"], errors="coerce")

        if not re.search(r"(^|_)CAR(_|$)", nome) or chave not in CHAVES_DA_OPERACAO:
            continue
        if dono not in SCHEMAS_DB2 or "CHAR" not in tipo or not tamanho >= 40:
            continue

        ligadas.setdefault((dono, str(linha["TBNAME"]).strip().upper(), chave), []).append(nome)

    return dict(list(ligadas.items())[:MAX_TABELAS_CAR])


def colunas_de_car_sem_chave(catalogo_car: pd.DataFrame) -> dict[tuple[str, str], list[str]]:
    """As colunas que caberiam um codigo de CAR, em tabelas sem aquelas chaves."""
    soltas: dict[tuple[str, str], list[str]] = {}

    for _, linha in catalogo_car.iterrows():
        nome = str(linha["NAME"]).strip().upper()
        chave = str(linha.get("CHAVE", "") or "").strip().upper()
        dono = str(linha["TBCREATOR"]).strip().upper()
        tamanho = pd.to_numeric(linha["LENGTH"], errors="coerce")

        if not re.search(r"(^|_)CAR(_|$)", nome) or chave in CHAVES_DA_OPERACAO:
            continue
        if dono not in SCHEMAS_DB2 or "CHAR" not in str(linha["COLTYPE"]).upper() or not tamanho >= 40:
            continue

        soltas.setdefault((dono, str(linha["TBNAME"]).strip().upper()), []).append(nome)

    return dict(list(soltas.items())[:MAX_TABELAS_CAR])


def ler_car_na_base(sas, quadros, casos) -> tuple[pd.DataFrame, list]:
    """
    Le, para as operacoes da prova, as colunas que colunas_de_car achou.
    Devolve uma linha por valor (OPR, ORIGEM, VALOR) e as falhas.
    """
    catalogo_car = quadros.get("prova_cat_car")
    vazio = pd.DataFrame(columns=["OPR", "ORIGEM", "VALOR"])

    if catalogo_car is None or catalogo_car.empty:
        return vazio, []

    operacoes = sorted({digitos(c["NR_UNCO_OPR"]) for c in casos} - {""})
    cdl = quadros.get("prova_cdl", pd.DataFrame())
    da_cedula = (
        {digitos(c): digitos(o) for c, o in zip(cdl["CDL_TXT"], cdl["OPR_TXT"])}
        if len(cdl) else {}
    )
    resultado, falhas = [], []

    for (dono, tabela, chave), nomes in colunas_de_car(catalogo_car).items():
        valores = sorted(da_cedula) if chave == "NR_CAD_CDL_RRL" else operacoes
        if not valores:
            continue

        alvo = f"{dono}.{tabela}"
        cols = ", ".join(validar_nome(n, "coluna") for n in nomes)
        codigo = f"""
        proc sql;
            connect using {validar_nome(dono, "libref")};
            create table work.prova_cb as
            select * from connection to {dono} (
                select DIGITS({validar_nome(chave, "coluna")}) as CHAVE_TXT, {cols}
                  from {dono}.{validar_nome(tabela, "tabela")}
                 where {chave} in ({", ".join(valores)})
                 with ur
            );
            disconnect from {dono};
        quit;
        """
        print(f"  {alvo}", flush=True)

        try:
            log = sas.submit(codigo, results="TEXT").get("LOG", "")
            if "ERROR:" in log.upper():
                falhas.append((f"car {tabela}"[:14], "FALHOU", "", executor._erro_do_log(log)))
                continue
            lidos = sas.sasdata2dataframe(table="prova_cb", libref="WORK")
        except Exception as erro:
            falhas.append((f"car {tabela}"[:14], "FALHOU", "", f"{type(erro).__name__}"))
            continue

        if lidos is None or lidos.empty:
            continue

        lidos.columns = [str(c).upper() for c in lidos.columns]
        for _, linha in lidos.iterrows():
            chave_txt = digitos(linha["CHAVE_TXT"])
            opr = da_cedula.get(chave_txt, "") if chave == "NR_CAD_CDL_RRL" else chave_txt
            for nome in nomes:
                valor = str(linha.get(nome, "") or "").strip()
                if valor and valor.lower() != "nan":
                    resultado.append((opr, f"{alvo}.{nome}", valor))

    return pd.DataFrame(resultado, columns=["OPR", "ORIGEM", "VALOR"]), falhas


def duracao(segundos: float) -> str:
    """12 s, 3 min 05 s, 1 h 02 min."""
    segundos = int(round(segundos))
    if segundos < 60:
        return f"{segundos} s"
    minutos, segundos = divmod(segundos, 60)
    if minutos < 60:
        return f"{minutos} min {segundos:02d} s"
    horas, minutos = divmod(minutos, 60)
    return f"{horas} h {minutos:02d} min"


def rodar_etapas(sas, modelo) -> tuple[list, dict[str, pd.DataFrame]]:
    """Roda todas as etapas, mesmo depois de um erro, e colhe as saidas."""
    etapas = []

    for etapa in mod.ordenar(modelo.etapas):
        print(f"  {etapa.id}...", flush=True)
        codigo = modelo.sas_da_etapa(etapa)
        executor.verificar_programa(codigo, etapa.id)

        comeco = time.monotonic()
        try:
            log = sas.submit(codigo, results="TEXT").get("LOG", "")
        except Exception as erro:
            etapas.append((etapa.id, "FALHOU", duracao(time.monotonic() - comeco),
                           f"{type(erro).__name__}: {erro}"[:300]))
            continue

        falhou = "ERROR:" in log.upper()
        etapas.append((
            etapa.id,
            "FALHOU" if falhou else "ok",
            duracao(time.monotonic() - comeco),
            executor._erro_do_log(log) if falhou else "",
        ))

    quadros = {}

    for saida in modelo.saidas:
        linhas = executor._contar(sas, saida.dataset)

        if linhas is None:
            etapas.append((saida.dataset, "-", "não foi produzida", ""))
            continue

        comeco = time.monotonic()
        if 0 < linhas <= modelo.max_registros:
            quadros[saida.dataset] = sas.sasdata2dataframe(
                table=saida.dataset, libref="WORK"
            )
        lido = time.monotonic() - comeco
        etapas.append((
            saida.dataset, "-",
            f"{linhas} linhas" + (f", lidas em {duracao(lido)}" if lido >= 1 else ""), "",
        ))

    return etapas, quadros


def ler_colunas(sas) -> list[tuple[str, str]]:
    """Nome e tipo das colunas, uma tabela por vez. Nenhuma linha de dado."""
    resultado = []

    for lib, tabela in TABELAS:
        print(f"  {lib}.{tabela}", flush=True)
        codigo = (
            f"proc contents data={lib}.{tabela} out=work.prova_ct noprint; run;"
        )

        try:
            log = sas.submit(codigo, results="TEXT").get("LOG", "")
            if "ERROR:" in log.upper():
                lista = f"SEM ACESSO. {executor._erro_do_log(log)}"
            else:
                bruto = sas.sasdata2dataframe(table="prova_ct", libref="WORK")
                bruto = bruto.sort_values("VARNUM")
                lista = ", ".join(
                    f"{n} {'num' if int(t) == 1 else f'char({int(c)})'}"
                    for n, t, c in zip(bruto["NAME"], bruto["TYPE"], bruto["LENGTH"])
                )
        except Exception as erro:
            lista = f"FALHOU. {type(erro).__name__}"

        resultado.append((f"{lib}.{tabela}", lista))

    return resultado


def _credenciais_oracle() -> dict[str, str]:
    """As salvas em Configuracoes; sem senha salva, pergunta."""
    conexoes = {
        k: v for k, v in configuracoes.carregar().conexoes.items()
        if k.startswith("oracle_")
    }

    if not conexoes.get("oracle_password"):
        conexoes["oracle_password"] = getpass.getpass(
            "Senha do Oracle SIGRO (Enter para pular as etapas 4 a 6): "
        )

    return conexoes


def main() -> int:
    parser = argparse.ArgumentParser(description="Prova operacao, gleba e CAR")
    parser.add_argument("--servidor", default="ANL08")
    parser.add_argument("--gabarito", type=Path, default=GABARITO)
    parser.add_argument("--guardar", action="store_true",
                        help="grava os quadros em saidas/, com numeros completos")
    parser.add_argument("--colunas", action="store_true",
                        help="lista tambem as colunas das tabelas dos proximos blocos")
    parser.add_argument("--car-na-base", action="store_true",
                        help="le as colunas de CAR achadas no catalogo (lento; a etapa 11 ja traz a PRT_BEM)")
    parser.add_argument("--qr", action="store_true",
                        help="mostra o relatorio em QR code, para ler com o celular")
    args = parser.parse_args()

    try:
        casos = ler_gabarito(args.gabarito)
    except (OSError, ValueError) as erro:
        print(f"Gabarito: {erro}")
        return 1

    modelo = mod.carregar(MODELO)
    preparado = parametros.validar(modelo, {
        "operacoes": [c["NR_UNCO_OPR"] for c in casos],
        "glebas": [
            digitos(c[k]) for c in casos
            for k in ("GLEBA_UTILIZADA", "GLEBA_INFORMADA") if digitos(c[k])
        ],
        "cars": [c[k] for c in casos for k in ("CAR", "CAR_NOVO") if c[k]],
        "pares_car": [f"{c['CAR']}>{c['CAR_NOVO']}" for c in casos if c["CAR_NOVO"]],
    })
    print(f"{len(casos)} casos no gabarito.")

    usuario = input("Usuario SAS/OMR: ").strip()
    senha = getpass.getpass("Senha SAS/OMR: ")

    if not usuario or not senha:
        print("Usuario e senha sao obrigatorios.")
        return 1

    oracle = _credenciais_oracle()

    import saspy

    comeco_total = time.monotonic()
    print("\nConectando...")

    try:
        sas = saspy.SASsession(
            cfgname=args.servidor, cfgfile=str(CONFIG),
            omruser=usuario, omrpw=senha, prompt=False,
        )
    except Exception as erro:
        print(f"\nFALHA AO ABRIR A SESSAO\n{type(erro).__name__}: {erro}")
        return 1

    try:
        print("\nLibraries")
        preambulo, todas = libnames.ler_programa()
        sas.submit(preambulo, results="TEXT")
        precisa = [t for t in todas if t[0] in LIBRARIES]
        etapas = []

        for libref, engine, comando in precisa + libnames.montar_opcionais(oracle):
            r = libnames.atribuir_uma(sas, libref, engine, comando)
            print(f"  [{'OK' if r.atribuida else 'FALHOU'}] {libref}")
            if not r.atribuida:
                etapas.append((libref, "FALHOU", "library não atribuída", r.detalhe))

        parametros.materializar(sas, preparado)

        print("\nEtapas")
        feitas, quadros = rodar_etapas(sas, modelo)
        etapas += feitas

        if args.car_na_base:
            print("\nCAR gravado na base")
            comeco = time.monotonic()
            gravados, falhas = ler_car_na_base(sas, quadros, casos)
            etapas += falhas
            etapas.append(("car_na_base", "ok", duracao(time.monotonic() - comeco), ""))
            if len(gravados):
                quadros["prova_car_base"] = gravados

        colunas = []
        if args.colunas:
            print("\nColunas")
            colunas = ler_colunas(sas)
    finally:
        try:
            sas.endsas()
        except Exception:
            pass

    SAIDAS.mkdir(exist_ok=True)

    if args.guardar:
        for nome, quadro in quadros.items():
            quadro.to_csv(SAIDAS / f"{nome}.csv", index=False, sep=";",
                          encoding="utf-8-sig")
        print("\nOs CSVs em saidas/ têm números completos. Não os tire desta máquina.")

    etapas.append(("total", "-", duracao(time.monotonic() - comeco_total), ""))
    relatorio = montar_relatorio(casos, quadros, etapas, colunas)
    destino = SAIDAS / "prova_gleba.txt"
    destino.write_text(relatorio, encoding="utf-8-sig")

    print("\n" + relatorio)
    print(f"Relatório em {destino}")

    if args.qr:
        from diagnostico import qr

        pagina = qr.gerar(relatorio, "prova_gleba")
        if pagina:
            print(f"QR code em {pagina}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
