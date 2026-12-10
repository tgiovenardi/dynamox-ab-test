"""Testes de leitura e validação de schema (`abtest.loader`)."""

import numpy as np
import pandas as pd
import pytest

from abtest import config as cfg
from abtest.loader import load_raw, validate_schema


@pytest.fixture
def valid_df() -> pd.DataFrame:
    """Amostra pequena no formato do arquivo original."""
    timestamps = pd.to_datetime(["2024-06-01 06:10", "2024-06-01 14:30", "2024-06-01 23:58"])
    return pd.DataFrame(
        {
            cfg.USER_ID: [1, 2, 3],
            cfg.DEVICE: ["Desktop", "Tablet", "Smartphone"],
            cfg.COUNTRY: ["Brasil", "Índia", "Reino Unido"],
            cfg.TIMESTAMP: timestamps,
            cfg.GROUP: ["Nível 0", "Nível 1", "Nível 0"],
            cfg.CONVERTED: [1, 0, 1],
            cfg.SESSION_DURATION: [18.5, 0.0, np.nan],  # nulo aceito nesta coluna
            cfg.HOUR_OF_DAY: timestamps.hour.astype("int64"),
        }
    )


def test_dataframe_valido_passa(valid_df: pd.DataFrame) -> None:
    assert validate_schema(valid_df) is valid_df


def test_coluna_ausente(valid_df: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="coluna ausente: 'group'"):
        validate_schema(valid_df.drop(columns=cfg.GROUP))


def test_coluna_inesperada(valid_df: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="coluna inesperada: 'extra'"):
        validate_schema(valid_df.assign(extra=1))


def test_tipo_errado(valid_df: pd.DataFrame) -> None:
    df = valid_df.assign(**{cfg.CONVERTED: ["1", "0", "1"]})
    with pytest.raises(ValueError, match="'converted' deveria ser int"):
        validate_schema(df)


def test_nulo_em_coluna_obrigatoria(valid_df: pd.DataFrame) -> None:
    df = valid_df.assign(**{cfg.DEVICE: ["Desktop", None, "Tablet"]})
    with pytest.raises(ValueError, match="'device' tem 1 valor"):
        validate_schema(df)


@pytest.mark.parametrize(
    ("column", "values"),
    [
        (cfg.GROUP, ["Nível 0", "Nível 2", "Nível 1"]),
        (cfg.DEVICE, ["Desktop", "Notebook", "Tablet"]),
        (cfg.COUNTRY, ["Brasil", "Chile", "EUA"]),
        (cfg.CONVERTED, [0, 2, 1]),
    ],
)
def test_valor_fora_do_dominio(valid_df: pd.DataFrame, column: str, values: list) -> None:
    with pytest.raises(ValueError, match=f"'{column}' tem valores inválidos"):
        validate_schema(valid_df.assign(**{column: values}))


def test_duracao_negativa(valid_df: pd.DataFrame) -> None:
    df = valid_df.assign(**{cfg.SESSION_DURATION: [-1.0, 0.0, 5.0]})
    with pytest.raises(ValueError, match="valores negativos"):
        validate_schema(df)


def test_hora_inconsistente_com_timestamp(valid_df: pd.DataFrame) -> None:
    df = valid_df.assign(**{cfg.HOUR_OF_DAY: [0, 14, 23]})
    with pytest.raises(ValueError, match="difere da hora do timestamp em 1 linha"):
        validate_schema(df)


def test_todos_os_erros_numa_mensagem(valid_df: pd.DataFrame) -> None:
    df = valid_df.drop(columns=cfg.COUNTRY).assign(**{cfg.CONVERTED: [0, 2, 1]})
    with pytest.raises(ValueError) as exc:
        validate_schema(df)
    assert "coluna ausente: 'country'" in str(exc.value)
    assert "'converted' tem valores inválidos" in str(exc.value)


def test_arquivo_inexistente_explica_o_que_fazer(tmp_path) -> None:
    with pytest.raises(FileNotFoundError, match="deve estar em data/raw"):
        load_raw(tmp_path / "nao_existe.xlsx")


@pytest.mark.skipif(not cfg.RAW_DATA_PATH.exists(), reason="xlsx ausente em data/raw/")
def test_arquivo_real_e_valido() -> None:
    df = load_raw()
    assert df.shape == (2305, 8)
