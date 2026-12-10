"""Utilitários compartilhados pelos testes."""

from collections.abc import Callable

import pandas as pd
import pytest

from abtest import config as cfg


def _build_sessions(rows: list[tuple]) -> pd.DataFrame:
    """Monta uma base no formato bruto a partir de (user_id, 'HH:MM', grupo, converted, duração)."""
    df = pd.DataFrame(
        rows, columns=[cfg.USER_ID, "hora", cfg.GROUP, cfg.CONVERTED, cfg.SESSION_DURATION]
    )
    timestamp = pd.to_datetime("2024-06-01 " + df.pop("hora"))
    return df.assign(
        **{
            cfg.DEVICE: "Desktop",
            cfg.COUNTRY: "Brasil",
            cfg.TIMESTAMP: timestamp,
            cfg.HOUR_OF_DAY: timestamp.dt.hour,
        }
    )[list(cfg.SCHEMA)]


@pytest.fixture
def make_sessions() -> Callable[[list[tuple]], pd.DataFrame]:
    """Fábrica de bases sintéticas no formato bruto (ver `_build_sessions`)."""
    return _build_sessions
