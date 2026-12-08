"""Leitura do xlsx bruto e validação de schema.

A validação só confere se os dados têm o formato esperado (colunas, tipos, nulos e domínios).
Ela não limpa nada: duplicatas, nulos de duração e contaminação entre grupos são decisões
analíticas e ficam em `preparation.py`.
"""

from collections.abc import Callable
from pathlib import Path

import pandas as pd
from pandas.api import types

from abtest import config as cfg

# Função do pandas que confere cada categoria de tipo usada em `config.SCHEMA`.
_TYPE_CHECKS: dict[str, Callable[[pd.Series], bool]] = {
    "int": types.is_integer_dtype,
    "float": types.is_float_dtype,
    "str": types.is_string_dtype,
    "datetime": types.is_datetime64_any_dtype,
}

# Valores permitidos nas colunas categóricas.
_DOMAINS: dict[str, tuple] = {
    cfg.GROUP: cfg.GROUPS,
    cfg.DEVICE: cfg.DEVICES,
    cfg.COUNTRY: cfg.COUNTRIES,
    cfg.CONVERTED: (0, 1),
}


def load_raw(path: Path = cfg.RAW_DATA_PATH) -> pd.DataFrame:
    """Lê o xlsx do teste A/B e devolve o DataFrame já validado.

    Args:
        path: caminho do arquivo xlsx. Por padrão, `data/raw/ab_test_data.xlsx`.

    Raises:
        FileNotFoundError: se o arquivo não existir (os dados não são versionados no Git).
        ValueError: se o schema for inválido (ver `validate_schema`).
    """
    if not path.exists():
        raise FileNotFoundError(
            f"Arquivo de dados não encontrado: {path}\n"
            "Os dados não são versionados. Copie o xlsx do desafio para "
            "data/raw/ab_test_data.xlsx e rode novamente."
        )
    df = pd.read_excel(path, sheet_name=cfg.RAW_SHEET_NAME)
    return validate_schema(df)


def validate_schema(df: pd.DataFrame) -> pd.DataFrame:
    """Confere colunas, tipos, nulos e domínios; devolve o próprio DataFrame se estiver válido.

    Todos os problemas encontrados são reunidos numa única mensagem, para que o usuário
    veja de uma vez tudo o que precisa corrigir.

    Raises:
        ValueError: com a lista de todos os problemas encontrados.
    """
    present = [col for col in cfg.SCHEMA if col in df.columns]
    wrong_type = [col for col in present if not _TYPE_CHECKS[cfg.SCHEMA[col]](df[col])]
    # Nulos e domínios só são conferidos em colunas presentes e com o tipo certo.
    checkable = [col for col in present if col not in wrong_type]

    errors = _check_columns(df)
    errors += [
        f"'{col}' deveria ser {cfg.SCHEMA[col]}, mas é {df[col].dtype}" for col in wrong_type
    ]
    errors += _check_nulls(df, checkable)
    errors += _check_values(df, checkable)

    if errors:
        raise ValueError("Schema inválido:\n- " + "\n- ".join(errors))
    return df


def _check_columns(df: pd.DataFrame) -> list[str]:
    """Aponta colunas ausentes e colunas inesperadas."""
    expected, found = set(cfg.SCHEMA), set(df.columns)
    errors = [f"coluna ausente: '{col}'" for col in cfg.SCHEMA if col not in found]
    errors += [f"coluna inesperada: '{col}'" for col in df.columns if col not in expected]
    return errors


def _check_nulls(df: pd.DataFrame, columns: list[str]) -> list[str]:
    """Aponta nulos em colunas que não os aceitam."""
    return [
        f"'{col}' tem {n} valor(es) nulo(s)"
        for col in columns
        if col not in cfg.NULLABLE_COLUMNS and (n := int(df[col].isna().sum())) > 0
    ]


def _check_values(df: pd.DataFrame, columns: list[str]) -> list[str]:
    """Aponta valores fora do domínio e inconsistências entre colunas."""
    errors = []
    for col, allowed in _DOMAINS.items():
        if col in columns:
            invalid = sorted(set(df[col].dropna()) - set(allowed), key=str)
            if invalid:
                errors.append(f"'{col}' tem valores inválidos: {invalid}")

    if cfg.SESSION_DURATION in columns and (df[cfg.SESSION_DURATION] < 0).any():
        errors.append(f"'{cfg.SESSION_DURATION}' tem valores negativos")

    # hour_of_day não consta no enunciado; só é usada porque coincide com a hora do timestamp.
    if {cfg.HOUR_OF_DAY, cfg.TIMESTAMP} <= set(columns):
        mismatch = int((df[cfg.HOUR_OF_DAY] != df[cfg.TIMESTAMP].dt.hour).sum())
        if mismatch:
            errors.append(f"'{cfg.HOUR_OF_DAY}' difere da hora do timestamp em {mismatch} linha(s)")
    return errors
