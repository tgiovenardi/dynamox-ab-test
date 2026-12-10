"""Pipeline ponta a ponta: leitura, limpeza, análises e tabelas de saída em `data/processed/`.

Uso:
    python main.py                      # CSVs em data/processed/, sem credencial
    python main.py --publish bigquery   # também carrega as tabelas no BigQuery
"""

import argparse

from abtest import config as cfg
from abtest.export import BigQuerySink, CsvSink, bigquery_client, build_output_tables
from abtest.loader import load_raw
from abtest.preparation import prepare


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--publish",
        choices=["bigquery"],
        help="também publica as tabelas no BigQuery (requer GCP_PROJECT_ID no .env)",
    )
    args = parser.parse_args()
    if args.publish == "bigquery" and not cfg.GCP_PROJECT_ID:
        parser.error("defina GCP_PROJECT_ID no arquivo .env (modelo em .env.example).")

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

    if args.publish == "bigquery":
        BigQuerySink(bigquery_client(cfg.GCP_PROJECT_ID)).write(tables)
        print(f"\nTabelas publicadas no BigQuery: {cfg.GCP_PROJECT_ID}.{cfg.BQ_DATASET}")


if __name__ == "__main__":
    main()
