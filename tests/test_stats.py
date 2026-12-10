"""Testes das funções estatísticas contra valores de referência e scipy/statsmodels."""

import numpy as np
import pandas as pd
import pytest
from scipy import stats as sps
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize, proportions_ztest

from abtest.stats import (
    bootstrap_diff,
    bootstrap_mean_diff,
    fit_logistic,
    holm_adjust,
    likelihood_ratio_test,
    mann_whitney,
    minimum_detectable_effect,
    odds_ratios,
    srm_test,
    two_proportion_test,
    wilson_interval,
)


def test_wilson_valor_de_referencia() -> None:
    low, high = wilson_interval(50, 100)
    assert (low, high) == pytest.approx((0.4038, 0.5962), abs=1e-4)


def test_wilson_com_zero_sucessos_comeca_em_zero() -> None:
    low, high = wilson_interval(0, 20)
    assert low == pytest.approx(0.0)
    assert 0 < high < 0.2


def test_srm_divisao_exata_nao_rejeita() -> None:
    chi2, p_value = srm_test([500, 500])
    assert chi2 == pytest.approx(0.0)
    assert p_value == pytest.approx(1.0)


def test_srm_confere_com_qui_quadrado_manual() -> None:
    chi2, _ = srm_test([600, 400])
    assert chi2 == pytest.approx((100**2 + 100**2) / 500)


def test_srm_aceita_divisao_desigual_esperada() -> None:
    _, p_value = srm_test([640, 360], expected_split=(0.64, 0.36))
    assert p_value == pytest.approx(1.0)


def test_z_test_confere_com_statsmodels() -> None:
    z, p_value, low, high = two_proportion_test(60, 100, 40, 100)
    z_ref, p_ref = proportions_ztest([60, 40], [100, 100])
    assert (z, p_value) == pytest.approx((z_ref, p_ref))
    assert low < 0.2 < high


def test_z_test_sem_diferenca() -> None:
    z, p_value, low, high = two_proportion_test(30, 100, 30, 100)
    assert z == pytest.approx(0.0)
    assert p_value == pytest.approx(1.0)
    assert low < 0 < high


def test_mde_diminui_com_amostra_maior() -> None:
    small = minimum_detectable_effect(0.15, 200, 200)
    large = minimum_detectable_effect(0.15, 2000, 2000)
    assert 0 < large < small


def test_mde_tem_o_poder_alvo() -> None:
    mde = minimum_detectable_effect(0.15, 800, 1400)
    h = proportion_effectsize(0.15 + mde, 0.15)
    power = NormalIndPower().power(h, nobs1=800, ratio=1400 / 800, alpha=0.05)
    assert power == pytest.approx(0.80, abs=1e-3)


def test_mann_whitney_confere_com_scipy() -> None:
    a, b = [1.0, 2.0, 3.0, 4.0, 5.0], [3.0, 4.0, 5.0, 6.0, 7.0]
    expected = sps.mannwhitneyu(a, b, alternative="two-sided").pvalue
    assert mann_whitney(a, b) == pytest.approx(expected)


def test_bootstrap_reproduzivel_e_cobre_a_diferenca() -> None:
    rng = np.random.default_rng(0)
    a, b = rng.normal(20, 5, 300), rng.normal(12, 5, 300)
    first = bootstrap_mean_diff(a, b, n_resamples=2000)
    second = bootstrap_mean_diff(a, b, n_resamples=2000)
    assert first == second
    diff, low, high = first
    assert diff == pytest.approx(a.mean() - b.mean())
    assert low < 8 < high


def test_holm_confere_com_calculo_manual() -> None:
    # Ordenados: 0,01·3 = 0,03; 0,02·2 = 0,04; 0,04·1 = 0,04 (monotonicidade mantida).
    assert holm_adjust([0.04, 0.01, 0.02]) == pytest.approx([0.04, 0.03, 0.04])


def test_holm_limita_em_um() -> None:
    assert holm_adjust([0.6, 0.7]) == pytest.approx([1.0, 1.0])


@pytest.fixture
def logistic_data() -> pd.DataFrame:
    """5.000 linhas simuladas com odds ratio 3 para `grupo = B` e nenhum efeito de `cor`."""
    rng = np.random.default_rng(1)
    n = 5000
    df = pd.DataFrame({"grupo": rng.choice(["A", "B"], n), "cor": rng.choice(["x", "y"], n)})
    logit = -1 + np.log(3) * (df["grupo"] == "B")
    return df.assign(y=rng.binomial(1, 1 / (1 + np.exp(-logit))))


def test_logistica_recupera_odds_ratio_simulado(logistic_data: pd.DataFrame) -> None:
    table = odds_ratios(fit_logistic(logistic_data, "y ~ C(grupo) + C(cor)")).set_index("termo")
    assert list(table.index) == ["grupo = B", "cor = y"]
    assert table.loc["grupo = B", "ic_inf"] < 3 < table.loc["grupo = B", "ic_sup"]
    assert table.loc["cor = y", "ic_inf"] < 1 < table.loc["cor = y", "ic_sup"]


def test_nome_legivel_de_referencia_e_interacao(logistic_data: pd.DataFrame) -> None:
    model = fit_logistic(logistic_data, 'y ~ C(grupo, Treatment("B")) * C(cor)')
    assert list(odds_ratios(model)["termo"]) == ["grupo = A", "cor = y", "grupo = A × cor = y"]


def test_razao_de_verossimilhanca_sem_interacao_real(logistic_data: pd.DataFrame) -> None:
    full = fit_logistic(logistic_data, "y ~ C(grupo) * C(cor)")
    reduced = fit_logistic(logistic_data, "y ~ C(grupo) + C(cor)")
    assert likelihood_ratio_test(full, reduced) > 0.05


def test_bootstrap_diff_geral_equivale_ao_de_medias() -> None:
    rng = np.random.default_rng(0)
    a, b = rng.normal(20, 5, (300, 1)), rng.normal(12, 5, (300, 1))
    diff, low, high = bootstrap_diff(a, b, lambda rows: rows[:, 0].mean(), n_resamples=2000)
    ref_diff, ref_low, ref_high = bootstrap_mean_diff(a[:, 0], b[:, 0], n_resamples=2000)
    assert diff == pytest.approx(ref_diff)
    assert (low, high) == pytest.approx((ref_low, ref_high), abs=0.3)
