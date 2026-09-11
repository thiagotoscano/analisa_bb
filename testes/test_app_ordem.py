"""
Ordem de definicao em app.py.

O DEFEITO QUE ISTO PEGA

app.py e um script: as abas sao desenhadas por codigo no nivel do modulo,
no meio do arquivo. Uma funcao definida DEPOIS desse ponto nao existe
ainda quando a aba roda - e o Python so descobre isso na hora, quando
alguem clica.

Aconteceu tres vezes, a ultima com _decorrido, chamada pela aba de dados
e definida perto do fim do arquivo. Import funciona, pyflakes nao
reclama - o nome existe, so nao existe naquele instante - e os testes de
fumaca nao alcancam, porque o caminho so e percorrido apos um clique.

COMO FUNCIONA

Le o arquivo com ast, sem executar. Para cada bloco executado no nivel do
modulo (os "with aba_X:"), segue as chamadas em profundidade e confere
que toda funcao alcancada foi definida ACIMA daquele bloco.

Nao substitui teste de comportamento: garante so que o nome existe na
hora certa. E e o unico que consegue garantir isso sem simular cliques em
cada botao da tela.
"""

from __future__ import annotations

import ast

import pytest

from nucleo import modelo as mod


@pytest.fixture(scope="module")
def arvore() -> ast.Module:
    return ast.parse((mod.RAIZ / "app.py").read_text(encoding="utf-8"))


def _funcoes(arvore: ast.Module) -> dict[str, ast.FunctionDef]:
    return {
        no.name: no
        for no in arvore.body
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def _chamadas(no: ast.AST, conhecidas: set[str]) -> set[str]:
    """Nomes de funcoes do modulo usados dentro de um no."""
    usados: set[str] = set()

    for filho in ast.walk(no):
        if isinstance(filho, ast.Name) and filho.id in conhecidas:
            usados.add(filho.id)

    return usados


def _alcancadas(nomes: set[str], funcoes: dict[str, ast.FunctionDef]) -> set[str]:
    """Fecho transitivo: o que essas funcoes chamam, e o que aquelas chamam."""
    vistas: set[str] = set()
    pendentes = set(nomes)

    while pendentes:
        atual = pendentes.pop()

        if atual in vistas:
            continue

        vistas.add(atual)
        pendentes |= _chamadas(funcoes[atual], set(funcoes)) - vistas

    return vistas


def _blocos_executados(arvore: ast.Module) -> list[ast.stmt]:
    """
    O codigo do nivel do modulo que roda de fato.

    Definicoes e imports ficam de fora: eles nao executam corpo nenhum na
    hora em que aparecem.
    """
    return [
        no
        for no in arvore.body
        if not isinstance(
            no,
            (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
             ast.Import, ast.ImportFrom, ast.Assign, ast.AnnAssign, ast.Expr),
        )
    ]


def test_toda_funcao_usada_por_uma_aba_foi_definida_antes(arvore):
    funcoes = _funcoes(arvore)
    problemas: list[str] = []

    for bloco in _blocos_executados(arvore):
        usadas = _chamadas(bloco, set(funcoes))

        for nome in sorted(_alcancadas(usadas, funcoes)):
            definida = funcoes[nome].lineno

            if definida > bloco.lineno:
                problemas.append(
                    f"linha {bloco.lineno}: alcanca {nome}(), definida so na "
                    f"linha {definida} - NameError quando esse caminho rodar"
                )

    assert not problemas, "\n".join(problemas)


def test_a_verificacao_nao_esta_vazia(arvore):
    """
    Uma checagem que nao olha nada passa sempre. Se a estrutura do app.py
    mudar - abas montadas de outro jeito, por exemplo - e melhor este
    teste falhar do que continuar verde sem verificar coisa alguma.
    """
    funcoes = _funcoes(arvore)
    blocos = _blocos_executados(arvore)

    assert len(funcoes) > 20
    assert len(blocos) >= 5

    alcancadas = set()

    for bloco in blocos:
        alcancadas |= _alcancadas(_chamadas(bloco, set(funcoes)), funcoes)

    assert len(alcancadas) > 15
