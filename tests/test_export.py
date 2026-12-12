"""Testes do catálogo de tabelas e da montagem das tabelas de saída."""

import re

import pandas as pd
import pytest
from google.cloud import bigquery
from google.cloud.bigquery import _pandas_helpers

from abtest import config as cfg
from abtest.export import BigQuerySink, CsvSink, build_output_tables, conform
from abtest.loader import load_raw
from abtest.preparation import prepare
from abtest.tables import TABLES, Column, TableSpec

needs_raw = pytest.mark.skipif(not cfg.RAW_DATA_PATH.exists(), reason="xlsx ausente em data/raw/")

SPEC = TableSpec(
    name="exemplo",
    alias="ds9",
    description="Tabela de exemplo",
    columns=(
        Column("nome", "STRING", "texto"),
        Column("contagem", "INT64", "inteiro com nulo"),
        Column("ativo", "BOOL", "booleano com nulo"),
    ),
)


@pytest.fixture(scope="module")
def tables() -> dict[str, pd.DataFrame]:
    return build_output_tables(prepare(load_raw()))


# --- Catálogo -----------------------------------------------------------------------------


def test_catalogo_tem_nomes_aliases_e_descricoes_validos():
    names = [spec.name for spec in TABLES]
    aliases = [spec.alias for spec in TABLES]
    assert len(set(names)) == len(names)
    assert aliases == [f"ds{i}" for i in range(len(TABLES))]
    for spec in TABLES:
        assert spec.description
        assert len(set(spec.column_names)) == len(spec.column_names)
        for column in spec.columns:
            assert re.fullmatch(r"[a-z][a-z0-9_]*", column.name), column.name
            assert column.description


# --- conform ------------------------------------------------------------------------------


def test_conform_ordena_colunas_e_preserva_nulos():
    df = pd.DataFrame(
        {
            "ativo": [True, None],
            "contagem": [3.0, float("nan")],
            "nome": pd.Categorical(["a", None]),
        }
    )
    out = conform(df, SPEC)
    assert list(out.columns) == ["nome", "contagem", "ativo"]
    assert str(out["contagem"].dtype) == "Int64"
    assert out["nome"].isna().tolist() == [False, True]
    assert out["ativo"].isna().tolist() == [False, True]


def test_conform_rejeita_colunas_diferentes_do_catalogo():
    with pytest.raises(ValueError, match="ausentes \\['ativo'\\], inesperadas \\['extra'\\]"):
        conform(pd.DataFrame({"nome": ["a"], "contagem": [1], "extra": [0]}), SPEC)


# --- Tabelas na base real -----------------------------------------------------------------


@needs_raw
def test_tabelas_seguem_o_catalogo(tables):
    assert list(tables) == [spec.name for spec in TABLES]
    for spec in TABLES:
        assert list(tables[spec.name].columns) == spec.column_names


@needs_raw
def test_resultados_por_sessao_batem_com_a_analise(tables):
    results = tables["resultados_teste"].set_index("unidade")
    session = results.loc["sessao"]
    assert list(results.index) == [
        "sessao",
        "sessao_sem_contaminados",
        "usuario_excluir",
        "usuario_primeira_exposicao",
        "usuario_todos",
    ]
    assert (session["n_nivel_0"], session["conversoes_nivel_0"]) == (1364, 550)
    assert (session["n_nivel_1"], session["conversoes_nivel_1"]) == (794, 112)
    assert session["odds_ratio"] == pytest.approx(4.13, abs=0.01)
    assert bool(session["srm_detectado"])
    assert results.loc["usuario_excluir", ["odds_ratio", "duracao_media_nivel_0"]].isna().all()


@needs_raw
def test_segmentos_mantem_as_duas_familias_de_holm(tables):
    segments = tables["segmentos"]
    assert segments.groupby("familia").size().to_dict() == {
        "device e país": 11,
        "período do dia": 4,
    }
    periods = segments[segments["familia"] == "período do dia"]
    assert periods["segmento"].tolist() == list(cfg.PERIOD_LABELS)


@needs_raw
@needs_raw
def test_colunas_de_apresentacao_dos_resultados_e_segmentos(tables):
    session = tables["resultados_teste"].set_index("unidade").loc["sessao"]
    assert session["diferenca_pp"] == pytest.approx(session["diferenca"] * 100)
    assert session["razao_conversao"] == pytest.approx(
        session["taxa_conversao_nivel_0"] / session["taxa_conversao_nivel_1"]
    )
    segments = tables["segmentos"]
    assert (segments["diferenca_pp"] == segments["diferenca"] * 100).all()
    assert (segments["n_baixo"] == (segments["conversoes_nivel_1"] < cfg.MIN_CONVERSIONS)).all()
    small = segments["p_ajustado"] < 0.001
    assert (segments.loc[small, "p_valor_ajustado_texto"] == "< 0,001").all()
    assert (segments.loc[~small, "p_valor_ajustado_texto"].str.fullmatch(r"\d,\d{3}")).all()


@needs_raw
def test_qualidade_registra_contaminacao_sem_remover_sessoes(tables):
    step = tables["qualidade_dados"].set_index("etapa").loc["user_id nos dois grupos"]
    assert step["linhas_removidas"] == 0
    assert step["linhas_depois"] == len(tables["ab_clean"])
    assert "332 ids (881 sessões) marcados" in step["observacao"]


def test_serie_temporal_tem_hora_periodo_e_acumulada_por_grupo(tables):
    series = tables["serie_temporal"]
    counts = series.groupby(["granularidade", "grupo"]).size()
    assert counts.loc["periodo"].tolist() == [4, 4]
    assert counts.loc["acumulada"].tolist() == [24, 24]
    accumulated = series[(series["granularidade"] == "acumulada") & (series["ordem"] == 23)]
    assert accumulated["n"].sum() == 2158


@needs_raw
def test_ab_clean_renomeia_group_e_mantem_nulos(tables):
    clean = tables["ab_clean"]
    assert "group" not in clean.columns
    assert clean["grupo"].isin(cfg.GROUPS).all()
    assert clean["session_duration"].isna().sum() == 61
    assert clean.loc[clean["converted"] == 0, "perfil_duracao"].isna().all()


@needs_raw
def test_montagem_e_deterministica(tables):
    again = build_output_tables(prepare(load_raw()))
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(frame, again[name])


# --- CsvSink ------------------------------------------------------------------------------


def test_csv_sink_grava_um_arquivo_por_tabela_e_substitui(tmp_path):
    table = conform(
        pd.DataFrame({"nome": ["Nível 0", None], "contagem": [1, None], "ativo": [True, None]}),
        SPEC,
    )
    sink = CsvSink(tmp_path / "saida")
    sink.write({"exemplo": table.iloc[:1]})
    sink.write({"exemplo": table})

    lines = (tmp_path / "saida" / "exemplo.csv").read_text(encoding="utf-8").splitlines()
    assert lines == ["nome,contagem,ativo", "Nível 0,1,True", ",,"]


# --- BigQuerySink -------------------------------------------------------------------------


class _FakeJob:
    def result(self) -> None:
        return None


class _FakeClient:
    """Registra as chamadas que o `BigQuerySink` faz ao cliente do BigQuery."""

    project = "projeto-teste"

    def __init__(self) -> None:
        self.datasets: list[tuple] = []
        self.loads: list[tuple] = []
        self.deleted: list[str] = []

    def delete_table(self, table, not_found_ok=False):
        self.deleted.append(table)

    def create_dataset(self, dataset, exists_ok=False):
        self.datasets.append((dataset, exists_ok))
        return dataset

    def load_table_from_dataframe(self, frame, destination, job_config=None):
        self.loads.append((frame, destination, job_config))
        return _FakeJob()


def test_bigquery_sink_cria_dataset_e_substitui_cada_tabela():
    client = _FakeClient()
    frames = {spec.name: pd.DataFrame(columns=spec.column_names) for spec in TABLES[:2]}
    BigQuerySink(client).write(frames)

    [(dataset, exists_ok)] = client.datasets
    assert (dataset.project, dataset.dataset_id, dataset.location) == (
        "projeto-teste",
        "abtest",
        "US",
    )
    assert exists_ok

    assert [destination for _, destination, _ in client.loads] == [
        f"projeto-teste.abtest.{spec.name}" for spec in TABLES[:2]
    ]
    assert client.deleted == [destination for _, destination, _ in client.loads]
    for (_, _, job_config), spec in zip(client.loads, TABLES[:2], strict=True):
        assert job_config.write_disposition == "WRITE_TRUNCATE"
        assert job_config.destination_table_description == spec.description
        assert [(f.name, f.field_type, f.description) for f in job_config.schema] == [
            (c.name, c.type, c.description) for c in spec.columns
        ]


@needs_raw
def test_tabelas_convertem_para_o_schema_do_bigquery(tables):
    """A conversão para Arrow é o passo que a biblioteca faz antes de enviar a carga."""
    for spec in TABLES:
        schema = [bigquery.SchemaField(c.name, c.type) for c in spec.columns]
        arrow = _pandas_helpers.dataframe_to_arrow(tables[spec.name], schema)
        assert arrow.num_rows == len(tables[spec.name])
        nulls = sum(column.null_count for column in arrow.columns)
        assert nulls == tables[spec.name].isna().sum().sum()


@needs_raw
def test_robustez_traz_srm_por_unidade_e_erro_agrupado(tables):
    results = tables["resultados_teste"].set_index("unidade")
    session = results.loc["sessao"]
    without = results.loc["sessao_sem_contaminados"]
    assert (without["n_nivel_0"], without["n_nivel_1"]) == (910, 367)
    assert [session["divisao_grupos"], without["divisao_grupos"]] == ["63/37", "71/29"]
    assert session["n_esperado_nivel_0"] == 1079
    assert bool(session["srm_alerta"]) and bool(without["srm_alerta"])
    assert session["erro_padrao_diferenca_agrupado"] == pytest.approx(0.01815, abs=1e-5)
    assert session["erro_padrao_diferenca"] == pytest.approx(0.01814, abs=1e-5)
    assert "332 ids" in results.loc["usuario_todos", "observacao"]
    assert pd.isna(results.loc["usuario_todos", "srm_p_valor"])


@needs_raw
def test_colunas_da_serie_segmentos_e_qualidade(tables):
    series = tables["serie_temporal"]
    cumulative = series[series["granularidade"] == "acumulada"]
    last = cumulative[cumulative["ordem"] == 23].iloc[0]
    assert last["diferenca_acumulada_pp"] == pytest.approx(26.2168, abs=1e-3)
    assert (
        last["diferenca_acumulada_ic_inferior_pp"]
        < last["diferenca_acumulada_pp"]
        < last["diferenca_acumulada_ic_superior_pp"]
    )
    assert "madrugada (00–05h)" in set(series["rotulo"])
    segments = tables["segmentos"]
    assert set(segments["dimensao"]) == {"Dispositivo", "País", "Período do dia"}
    assert (segments["ic_inferior_pp"] < segments["diferenca_pp"]).all()
    assert tables["qualidade_dados"]["motivo"].notna().all()
