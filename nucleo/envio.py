"""
Monta o caso (contrato/caso.py) a partir das saidas de uma captura.

Por ora a captura e a prova da etapa 0 (modelos/prova_gleba), com os nomes
de dataset dela. Quando houver a captura definitiva do modelo "gleba fora
do CAR", muda so o mapa FONTES.

Decisoes da etapa 0 que moram aqui:
- data do parecer = emissao da cedula (CDL_RRL.DT_EMS);
- CAR da contratacao = o da mensagem de INCLUSAO (PRT_BEM_RLCD_MSG, pelo
  CD_MSG), e nao PRT_BEM, que guarda o estado atual;
- desclassificacao = DSCL_OPR.DT_DSCL_OPR, sem ajuste de dia (PLANO.md);
- o CAR novo vem da defesa: campo manual.
"""

from __future__ import annotations

import re
from datetime import datetime

import pandas as pd

from contrato import caso as ct
from nucleo import dominios, geo

MODELO_ANALISE = "reversao_gleba_fora_car"

# Dataset de cada parte, na captura de hoje.
FONTES = {
    "cedula": "prova_cdl",
    "rota": "prova_rco",
    "desclassificacao": "prova_dscl",
    "utilizacoes": "prova_utzo",
    "historico": "prova_utzo_hst",
    "car_versoes": "prova_car",
    "sobreposicao": "prova_sobrep",
    "mensagens": "prova_msg",
    "proprietario": ("prova_prt_cod", "prova_prt_msg", "prova_prt_car"),
    "estados": "prova_tip_est",
    "car_hoje": "prova_prt_bem",
    "geometrias": "prova_geo",
    # identificacao (prova 0.6.4)
    "base": "prova_base",
    "opr_bc": "prova_opr_bc",
    "com_prefixo": ("prova_cdl_tudo", "prova_opr_bc_tudo", "prova_ctr"),
    "dependencias": "prova_depe",
}

# A coluna do prefixo da dependencia, na ordem de preferencia. Fora destas,
# vale a primeira CD_PRF... que vier, dita na fonte.
# 0.6.4: CDL_RRL.CD_PRF_ATU_CDU (atual) e CD_PRF_OGNL_CDU (original).
COLUNAS_DO_PREFIXO = ("CD_PRF_ATU_CDU", "CD_PRF_DEPE_CDU", "CD_PRF_DEPE", "CD_PRF_OGNL_CDU")

# Dominio de MSG.CD_EST_MSG como esta em DB2RCO.TIP_EST_MSG (prova 0.5.3,
# 21/12/2026). O dicionario do RCO de 12/05/2026 trazia outra lista (4
# Enviada, 5 Respondida) e esta desatualizado: vale a tabela, que quando
# capturada prevalece sobre esta reserva. O estado 5 e resposta com erro: a
# alteracao nao entrou, como mostram os casos 3 e 4, em que o CAR proposto
# nao ficou na operacao.
ESTADOS_MSG = {
    1: "PENDENTE DE ENVIO - LOTE",
    2: "ENVIADA",
    3: "RESPONDIDA - PENDENTE DE TRATAMENTO",
    4: "RESPONDIDA",
    5: "RESPONDIDA - COM INFORMACAO DE ERRO",
    6: "CONTINGENCIA - PENDENTE DE TRATAMENTO",
    7: "CONTINGENCIA",
    8: "AJUSTE MANUAL - PENDENTE DE TRATAMENTO",
    9: "AJUSTE MANUAL - REALIZADO",
    10: "RESPONDIDA APOS CANCELAMENTO",
    11: "Aguardando retorno do sistema SIG",
    12: "COR0005 - PENDENTE DE ENVIO - LOTE",
}


def com_erro(texto: str) -> bool:
    """O estado diz que o Bacen respondeu com erro."""
    return "ERRO" in (texto or "").upper()


# Sem estes, nao ha caso a montar.
NECESSARIOS = ("prova_cdl", "prova_msg")


class SemDados(ValueError):
    """A captura nao trouxe a operacao."""


# ============================================================
# AUXILIARES
# ============================================================

def digitos(valor) -> str:
    """So os digitos, sem zeros a esquerda."""
    if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return re.sub(r"\D", "", str(valor)).lstrip("0")


def normalizar_car(texto) -> str:
    """UF-1234567-32 caracteres, com hifens. Vazio se nao for um CAR."""
    limpo = re.sub(r"[^A-Z0-9]", "", str(texto or "").upper())
    achado = re.fullmatch(r"([A-Z]{2})(\d{7})([A-F0-9]{32})", limpo)
    return "-".join(achado.groups()) if achado else ""


def _data(valor):
    data = pd.to_datetime(valor, errors="coerce")
    return None if pd.isna(data) else data


def _iso(data) -> str:
    return "" if data is None else f"{data:%Y-%m-%d}"


_MINUSCULAS = {"a", "as", "o", "os", "da", "das", "de", "do", "dos", "e"}


def nome_proprio(texto: str) -> str:
    """'CORRENTINA' -> 'Correntina'; 'SAO JOSE DO RIO PRETO' -> 'Sao Jose do Rio Preto'."""
    palavras = str(texto or "").strip().lower().split()
    return " ".join(
        p if i and p in _MINUSCULAS else p[:1].upper() + p[1:]
        for i, p in enumerate(palavras)
    )


def _quadro(quadros, nome) -> pd.DataFrame:
    quadro = quadros.get(nome)
    if quadro is None or quadro.empty:
        return pd.DataFrame()
    quadro = quadro.copy()
    quadro.columns = [str(c).strip().upper() for c in quadro.columns]
    return quadro


def _da_operacao(quadros, nome, coluna, operacao) -> pd.DataFrame:
    quadro = _quadro(quadros, nome)
    if quadro.empty or coluna not in quadro.columns:
        return pd.DataFrame()
    return quadro[quadro[coluna].map(digitos) == operacao]


def _texto(valor) -> str:
    if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def vigente_em(versoes: pd.DataFrame, data) -> pd.DataFrame:
    """Linhas cuja vigencia cobre a data. Sem fim = ainda vale."""
    if versoes.empty or data is None:
        return versoes.iloc[0:0]
    inicio = pd.to_datetime(versoes["DT_INC_VGC"], errors="coerce").dt.normalize()
    fim = pd.to_datetime(versoes["DT_FIM_VGC"], errors="coerce")
    dia = pd.Timestamp(data).normalize()
    return versoes[(inicio <= dia) & (fim.isna() | (fim > dia))]


def vigente_ou_anterior(versoes: pd.DataFrame, data) -> tuple[pd.DataFrame, bool]:
    """
    A versao vigente na data; se a data cai num intervalo sem versao (o
    caso 4: o CAR tem versoes semanais com buracos), a ultima iniciada antes
    dela. O segundo valor diz se e a vigente de fato.
    """
    vigentes = vigente_em(versoes, data)
    if len(vigentes) or versoes.empty or data is None:
        return vigentes, True
    inicio = pd.to_datetime(versoes["DT_INC_VGC"], errors="coerce").dt.normalize()
    antes = versoes[inicio <= pd.Timestamp(data).normalize()]
    if antes.empty:
        return antes, True
    inicio_antes = pd.to_datetime(antes["DT_INC_VGC"], errors="coerce")
    return antes[inicio_antes == inicio_antes.max()], False


# A coluna TX_EST_CAR do Oracle guarda 8 caracteres (prova 0.6.0): o valor
# chega cortado. So o que se sabe completar entra aqui.
SITUACAO_CORTADA = {"CANCELAD": "Cancelado"}


def situacao_do_car(valor) -> str:
    texto = _texto(valor)
    return SITUACAO_CORTADA.get(texto.upper(), texto)


def _intervalo(linhas: pd.DataFrame) -> str:
    linha = linhas.iloc[0]
    inicio, fim = _data(linha.get("DT_INC_VGC")), _data(linha.get("DT_FIM_VGC"))
    de = f"{inicio:%d/%m/%Y}" if inicio is not None else "?"
    return f"de {de} a {fim:%d/%m/%Y}" if fim is not None else f"de {de}, ainda vigente"


def _quando_da_mensagem(codigo: str) -> str:
    quando = pd.to_datetime(digitos(codigo)[:12], format="%Y%m%d%H%M", errors="coerce")
    return "" if pd.isna(quando) else f"{quando:%Y-%m-%dT%H:%M}"


def estados_da_mensagem(quadros) -> dict[int, str]:
    """
    O dominio DB2RCO.TIP_EST_MSG: codigo do estado -> texto. As colunas sao
    achadas pelo conteudo (codigo inteiro pequeno, texto ao lado), porque
    so o modelo .erwin as descreve, sem os nomes fisicos certos.
    """
    dominio = _quadro(quadros, FONTES["estados"])
    if dominio.empty:
        return dict(ESTADOS_MSG)

    codigo = next(
        (c for c in dominio.columns if c.startswith("CD") and "EST" in c),
        next((c for c in dominio.columns
              if pd.to_numeric(dominio[c], errors="coerce").notna().all()), None),
    )
    texto = next(
        (c for c in dominio.columns if c != codigo and c.startswith(("TX", "NM", "DSC", "DS_"))),
        next((c for c in dominio.columns if c != codigo and dominio[c].dtype == object), None),
    )
    if codigo is None or texto is None:
        return dict(ESTADOS_MSG)

    resultado = dict(ESTADOS_MSG)
    for valor, descricao in zip(pd.to_numeric(dominio[codigo], errors="coerce"), dominio[texto]):
        if not pd.isna(valor):
            resultado[int(valor)] = _texto(descricao)
    return resultado


# ============================================================
# AS PARTES
# ============================================================

class _Montagem:
    def __init__(self, operacao: str, quadros: dict, agora: datetime):
        self.operacao = digitos(operacao)
        self.numero = re.sub(r"\D", "", str(operacao)).zfill(17)
        self.quadros = quadros
        self.agora = agora
        self.hoje = pd.Timestamp(agora).normalize()
        self.capturado_em = agora.isoformat(timespec="seconds")
        self.campos: dict[str, ct.Campo] = {}
        self.avisos: list[str] = []

    def campo(self, nome, valor, sistema, tabela="", coluna="", situacao=None, observacao=""):
        vazio = valor is None or valor == ""
        if situacao is None:
            situacao = "nao_veio" if vazio else "capturado"
        self.campos[nome] = ct.Campo(
            valor=None if vazio and situacao == "nao_veio" else valor,
            fonte=ct.Fonte(sistema, tabela, coluna, observacao),
            situacao=situacao,
            capturado_em=self.capturado_em,
        )

    # ---- cedula ----
    def cedula(self) -> tuple[set[str], object]:
        cdl = _da_operacao(self.quadros, FONTES["cedula"], "OPR_TXT", self.operacao)
        if cdl.empty:
            raise SemDados(f"a captura não trouxe a operação final {self.numero[-4:]}")

        linha = cdl.iloc[0]
        emissao = _data(linha.get("DT_EMS"))
        self.campo("numero_unico", self.numero, "DB2RCO", "CDL_RRL", "NR_UNCO_OPR")
        self.campo("ref_bacen", digitos(linha.get("REF_BC_TXT")), "DB2RCO", "CDL_RRL", "CD_REF_BC")
        self.campo(
            "data_emissao", _iso(emissao), "DB2RCO", "CDL_RRL", "DT_EMS",
            observacao="data de formalização usada no parecer",
        )
        return set(cdl["CDL_TXT"].map(digitos)) - {""}, emissao

    # ---- identificacao: operacao e dependencia ----
    def identificacao(self, cedulas: set[str]) -> None:
        """
        A operacao como o analista a procura no Sisbb: COP basta o numero;
        XER precisa tambem do prefixo da agencia. E a dependencia, prefixo
        e nome, para o topo da analise.

        Prova 0.6.4: o TCOP183 nao traz a operacao em 3 dos 7 casos, e o
        SG_SIS_OGM dele e o sistema de origem da proposta (veio "PNG"), nao
        COP ou XER. O numero vem da desclassificacao (DSCL_OPR.NR_OPR); o
        sistema, do condutor da cedula (CDL_RRL.SG_SIS_CDU_CDL).
        """
        cdl = _da_operacao(self.quadros, FONTES["com_prefixo"][0], "OPR_TXT", self.operacao)
        linha_cdl = cdl.iloc[0] if len(cdl) else {}
        sistema = _texto(linha_cdl.get("SG_SIS_CDU_CDL", "")).upper() if len(cdl) else ""

        numero, fonte = "", ("DB2COP", "DSCL_OPR", "NR_OPR")
        dscl = _quadro(self.quadros, FONTES["desclassificacao"])
        if len(dscl) and {"CDL_TXT", "NR_OPR"} <= set(dscl.columns):
            dscl = dscl[dscl["CDL_TXT"].map(digitos).isin(cedulas)]
            numero = digitos(dscl.iloc[0]["NR_OPR"]) if len(dscl) else ""
        if not numero:
            base = _quadro(self.quadros, FONTES["base"])
            if len(base) and {"NR_UNCO_OPR", "NRO_OPER"} <= set(base.columns):
                base = base[base["NR_UNCO_OPR"].map(digitos) == self.operacao]
                numero = digitos(base.iloc[0]["NRO_OPER"]) if len(base) else ""
                fonte = ("RESULTS", "TCOP183_TXT", "NRO_OPER")

        atual, onde = self._prefixo()
        original = digitos(linha_cdl.get("CD_PRF_OGNL_CDU")) if len(cdl) else ""
        if numero:
            rotulo = f"{sistema} {numero}".strip()
            observacao = "sistema condutor: CDL_RRL.SG_SIS_CDU_CDL" if sistema else "sem o sistema condutor"
            if sistema == "XER":
                if atual:
                    rotulo += f", agência {atual}"
                else:
                    observacao = "o XER só individualiza a operação com o prefixo da agência"
            self.campo("operacao", rotulo, *fonte, observacao=observacao)
        else:
            self.campo("operacao", None, *fonte)

        if atual:
            nome, origem_nome = self._nome_da_dependencia(atual)
            notas = [f"nome em {origem_nome}" if nome else "nome da dependência não veio"]
            if original and original != atual:
                nome_orig, _ = self._nome_da_dependencia(original)
                notas.append(f"na contratação: {original}" + (f" – {nome_orig}" if nome_orig else ""))
            self.campo(
                "dependencia", f"{atual} – {nome}" if nome else atual, *onde,
                observacao="; ".join(notas),
            )
        else:
            self.campo(
                "dependencia", None, "DB2RCO", "CDL_RRL", "CD_PRF_ATU_CDU",
                observacao="a captura não trouxe o prefixo",
            )

    def _prefixo(self) -> tuple[str, tuple[str, str, str]]:
        for nome in FONTES["com_prefixo"]:
            linhas = _da_operacao(self.quadros, nome, "OPR_TXT", self.operacao)
            if linhas.empty:
                continue
            colunas = [c for c in COLUNAS_DO_PREFIXO if c in linhas.columns]
            colunas += sorted(c for c in linhas.columns if c.startswith("CD_PRF") and c not in colunas)
            for coluna in colunas:
                valor = digitos(linhas.iloc[0].get(coluna))
                if valor:
                    sistema, tabela = {
                        "prova_cdl_tudo": ("DB2RCO", "CDL_RRL"),
                        "prova_opr_bc_tudo": ("DB2RCO", "OPR_NO_BC"),
                        "prova_ctr": ("DB2OPR", "CTR_OPR"),
                    }.get(nome, ("", nome))
                    return valor, (sistema, tabela, coluna)
        return "", ("", "", "")

    def _nome_da_dependencia(self, prefixo: str) -> tuple[str, str]:
        depe = _quadro(self.quadros, FONTES["dependencias"])
        if not prefixo or depe.empty or "PRF" not in depe.columns:
            return "", ""
        linhas = depe[depe["PRF"].map(digitos) == prefixo]
        if "ORIGEM" in linhas.columns:
            # as tabelas de dependências antes da de pontos de atendimento
            linhas = linhas.assign(_O=linhas["ORIGEM"].astype(str).str.contains("PTAT")).sort_values("_O", kind="stable")
        achados = []
        for _, linha in linhas.iterrows():
            nome = nome_proprio(_texto(linha.get("NM_DEPE", "")))
            uf = _texto(linha.get("UF", "")).upper()
            if nome and len(uf) == 2 and uf.isalpha():
                nome = f"{nome} – {uf}"
            if nome:
                achados.append((nome, _texto(linha.get("ORIGEM", "")) or "DB2"))
        # TAB_DEPENDENCIA tem, no mesmo prefixo, o nome e o "SAA-<nome>" (posto
        # de atendimento eletrônico): o SAA só vale se não houver outro nome.
        for nome, origem in achados:
            if not nome.lower().startswith("saa-"):
                return nome, origem
        return achados[0] if achados else ("", "")

    # ---- desclassificacao ----
    def desclassificacao(self, cedulas: set[str]) -> None:
        dscl = _quadro(self.quadros, FONTES["desclassificacao"])
        if len(dscl) and "CDL_TXT" in dscl.columns:
            dscl = dscl[dscl["CDL_TXT"].map(digitos).isin(cedulas)]
        linha = dscl.iloc[0] if len(dscl) else {}
        if len(dscl) > 1:
            self.avisos.append(f"{len(dscl)} desclassificações na base; usada a primeira")

        quando = _data(linha.get("DT_DSCL_OPR")) if len(dscl) else None
        for nome, coluna, valor in (
            ("desclassificacao_data", "DT_DSCL_OPR", _iso(quando)),
            ("desclassificacao_motivo", "CD_MTV_DSCL_OPR", _texto(linha.get("CD_MTV_DSCL_OPR", ""))),
            ("desclassificacao_tipo", "CD_TIP_DSCL_OPR", _texto(linha.get("CD_TIP_DSCL_OPR", ""))),
            ("desclassificacao_estado", "CD_EST_DSCL_OPR", _texto(linha.get("CD_EST_DSCL_OPR", ""))),
        ):
            valor, origem = dominios.descrever(nome, valor)
            self.campo(nome, valor, "DB2COP", "DSCL_OPR", coluna, observacao=origem)

        # A IN BCB 758 pede: desclassificacao de supervisao so volta com
        # autorizacao do Banco Central. Nao ha coluna: o analista responde.
        self.campo(
            "desclassificacao_supervisao", None, "analista", situacao="manual",
            observacao="A desclassificação veio de supervisão do Banco Central?",
        )

    # ---- mensagens ----
    def mensagens(self) -> list[ct.Mensagem]:
        msg = _da_operacao(self.quadros, FONTES["mensagens"], "OPR_TXT", self.operacao)
        if msg.empty:
            return []

        codigos = {digitos(c): _texto(c) for c in msg["CD_MSG"]}

        car_da: dict[str, list[str]] = {}
        for nome in FONTES["proprietario"]:
            prt = _quadro(self.quadros, nome)
            if prt.empty or "CD_MSG" not in prt.columns or "NR_CAR" not in prt.columns:
                continue
            for cod, valor in zip(prt["CD_MSG"].map(digitos), prt["NR_CAR"]):
                car = normalizar_car(valor)
                if cod in codigos and car and car not in car_da.setdefault(cod, []):
                    car_da[cod].append(car)

        gleba_da: dict[str, list[str]] = {}
        rota = _da_operacao(self.quadros, FONTES["rota"], "OPR_TXT", self.operacao)
        if len(rota) and "CD_MSG" in rota.columns:
            for cod, utzo in zip(rota["CD_MSG"].map(digitos), rota["UTZO_TXT"]):
                gleba = digitos(utzo)
                if gleba and gleba not in gleba_da.setdefault(cod, []):
                    gleba_da[cod].append(gleba)

        textos = estados_da_mensagem(self.quadros)
        resultado = []
        msg = msg.assign(_COD=msg["CD_MSG"].map(digitos)).drop_duplicates("_COD")
        for _, linha in msg.sort_values("_COD").iterrows():
            cod = linha["_COD"]
            estado = pd.to_numeric(linha.get("CD_EST_MSG"), errors="coerce")
            resultado.append(ct.Mensagem(
                codigo=codigos[cod],
                data_hora=_quando_da_mensagem(cod),
                tipo=_texto(linha.get("CD_TIP_MSG", "")),
                estado=None if pd.isna(estado) else int(estado),
                estado_texto="" if pd.isna(estado) else textos.get(int(estado), ""),
                inclusao=_texto(linha.get("IN_MSG_INCL", "")).upper() == "S",
                cars=car_da.get(cod, []),
                glebas_utilizadas=gleba_da.get(cod, []),
            ))
        return resultado

    def car_e_gleba(self, mensagens: list[ct.Mensagem]) -> tuple[str, str]:
        """CAR da contratacao (inclusao) e o atual (ultima mensagem com CAR)."""
        inclusao = next((m for m in mensagens if m.inclusao), None)
        if inclusao is None and mensagens:
            inclusao = mensagens[0]
            self.avisos.append("nenhuma mensagem marcada como inclusão; usada a mais antiga")

        car_contratacao = inclusao.cars[0] if inclusao and inclusao.cars else ""
        if inclusao and len(inclusao.cars) > 1:
            self.avisos.append(f"a inclusão traz {len(inclusao.cars)} CARs; usado o primeiro")

        self.campo(
            "car_contratacao", car_contratacao, "DB2RCO", "PRT_BEM_RLCD_MSG", "NR_CAR",
            observacao="CAR da mensagem de inclusão",
        )

        # O CAR de hoje e o da operacao (PRT_BEM). Sem ele, o da ultima
        # mensagem que traz CAR, com aviso: uma alteracao respondida pode
        # ter sido recusada (casos 3 e 4 da etapa 0).
        hoje = _da_operacao(self.quadros, FONTES["car_hoje"], "OPR_TXT", self.operacao)
        cars_hoje = (
            list(dict.fromkeys(c for c in hoje["NR_CAR"].map(normalizar_car) if c))
            if len(hoje) and "NR_CAR" in hoje.columns else []
        )
        if cars_hoje:
            car_atual = cars_hoje[0]
            self.campo(
                "car_atual", car_atual, "DB2RCO", "PRT_BEM", "NR_CAR",
                observacao="CAR da operação hoje",
            )
        else:
            com_car = [m for m in mensagens if m.cars]
            car_atual = com_car[-1].cars[-1] if com_car else ""
            self.campo(
                "car_atual", car_atual, "DB2RCO", "PRT_BEM_RLCD_MSG", "NR_CAR",
                observacao="CAR da última mensagem que traz CAR; PRT_BEM não veio",
            )
            if com_car:
                self.avisos.append(
                    "CAR atual tirado da última mensagem, sem PRT_BEM: "
                    "uma alteração respondida pode ter sido recusada"
                )

        if cars_hoje:
            for m in mensagens:
                if m.inclusao or not m.cars or car_atual in m.cars:
                    continue
                quando = m.data_hora[:10]
                quando = f"{quando[8:10]}/{quando[5:7]}/{quando[:4]}" if quando else "sem data"
                estado = f"{m.estado} ({m.estado_texto})" if m.estado_texto else f"{m.estado}"
                desfecho = (
                    "o Bacen respondeu com erro, e a alteração não entrou"
                    if com_erro(m.estado_texto)
                    else "a alteração pode ter sido recusada"
                )
                self.avisos.append(
                    f"a mensagem de {quando} ({m.tipo}, estado {estado}) propõe o CAR "
                    f"{', '.join(m.cars)}, que não está na operação hoje: {desfecho}"
                )

        utilizadas = inclusao.glebas_utilizadas if inclusao else []
        self.campo(
            "gleba_utilizada", ", ".join(utilizadas), "DB2RCO", "LCZC_EPRD_DTNC_MSG",
            observacao="utilizações da mensagem de inclusão",
        )

        rota = _da_operacao(self.quadros, FONTES["rota"], "OPR_TXT", self.operacao)
        informadas = (
            sorted(set(rota["INFD_TXT"].map(digitos)) - {""})
            if len(rota) and "INFD_TXT" in rota.columns else []
        )
        self.campo("gleba_informada", ", ".join(informadas), "DB2RCO", "LCZC_EPRD_DTNC_CDL")

        self.campo(
            "car_novo", None, "analista", situacao="manual",
            observacao="CAR apresentado na defesa do cliente",
        )
        return car_contratacao, car_atual

    # ---- CAR no Oracle ----
    def cars(self, car_contratacao: str, car_atual: str, emissao, car_novo: str = "") -> list[ct.Car]:
        versoes = _quadro(self.quadros, FONTES["car_versoes"])
        resultado = []

        for codigo, papel in (
            (car_contratacao, "contratacao"), (car_atual, "atual"), (car_novo, "novo"),
        ):
            if not codigo or any(c.codigo == codigo for c in resultado):
                continue
            do_car = (
                versoes[versoes["CD_CAR"].map(normalizar_car) == codigo]
                if len(versoes) else versoes
            )
            resultado.append(ct.Car(
                codigo=codigo,
                papel=papel,
                versoes=[
                    ct.VersaoCar(
                        inicio=_iso(_data(v.get("DT_INC_VGC"))),
                        fim=_iso(_data(v.get("DT_FIM_VGC"))),
                        situacao=situacao_do_car(v.get("TX_EST_CAR", "")),
                        area_ha=(
                            None if pd.isna(pd.to_numeric(v.get("AREA_CAR_HA"), errors="coerce"))
                            else float(v.get("AREA_CAR_HA"))
                        ),
                        id=geo.id_versao(v.get("CD_IDFR_CAR", "")),
                    )
                    for _, v in do_car.sort_values("DT_INC_VGC").iterrows()
                ] if len(do_car) else [],
            ))

        do_contratado = (
            versoes[versoes["CD_CAR"].map(normalizar_car) == car_contratacao]
            if len(versoes) and car_contratacao else pd.DataFrame()
        )
        for nome, quando in (("situacao_car_contratacao", emissao), ("situacao_car_hoje", self.hoje)):
            linhas, exata = (
                vigente_ou_anterior(do_contratado, quando) if len(do_contratado) else (do_contratado, True)
            )
            brutas = set(linhas["TX_EST_CAR"].map(_texto)) if len(linhas) else set()
            situacao = ", ".join(sorted({situacao_do_car(b) for b in brutas}))
            observacao = (
                "versão vigente na data" if situacao and exata
                else f"sem versão na data; vale a anterior mais próxima, {_intervalo(linhas)}"
                if situacao else "sem versão vigente na data"
            )
            if any(situacao_do_car(b) != b for b in brutas):
                observacao += "; o Oracle guarda 8 letras e o valor veio cortado"
            self.campo(
                nome, situacao, "ORASIG", "CAR_ORG_EXNO", "TX_EST_CAR",
                situacao="calculado" if situacao else "nao_veio",
                observacao=observacao,
            )
            if situacao and not exata:
                self.avisos.append(
                    f"a data da formalização cai num intervalo sem versão do CAR {car_contratacao}: "
                    f"o caso usa a anterior mais próxima, {_intervalo(linhas)}"
                )

        return resultado

    # ---- glebas ----
    def glebas(self, mensagens, car_contratacao: str, emissao, car_novo: str = "") -> list[ct.Gleba]:
        numeros = []
        for m in mensagens:
            numeros += [g for g in m.glebas_utilizadas if g not in numeros]

        utzo = _quadro(self.quadros, FONTES["utilizacoes"])
        hist = _quadro(self.quadros, FONTES["historico"])
        sobrep = _quadro(self.quadros, FONTES["sobreposicao"])
        resultado = []

        for numero in numeros:
            atual = utzo[utzo["NR_UTZO_GER"].map(digitos) == numero] if len(utzo) else utzo
            antiga = hist[hist["NR_UTZO_GER"].map(digitos) == numero] if len(hist) else hist
            origem = atual if len(atual) else antiga
            objeto = digitos(origem.iloc[0]["CD_OBJ_ESPA"]) if len(origem) else ""
            if not len(origem):
                self.avisos.append(f"utilização {numero} não encontrada no Oracle")

            gleba = ct.Gleba(utilizacao=numero, gleba=objeto, vigente=bool(len(atual)))

            if objeto and len(sobrep) and car_contratacao:
                da_gleba = sobrep[
                    (sobrep["CD_OBJ_ESPA_GLBA"].map(digitos) == objeto)
                    & (sobrep["CD_CAR"].map(normalizar_car) == car_contratacao)
                ]
                for nome, quando in (("dentro_car_contratacao", emissao), ("dentro_car_hoje", self.hoje)):
                    linhas, _ = vigente_ou_anterior(da_gleba, quando)
                    if len(linhas):
                        linha = linhas.iloc[0]
                        total = float(linha["AREA_GLEBA_HA"])
                        setattr(gleba, nome, ct.Medida(float(linha["AREA_DENTRO_HA"]), total))
                        gleba.area_ha = total

            if objeto and len(sobrep) and car_novo:
                do_novo = vigente_em(sobrep[
                    (sobrep["CD_OBJ_ESPA_GLBA"].map(digitos) == objeto)
                    & (sobrep["CD_CAR"].map(normalizar_car) == car_novo)
                ], self.hoje)
                if len(do_novo):
                    linha = do_novo.iloc[0]
                    gleba.dentro_car_novo = ct.Medida(
                        float(linha["AREA_DENTRO_HA"]), float(linha["AREA_GLEBA_HA"])
                    )

            resultado.append(gleba)

        return resultado


def _com_geometria(m: "_Montagem", cars: list[ct.Car], glebas: list[ct.Gleba]) -> None:
    """
    Poe o WKT da etapa 12 nas glebas e nas versoes do CAR que o parecer
    desenha. Geometria incompleta (o tamanho nao bate com o do Oracle) nao
    entra: vira aviso, para o mapa nao mostrar um poligono cortado.
    """
    geometrias = geo.juntar_fatias(_quadro(m.quadros, FONTES["geometrias"]))
    if not geometrias:
        return
    por_chave = {}
    for g in geometrias:
        chave = (g.tipo, normalizar_car(g.id) if g.tipo == "CAR" else digitos(g.id), g.versao)
        por_chave[chave] = g

    def wkt(chave, nome) -> str:
        g = por_chave.get(chave)
        if g is None:
            return ""
        if not g.completa:
            m.avisos.append(f"geometria {nome} veio incompleta da captura e ficou fora do mapa")
            return ""
        return g.wkt

    for gleba in glebas:
        if gleba.gleba:
            gleba.geometria_wkt = wkt(("GLEBA", gleba.gleba, ""), f"da gleba {gleba.utilizacao}")
    for car in cars:
        for v in car.versoes:
            if v.id:
                v.geometria_wkt = wkt(("CAR", car.codigo, v.id), f"do CAR {car.codigo} de {v.inicio[:10]}")


def montar_caso(
    operacao: str,
    quadros: dict[str, pd.DataFrame],
    *,
    modelo: str,
    versao: str,
    executada_em: datetime,
    servidor: str = "",
    agora: datetime | None = None,
    car_novo: str = "",
) -> ct.Caso:
    """
    O caso de uma operacao. Levanta SemDados se a captura nao a trouxe.
    O que faltar vira pendencia (campo "nao_veio"), nunca erro.

    car_novo: o CAR da defesa do cliente, quando quem gera o caso o aponta
    entre os CARs da captura (cars_da_captura). Fica como dado do analista.
    """
    m = _Montagem(operacao, quadros, agora or datetime.now())

    cedulas, emissao = m.cedula()
    m.identificacao(cedulas)
    m.desclassificacao(cedulas)
    mensagens = m.mensagens()
    car_contratacao, car_atual = m.car_e_gleba(mensagens)
    car_novo = normalizar_car(car_novo) if car_novo else ""
    if car_novo:
        m.campo(
            "car_novo", car_novo, "analista", situacao="manual",
            observacao="CAR da defesa, apontado ao gerar o caso",
        )
    cars = m.cars(car_contratacao, car_atual, emissao, car_novo)
    glebas = m.glebas(mensagens, car_contratacao, emissao, car_novo)
    _com_geometria(m, cars, glebas)

    return ct.Caso(
        versao_contrato=ct.VERSAO,
        modelo_analise=MODELO_ANALISE,
        captura=ct.Captura(
            modelo=modelo,
            versao=versao,
            executada_em=executada_em.isoformat(timespec="seconds"),
            servidor=servidor,
        ),
        campos=m.campos,
        mensagens=mensagens,
        glebas=glebas,
        cars=cars,
        avisos=m.avisos,
    )


def operacoes_da_captura(quadros: dict[str, pd.DataFrame]) -> list[str]:
    """Os numeros unicos com cedula na captura, com 17 digitos."""
    cdl = _quadro(quadros, FONTES["cedula"])
    if cdl.empty or "OPR_TXT" not in cdl.columns:
        return []
    return sorted({digitos(o).zfill(17) for o in cdl["OPR_TXT"] if digitos(o)})


def cars_da_captura(quadros: dict[str, pd.DataFrame]) -> list[str]:
    """Os CARs com versao no Oracle, para apontar o CAR novo da defesa."""
    versoes = _quadro(quadros, FONTES["car_versoes"])
    if versoes.empty or "CD_CAR" not in versoes.columns:
        return []
    return sorted({normalizar_car(c) for c in versoes["CD_CAR"] if _texto(c)})


def pode_montar(quadros: dict[str, pd.DataFrame]) -> bool:
    return all(nome in quadros and len(quadros[nome]) for nome in NECESSARIOS)


def nome_do_arquivo(caso: ct.Caso) -> str:
    numero = caso.campos["numero_unico"].valor
    return f"caso_{numero}.json"
