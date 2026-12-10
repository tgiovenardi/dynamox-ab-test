"""Testes do catálogo de tabelas e da montagem das tabelas de saída."""

import re

import pandas as pd
import pytest

from abtest import config as cfg
from abtest.export import CsvSink, build_output_tables, conform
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
