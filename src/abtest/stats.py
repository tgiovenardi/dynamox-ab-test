"""Funções estatísticas usadas pelo `ABTestAnalyzer`.

Cada função recebe números ou arrays e devolve números, sem depender do formato da base.
"""

from statsmodels.stats.proportion import proportion_confint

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
