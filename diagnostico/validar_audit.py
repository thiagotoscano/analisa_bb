"""
Teste de aceite do modelo Audit.

Roda o modelo inteiro contra o SAS e compara as contagens de cada saida
com o bloco referencia: do modelo.yaml, que veio dos logs de execucao do
projeto Enterprise Guide.

E o unico jeito de saber se a conversao das 18 queries em 6 etapas
preservou o resultado. Ate isto rodar limpo, o modelo esta escrito mas
nao validado.

A lista de operacoes vem de RESULTS.NR_UNCO_OPR, que foi a entrada da
execucao de referencia - nao da planilha NR_UNCO_OPR.xlsx, que contem
uma operacao so e produziria outro resultado.

Uso:
    python diagnostico/validar_audit.py
    python diagnostico/validar_audit.py --guardar      grava as saidas em saidas/
    python diagnostico/validar_audit.py --amostra 5    so as 5 primeiras operacoes
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

import saspy

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from nucleo import executor, libnames, parametros  # noqa: E402
from nucleo import modelo as mod  # noqa: E402

CONFIG = RAIZ / "sas_config.py"
MODELO = RAIZ / "modelos" / "audit_captura"
SAIDAS = RAIZ / "saidas"

FONTE_OPERACOES = ("RESULTS", "NR_UNCO_OPR", "NR_UNCO_OPR")


def titulo(texto: str) -> None:
    print()
    print("=" * 70)
    print(texto)
    print("=" * 70)


def ler_operacoes(sas, limite: int | None) -> list[str]:
    """Le a lista de operacoes da mesma fonte que a execucao de referencia."""
    libref, tabela, coluna = FONTE_OPERACOES

    dados = sas.sasdata2dataframe(table=tabela, libref=libref)

    if coluna not in dados.columns:
        raise RuntimeError(
            f"{libref}.{tabela} nao tem a coluna {coluna}. "
            f"Colunas: {', '.join(map(str, dados.columns))}"
        )

    # texto, nao int: a chave e char(17) e converter perderia digito
    valores = [str(v).strip() for v in dados[coluna].dropna().unique()]

    return valores[:limite] if limite else valores


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--servidor", default="ANL08")
    parser.add_argument(
        "--amostra",
        type=int,
        default=None,
        help="usa so as N primeiras operacoes (teste rapido; a contagem NAO vai bater)",
    )
    parser.add_argument(
        "--guardar",
        action="store_true",
        help="grava as saidas em saidas/ como CSV",
    )
    args = parser.parse_args()

    modelo = mod.carregar(MODELO)

    titulo(f"TESTE DE ACEITE - {modelo.nome} v{modelo.versao}")

    print(f"Servidor:  {args.servidor}")
    print(f"Etapas:    {len(modelo.etapas)}")
    print(f"Saidas:    {len(modelo.saidas)}")
    print(f"Referencia: {modelo.referencia}")

    usuario = input("\nUsuario SAS/OMR: ").strip()
    senha = getpass.getpass("Senha SAS/OMR: ")

    if not usuario or not senha:
        print("Usuario e senha sao obrigatorios.")
        return 1

    print("\nConectando...")

    try:
        sas = saspy.SASsession(
            cfgname=args.servidor,
            cfgfile=str(CONFIG),
            omruser=usuario,
            omrpw=senha,
            prompt=False,
        )
    except Exception as erro:
        print(f"\nFALHA AO ABRIR A SESSAO\n{type(erro).__name__}: {erro}")
        return 1

    try:
        # ---- libraries ----
        titulo("LIBRARIES")

        def andamento_lib(feito: int, total: int, libref: str) -> None:
            print(f"\r  {feito}/{total}  {libref:12}", end="", flush=True)

        relatorio = libnames.atribuir_todas(sas, {}, progresso=andamento_lib)
        atribuidas, falhas = libnames.resumir(relatorio)

        print(f"\r  {atribuidas} atribuidas, {falhas} falharam" + " " * 20)

        precisa = ["RESULTS", "SIAGRO", "DB2ARG", "DB2COP", "DB2GST",
                   "DB2MCI", "DB2MCO", "DB2OPR", "DB2RCO"]
        ok = set(relatorio.loc[relatorio["situacao"] == "atribuida", "libref"])
        faltando = [lib for lib in precisa if lib not in ok]

        if faltando:
            print(f"\n  As libraries do modelo nao atribuiram: {', '.join(faltando)}")
            print("  Rode diagnostico/libnames_audit.py para o detalhe.")
            return 1

        # ---- parametros ----
        titulo("PARAMETROS")

        operacoes = ler_operacoes(sas, args.amostra)
        print(f"  {len(operacoes)} operacoes lidas de RESULTS.NR_UNCO_OPR")

        if args.amostra:
            print("  ATENCAO: amostra reduzida, as contagens nao vao bater.")

        preparado = parametros.validar(modelo, {"operacoes": operacoes})
        print(f"  {preparado.resumo()}")

        # ---- execucao ----
        titulo("EXECUCAO")

        def andamento(feito: int, total: int, etapa: str) -> None:
            print(f"  etapa {feito}/{total}: {etapa}...", flush=True)

        execucao = executor.executar(
            sas, modelo, preparado, usuario=usuario, progresso=andamento
        )

        print()
        for resultado in execucao.etapas:
            linhas = "-" if resultado.linhas is None else f"{resultado.linhas}"
            marca = "OK    " if resultado.situacao == "ok" else "FALHOU"
            print(f"  [{marca}] {resultado.etapa:12} {resultado.segundos:6.1f}s  {linhas:>8} linhas")
            if resultado.detalhe:
                print(f"            {resultado.detalhe}")

        if execucao.situacao != "ok":
            titulo("VEREDITO")
            print("A execucao falhou. O modelo nao esta validado.")
            print(f"\n{execucao.detalhe}")
            return 1

        # ---- comparacao ----
        titulo("COMPARACAO COM O ENTERPRISE GUIDE")

        por_rotulo = {s.rotulo: s.dataset for s in modelo.saidas}
        divergencias = 0

        for rotulo, dados in execucao.saidas.items():
            dataset = por_rotulo.get(rotulo, "")
            esperado = modelo.referencia.get(dataset)
            obtido = len(dados)

            if esperado is None:
                print(f"  [?]      {dataset:20} {obtido:>6} linhas  (sem referencia)")
            elif obtido == esperado:
                print(f"  [CONFERE] {dataset:20} {obtido:>6} linhas")
            else:
                divergencias += 1
                print(
                    f"  [DIFERE] {dataset:20} {obtido:>6} linhas  "
                    f"(referencia: {esperado})"
                )

            if args.guardar:
                SAIDAS.mkdir(exist_ok=True)
                destino = SAIDAS / f"{dataset}.csv"
                dados.to_csv(destino, index=False, encoding="utf-8-sig")
                print(f"           gravado em {destino}")

        faltando_saida = set(por_rotulo) - set(execucao.saidas)

        if faltando_saida:
            divergencias += len(faltando_saida)
            for rotulo in sorted(faltando_saida):
                print(f"  [AUSENTE] {por_rotulo[rotulo]:20} nao foi produzida")

        # ---- veredito ----
        titulo("VEREDITO")

        print(f"Tempo total: {execucao.segundos:.1f}s")

        if args.amostra:
            print("\nRodou com amostra reduzida: serve para ver se o SAS aceita")
            print("as seis etapas, nao para aceitar a conversao.")
            return 0

        if divergencias == 0:
            print("\nTodas as saidas conferem com a execucao de referencia.")
            print("A conversao das 18 queries em 6 etapas esta validada.")
            return 0

        print(f"\n{divergencias} saidas divergem da referencia.")
        print("\nA diferenca pode ser legitima - os dados mudaram desde junho de")
        print("2026, e propostas ou itens novos entram nas mesmas operacoes.")
        print("Tambem pode ser erro de conversao. Para separar os dois casos,")
        print("compare o conjunto de chaves, nao so a contagem:")
        print("  - itens a mais com NR_UNCO_OPR ja conhecido sugerem dado novo;")
        print("  - itens a menos, ou chave que sumiu, sugerem join que nao casou.")
        return 1

    finally:
        try:
            sas.endsas()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
