"""Testes das funções estatísticas contra valores de referência."""

import pytest

from abtest.stats import wilson_interval


def test_wilson_valor_de_referencia() -> None:
    low, high = wilson_interval(50, 100)
    assert (low, high) == pytest.approx((0.4038, 0.5962), abs=1e-4)


def test_wilson_com_zero_sucessos_comeca_em_zero() -> None:
    low, high = wilson_interval(0, 20)
    assert low == pytest.approx(0.0)
    assert 0 < high < 0.2
