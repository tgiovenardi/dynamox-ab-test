"""Pipeline ponta a ponta: leitura, limpeza, análises e tabelas de saída em `data/processed/`.

Uso:
    python main.py
"""

import argparse

from abtest import config as cfg
from abtest.export import CsvSink, build_output_tables
from abtest.loader import load_raw
from abtest.preparation import prepare


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args()

    tables = build_output_tables(prepare(load_raw()))
    CsvSink().write(tables)

    print(f"Tabelas gravadas em {cfg.PROCESSED_DIR}:")
    for name, frame in tables.items():
        print(f"  {name}.csv  ({len(frame)} linhas)")

    session = tables["resultados_teste"].set_index("unidade").loc["sessao"]
    print(
        f"\nConversão por sessão: Nível 0 {session['taxa_conversao_nivel_0']:.1%} × "
        f"Nível 1 {session['taxa_conversao_nivel_1']:.1%} "
        f"(diferença {session['diferenca']:+.1%}, p = {session['p_valor']:.1g})"
    )


if __name__ == "__main__":
    main()
