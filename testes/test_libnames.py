"""
Testes das conexoes opcionais.

O defeito que motivou este arquivo: o bloco db2i1481 era liberado pela
senha db2i1481_password, mas o texto dentro dele pedia $db2_user. Os dois
nomes nunca combinaram, e nada acusava - o bloco so e montado quando
alguem digita a senha, entao o erro esperou meses pela primeira pessoa
que tentasse usar a conexao.

Nao e um caso particular: e o formato do defeito que este arquivo existe
para pegar. Liberacao e substituicao leem o mesmo dicionario, e nada no
codigo garantia que concordassem.
"""

from __future__ import annotations

import re
from string import Template

import pytest

from nucleo import libnames


def _blocos() -> list[tuple[str, str]]:
    """(nome, corpo) de cada bloco declarado no .tmpl real."""
    texto = libnames.ARQUIVO_OPCIONAIS.read_text(encoding="utf-8")

    return [
        (a.group(1), a.group(2))
        for a in re.finditer(
            r"/\* --- BLOCO (\w+) --- \*/(.*?)/\* --- FIM \1 --- \*/",
            texto,
            re.DOTALL,
        )
    ]


def test_o_arquivo_declara_blocos():
    """Se a extracao parar de achar blocos, os testes abaixo ficariam vazios."""
    assert len(_blocos()) >= 4


@pytest.mark.parametrize("nome,corpo", _blocos(), ids=lambda v: v if isinstance(v, str) else "")
def test_marcadores_comecam_com_o_nome_do_bloco(nome, corpo):
    """
    A convencao que liga liberacao e substituicao.

    libnames.py libera o bloco olhando <nome>_password e depois substitui
    com o mesmo dicionario. Um marcador fora dessa convencao passa pela
    liberacao e quebra na substituicao.
    """
    fora = [
        m for m in Template(corpo).get_identifiers()
        if not m.startswith(f"{nome}_")
    ]

    assert not fora, (
        f"bloco {nome}: marcadores fora da convencao {nome}_*: {fora}. "
        f"Seriam liberados pela senha e quebrariam na substituicao."
    )


@pytest.mark.parametrize("nome,corpo", _blocos(), ids=lambda v: v if isinstance(v, str) else "")
def test_bloco_monta_com_as_credenciais_que_a_tela_entrega(nome, corpo):
    """Cada bloco monta de fato, com um dicionario no formato da tela."""
    credenciais = {m: "x" for m in Template(corpo).get_identifiers()}

    montados = libnames.montar_opcionais(credenciais)

    assert any(b[0].lower().startswith(nome[:3]) or nome in b[2].lower() for b in montados)


def test_bloco_sem_senha_nao_e_gerado():
    """Sem senha nao ha bloco, e portanto nada aparece no log do SAS."""
    assert libnames.montar_opcionais({}) == []


def test_credencial_ausente_diz_qual_bloco_e_qual_chave():
    """
    A mensagem tem de nomear os dois, porque foi so por ela que o defeito
    do db2i1481 foi encontrado.
    """
    with pytest.raises(ValueError, match="db2i1481"):
        libnames.montar_opcionais({"db2i1481_password": "x"})


def test_nenhuma_senha_gravada_no_arquivo():
    """
    O .tmpl e versionado. Um valor literal onde deveria haver marcador
    seria uma senha no repositorio.
    """
    for nome, corpo in _blocos():
        for linha in corpo.splitlines():
            if re.search(r"(?i)\b(password|pwd)\s*=", linha):
                assert "$" in linha, f"bloco {nome}: senha literal em {linha.strip()!r}"


# ============================================================
# CONEXAO SEM SENHA: O HIVE
# ============================================================

def test_bloco_sem_senha_e_liberado_pelo_que_ele_tem():
    """
    A regra era "tem senha, monta", e o Hive nao tem senha nenhuma -
    autentica por ticket Kerberos. Com a regra antiga o bloco dele nunca
    seria gerado, e a library nunca apareceria.
    """
    montados = libnames.montar_opcionais({"hive_ticket": "M1E1723"})

    assert [b[0] for b in montados] == ["HIVEM4E"]


def test_campo_em_branco_nao_gera_o_bloco():
    """Campo vazio significa "nao vou usar esta conexao", como nas outras."""
    assert libnames.montar_opcionais({"hive_ticket": "   "}) == []


def test_o_ticket_entra_na_linha_de_comando():
    montado = libnames.montar_opcionais({"hive_ticket": "M1E1723"})[0][2]

    assert "tickets_m7.sh M1E1723" in montado
    assert "libname HIVEM4E hadoop" in montado


@pytest.mark.parametrize(
    "valor",
    ["M1E1723; rm -rf /", "M1E$(whoami)", "M1E`id`", "M1E 1723", "M1E&&ls", "a" * 70],
)
def test_valor_que_emendaria_comando_e_recusado(valor):
    """
    O ticket vai para dentro de uma linha de shell no servidor. Nao ha como
    escapar shell de forma confiavel; conferir e a unica defesa.
    """
    with pytest.raises(ValueError, match="linha de comando"):
        libnames.montar_opcionais({"hive_ticket": valor})


def test_a_conferencia_de_shell_so_vale_para_bloco_com_comando_x():
    """
    Senha tem caractere especial por definicao, e nao vai para shell nenhum.
    Aplicar a regra do ticket a ela recusaria senha boa.
    """
    montados = libnames.montar_opcionais(
        {"silo_user": "leitor", "silo_password": "S0j4!@#$%^&*()"}
    )

    assert [b[0] for b in montados] == ["SILO"]
