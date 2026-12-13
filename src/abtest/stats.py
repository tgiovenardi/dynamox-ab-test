"""Funções estatísticas usadas pelo `ABTestAnalyzer`.

Os testes recebem números ou arrays e devolvem números, sem depender do formato da base; a
regressão logística recebe a base e uma fórmula. Os testes são bilaterais e usam
`config.ALPHA` por padrão.
"""

import math
import re
from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats as sps
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportion_confint,
    proportions_ztest,
)

from abtest import config as cfg


def wilson_interval(successes: int, n: int, alpha: float = cfg.ALPHA) -> tuple[float, float]:
    """Intervalo de confiança de Wilson para uma proporção.

    Preferido ao intervalo normal (Wald) por manter a cobertura em taxas baixas e amostras
    pequenas, como nos segmentos do Nível 1.

    Returns:
        Limites inferior e superior do intervalo com confiança `1 - alpha`.
    """
    low, high = proportion_confint(successes, n, alpha=alpha, method="wilson")
    return float(low), float(high)


def srm_test(
    counts: Sequence[int], expected_split: Sequence[float] = cfg.EXPECTED_SPLIT
) -> tuple[float, float]:
    """Teste de *sample ratio mismatch*: qui-quadrado de aderência à divisão esperada.

    Um p-valor baixo indica que a divisão observada é incompatível com a referência usada.
    Sem a divisão planejada, isso não basta para diagnosticar falha de alocação ou de coleta.

    Returns:
        Estatística qui-quadrado e p-valor.
    """
    total = sum(counts)
    expected = [total * share for share in expected_split]
    chi2, p_value = sps.chisquare(counts, f_exp=expected)
    return float(chi2), float(p_value)


def two_proportion_test(
    successes_a: int, n_a: int, successes_b: int, n_b: int, alpha: float = cfg.ALPHA
) -> tuple[float, float, float, float]:
    """Z-test de duas proporções (variância agrupada) e IC da diferença `p_a - p_b`.

    O IC usa o método de Newcombe (baseado em Wilson), mais estável que o de Wald quando
    uma das taxas é baixa.

    Returns:
        Estatística z, p-valor, limite inferior e limite superior do IC da diferença.
    """
    z, p_value = proportions_ztest([successes_a, successes_b], [n_a, n_b])
    low, high = confint_proportions_2indep(
        successes_a, n_a, successes_b, n_b, method="newcomb", alpha=alpha
    )
    return float(z), float(p_value), float(low), float(high)


def cluster_check(
    outcome: np.ndarray, group_a: np.ndarray, clusters: np.ndarray
) -> tuple[float, float, float]:
    """Erro-padrão da diferença de proporções sem agrupar e agrupado por usuário.

    O agrupado é o erro robusto por cluster da regressão linear `conversão ~ grupo`, cujo
    coeficiente é a própria diferença de taxas; considera que sessões de um mesmo usuário
    podem ser correlacionadas, inclusive entre grupos.

    Returns:
        Erro-padrão sem agrupar, erro-padrão agrupado e p-valor com o erro agrupado.
    """
    a, b = outcome[group_a], outcome[~group_a]
    naive = math.sqrt(a.mean() * (1 - a.mean()) / len(a) + b.mean() * (1 - b.mean()) / len(b))
    frame = pd.DataFrame({"y": outcome.astype(float), "a": group_a.astype(float)})
    model = smf.ols("y ~ a", frame).fit(cov_type="cluster", cov_kwds={"groups": clusters})
    return float(naive), float(model.bse["a"]), float(model.pvalues["a"])


def minimum_detectable_effect(
    p_base: float,
    n_base: int,
    n_other: int,
    alpha: float = cfg.ALPHA,
    power: float = cfg.POWER,
) -> float:
    """Menor aumento absoluto sobre `p_base` detectável com o poder e os tamanhos dados.

    Resolve o tamanho de efeito de Cohen (h) para um teste bilateral e converte de volta para
    diferença de proporções. Indica se o teste tinha tamanho suficiente para efeitos
    relevantes, sem recorrer ao "poder observado", que só reexpressa o p-valor.
    """
    h = NormalIndPower().solve_power(
        effect_size=None, nobs1=n_base, ratio=n_other / n_base, alpha=alpha, power=power
    )
    p_detectable = math.sin(math.asin(math.sqrt(p_base)) + h / 2) ** 2
    return p_detectable - p_base


def mann_whitney(a: Sequence[float], b: Sequence[float]) -> float:
    """P-valor bilateral do teste de Mann-Whitney U (não assume normalidade)."""
    return float(sps.mannwhitneyu(a, b, alternative="two-sided").pvalue)


def bootstrap_mean_diff(
    a: Sequence[float],
    b: Sequence[float],
    alpha: float = cfg.ALPHA,
    n_resamples: int = cfg.N_BOOTSTRAP,
    seed: int = cfg.RANDOM_SEED,
) -> tuple[float, float, float]:
    """Diferença de médias `mean(a) - mean(b)` com IC percentil por bootstrap.

    Cada grupo é reamostrado com reposição de forma independente. A semente fixa torna o
    resultado reproduzível.

    Returns:
        Diferença observada, limite inferior e limite superior do IC.
    """
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    rng = np.random.default_rng(seed)
    means_a = rng.choice(a, size=(n_resamples, len(a))).mean(axis=1)
    means_b = rng.choice(b, size=(n_resamples, len(b))).mean(axis=1)
    low, high = np.quantile(means_a - means_b, [alpha / 2, 1 - alpha / 2])
    return float(a.mean() - b.mean()), float(low), float(high)


def holm_adjust(p_values: Sequence[float]) -> list[float]:
    """P-valores ajustados pelo método de Holm para múltiplas comparações.

    Controla a probabilidade de ao menos um falso positivo na família de testes (FWER), como
    Bonferroni, mas é menos conservador: o menor p-valor é multiplicado por m, o seguinte por
    m − 1, e assim por diante, mantendo a ordem.
    """
    return [float(p) for p in multipletests(p_values, method="holm")[1]]


def bootstrap_diff(
    a: np.ndarray,
    b: np.ndarray,
    statistic: Callable[[np.ndarray], float],
    alpha: float = cfg.ALPHA,
    n_resamples: int = cfg.N_BOOTSTRAP,
    seed: int = cfg.RANDOM_SEED,
) -> tuple[float, float, float]:
    """Diferença `statistic(a) - statistic(b)` com IC percentil por bootstrap.

    Versão geral de `bootstrap_mean_diff` para estatísticas que dependem de mais de uma coluna:
    cada linha de `a` e `b` é uma observação, reamostrada inteira com reposição. Reamostragens
    em que a estatística não é definida (NaN) ficam fora do IC.

    Returns:
        Diferença observada, limite inferior e limite superior do IC.
    """
    rng = np.random.default_rng(seed)
    diffs = np.array(
        [
            statistic(a[rng.integers(0, len(a), len(a))])
            - statistic(b[rng.integers(0, len(b), len(b))])
            for _ in range(n_resamples)
        ]
    )
    low, high = np.nanquantile(diffs, [alpha / 2, 1 - alpha / 2])
    return float(statistic(a) - statistic(b)), float(low), float(high)


def fit_logistic(df: pd.DataFrame, formula: str):
    """Ajusta uma regressão logística (máxima verossimilhança) com uma fórmula estilo R."""
    return smf.logit(formula, df).fit(disp=0)


def odds_ratios(model, alpha: float = cfg.ALPHA) -> pd.DataFrame:
    """Odds ratios, IC e p-valores de cada termo do modelo, sem o intercepto.

    O odds ratio é `exp(coeficiente)`: quantas vezes as chances de conversão (p / (1 − p)) se
    multiplicam em relação à categoria de referência, com as demais variáveis fixas.
    """
    ci = np.exp(model.conf_int(alpha=alpha))
    table = pd.DataFrame(
        {
            "termo": [_readable_term(name) for name in model.params.index],
            "odds_ratio": np.exp(model.params).to_numpy(),
            "ic_inf": ci[0].to_numpy(),
            "ic_sup": ci[1].to_numpy(),
            "p_valor": model.pvalues.to_numpy(),
        }
    )
    return table[model.params.index != "Intercept"].reset_index(drop=True)


def likelihood_ratio_test(full, reduced) -> float:
    """P-valor do teste da razão de verossimilhança entre dois modelos aninhados.

    Testa se os termos a mais no modelo completo (por exemplo, uma interação) melhoram o
    ajuste além do esperado ao acaso.
    """
    statistic = 2 * (full.llf - reduced.llf)
    return float(sps.chi2.sf(statistic, full.df_model - reduced.df_model))


def _readable_term(name: str) -> str:
    """Converte o nome do termo gerado pela fórmula em `variavel = categoria`.

    Ex.: `C(device)[T.Tablet]` vira `device = Tablet`; interações são unidas por ` × `.
    """
    parts = [
        re.sub(r"C\((\w+)(?:, [^)]*\))?\)\[T\.(.+)\]", r"\1 = \2", part) for part in name.split(":")
    ]
    return " × ".join(parts)
