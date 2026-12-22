"""Os textos dos domínios da desclassificação (dicionário do COP)."""

from nucleo import dominios


def test_codigo():
    assert dominios.codigo("4.0") == "4"
    assert dominios.codigo("6", 3) == "006"
    assert dominios.codigo(" 999 ") == "999"
    assert dominios.codigo("abc") == ""


def test_descrever():
    assert dominios.descrever("desclassificacao_motivo", "006") == (
        "006 – Área imprópria ao empreendimento agropecuário", "domínio Bacen MTV_DSCL, dicionário do COP")
    assert dominios.descrever("desclassificacao_estado", 4.0)[0] == "4 – Desclassificação acatada"
    assert dominios.descrever("desclassificacao_tipo", "2")[0] == "2 – Desclassificação parcial"


def test_fora_do_dominio_e_ja_descrito():
    valor, origem = dominios.descrever("desclassificacao_motivo", "123")
    assert valor == "123" and origem.startswith("código fora")
    assert dominios.descrever("desclassificacao_motivo", "999 – Outros") == ("999 – Outros", "")
    assert dominios.descrever("outro", "4") == ("4", "")
