"""`ABTestAnalyzer`: um método por questão do desafio, com resultados em dataclasses imutáveis.

Os resultados são registros planos por grupo, com nomes de campo sem acento, para que uma lista
deles vire diretamente uma tabela (`results_to_frame`) para o notebook e para o dashboard.
"""

from dataclasses import asdict, dataclass
from typing import Literal

import numpy as np
import pandas as pd

from abtest import config as cfg
from abtest.preparation import to_user_level
from abtest.stats import (
    bootstrap_diff,
    bootstrap_mean_diff,
    cluster_check,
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

UserView = Literal["todos", "excluir", "primeira_exposicao"]
Unit = Literal["sessao", "sessao_sem_contaminados", "usuario_excluir", "usuario_primeira_exposicao"]
TimeGrain = Literal["hora", "periodo"]


@dataclass(frozen=True)
class SRMResult:
    """Teste de *sample ratio mismatch* numa unidade de análise, contra a divisão de referência.

    A divisão planejada não é conhecida: `config.EXPECTED_SPLIT` é uma hipótese de referência.

    Attributes:
        srm_detectado: p-valor abaixo de `config.ALPHA`.
        alerta: p-valor abaixo de `config.SRM_ALPHA`.
    """

    n_nivel_0: int
    n_nivel_1: int
    proporcao_observada_nivel_0: float
    proporcao_esperada_nivel_0: float
    qui2: float
    p_valor: float
    srm_detectado: bool
    n_esperado_nivel_0: float
    n_esperado_nivel_1: float
    alerta: bool


@dataclass(frozen=True)
class UserAccess:
    """Q1: usuários únicos expostos a um grupo e quantos deles acessaram a página.

    Attributes:
        visao: regra de contagem dos `user_id` presentes nos dois grupos.
            "todos" conta o id em cada grupo em que aparece (os totais se sobrepõem);
            "excluir" e "primeira_exposicao" seguem `to_user_level` (sem sobreposição).
    """

    grupo: str
    visao: UserView
    usuarios_expostos: int
    usuarios_acessaram: int
    proporcao: float


@dataclass(frozen=True)
class DurationSummary:
    """Q2: tempo de sessão (s) entre sessões convertidas com duração registrada."""

    grupo: str
    n_convertidas: int
    n_com_duracao: int
    media: float
    mediana: float
    desvio_padrao: float
    p25: float
    p75: float


@dataclass(frozen=True)
class DurationResult:
    """Q2: resumo por grupo e comparação Nível 0 − Nível 1 do tempo entre convertidos.

    Attributes:
        diferenca_media: média do Nível 0 menos média do Nível 1 (s), com IC por bootstrap.
        diferenca_mediana: mediana do Nível 0 menos a do Nível 1 (s), com IC por bootstrap.
        p_mann_whitney: p-valor bilateral do Mann-Whitney U (compara as distribuições sem
            supor normalidade; a duração é multimodal).
    """

    por_grupo: tuple[DurationSummary, ...]
    diferenca_media: float
    ic_inf: float
    ic_sup: float
    p_mann_whitney: float
    diferenca_mediana: float
    ic_mediana_inf: float
    ic_mediana_sup: float


@dataclass(frozen=True)
class ConversionRate:
    """Q3: taxa de conversão de um grupo numa unidade de análise, com IC de Wilson."""

    grupo: str
    unidade: Unit
    n: int
    conversoes: int
    taxa_conversao: float
    ic_inf: float
    ic_sup: float


@dataclass(frozen=True)
class ProportionTestResult:
    """Q4: comparação da taxa de conversão entre os grupos numa unidade de análise.

    A diferença é Nível 0 − Nível 1 (pontos de proporção) e o lift é relativo ao Nível 1.

    Attributes:
        mde: menor aumento absoluto sobre a taxa do Nível 1 detectável com poder
            `config.POWER`, dados os tamanhos dos grupos.
    """

    unidade: Unit
    n_nivel_0: int
    conversoes_nivel_0: int
    n_nivel_1: int
    conversoes_nivel_1: int
    taxa_nivel_0: float
    taxa_nivel_1: float
    diferenca: float
    ic_inf: float
    ic_sup: float
    lift_relativo: float
    z: float
    p_valor: float
    mde: float
    significativo: bool


@dataclass(frozen=True)
class SegmentTest:
    """Q5: comparação Nível 0 − Nível 1 dentro de um segmento (um device ou um país).

    Attributes:
        p_ajustado: p-valor corrigido por Holm sobre todos os segmentos testados juntos.
        proporcao_nivel_0: fração das sessões do segmento alocadas ao Nível 0.
        p_srm: p-valor do teste de SRM no segmento (sem correção), para ver se o
            desbalanceamento em relação à referência também aparece nele.
    """

    dimensao: str
    segmento: str
    n_nivel_0: int
    conversoes_nivel_0: int
    n_nivel_1: int
    conversoes_nivel_1: int
    taxa_nivel_0: float
    taxa_nivel_1: float
    diferenca: float
    ic_inf: float
    ic_sup: float
    p_valor: float
    p_ajustado: float
    significativo: bool
    proporcao_nivel_0: float
    p_srm: float


@dataclass(frozen=True)
class OddsRatio:
    """Q5: odds ratio de um termo da regressão logística, com IC e p-valor."""

    termo: str
    odds_ratio: float
    ic_inf: float
    ic_sup: float
    p_valor: float


@dataclass(frozen=True)
class LogisticResult:
    """Q5: regressão logística da conversão por sessão.

    Attributes:
        odds_ratios: termos do modelo sem interação (grupo + device + país + período), com o
            Nível 1 como referência do grupo.
        p_interacao_grupo_device: teste da razão de verossimilhança da interação grupo × device;
            p alto indica que não se detectou variação do efeito entre devices, o que não
            demonstra que os efeitos sejam iguais.
        p_interacao_grupo_pais: o mesmo teste para a interação grupo × país.
        p_interacao_grupo_periodo: o mesmo teste para a interação grupo × período do dia.
    """

    odds_ratios: tuple[OddsRatio, ...]
    p_interacao_grupo_device: float
    p_interacao_grupo_pais: float
    p_interacao_grupo_periodo: float


@dataclass(frozen=True)
class TimeRate:
    """Q6: taxa de conversão de um grupo numa faixa do dia (uma hora ou um período)."""

    granularidade: TimeGrain
    faixa: str
    grupo: str
    n: int
    conversoes: int
    taxa_conversao: float
    ic_inf: float
    ic_sup: float


@dataclass(frozen=True)
class CumulativeRate:
    """Q6: taxa de conversão acumulada de um grupo do início do dia até o fim de uma hora."""

    hora: int
    grupo: str
    sessoes_acumuladas: int
    conversoes_acumuladas: int
    taxa_acumulada: float


@dataclass(frozen=True)
class CumulativeDifference:
    """Q6: diferença Nível 0 − Nível 1 acumulada até o fim de uma hora, com IC de Newcombe."""

    hora: int
    diferenca: float
    ic_inf: float
    ic_sup: float


@dataclass(frozen=True)
class ClusterCheck:
    """Erro-padrão da diferença de taxas sem agrupar e agrupado por `user_id`."""

    unidade: Unit
    erro_padrao: float
    erro_padrao_agrupado: float
    p_valor_agrupado: float


@dataclass(frozen=True)
class TimeResult:
    """Q6: comportamento ao longo do dia.

    Attributes:
        taxas: conversão por hora e por período, por grupo, com IC de Wilson.
        acumulada: taxa acumulada hora a hora. É uma leitura retrospectiva do dia observado,
            que não demonstra estabilidade em outros dias nem serve como regra de parada.
        periodos: diferença Nível 0 − Nível 1 em cada período, com correção de Holm.
    """

    taxas: tuple[TimeRate, ...]
    acumulada: tuple[CumulativeRate, ...]
    periodos: tuple[SegmentTest, ...]
    diferenca_acumulada: tuple[CumulativeDifference, ...]


@dataclass(frozen=True)
class GroupEngagement:
    """Q5: engajamento esperado de um grupo, em segundos na página por sessão."""

    grupo: str
    taxa_conversao: float
    duracao_media: float
    engajamento_esperado: float


@dataclass(frozen=True)
class EngagementResult:
    """Q5: engajamento esperado por grupo e diferença Nível 0 − Nível 1 (IC por bootstrap).

    O engajamento esperado é taxa de conversão × duração média entre convertidos: junta
    "quantos chegam" e "quanto ficam" num único número por sessão exposta. É uma estimativa,
    que supõe que os acessos sem duração registrada se comportam como os observados; não é a
    média observada de duração por sessão.
    """

    por_grupo: tuple[GroupEngagement, ...]
    diferenca: float
    ic_inf: float
    ic_sup: float


@dataclass(frozen=True)
class SegmentsResult:
    """Q5: insights para otimizar a navegação.

    Attributes:
        segmentos: diferença por device e país, com Holm e SRM por segmento.
        logistica: efeito do grupo ajustado por covariáveis e teste de interação com device.
        engajamento: engajamento esperado por grupo.
    """

    segmentos: tuple[SegmentTest, ...]
    logistica: LogisticResult
    engajamento: EngagementResult


def results_to_frame(results: tuple) -> pd.DataFrame:
    """Converte uma tupla de resultados (dataclasses) numa tabela, uma linha por registro."""
    return pd.DataFrame([asdict(r) for r in results])


class ABTestAnalyzer:
    """Responde às questões do teste A/B a partir da base limpa por sessão.

    Args:
        sessions: saída de `prepare(...).sessions`, uma linha por sessão.
    """

    def __init__(self, sessions: pd.DataFrame) -> None:
        self.sessions = sessions
        self.users = {
            "excluir": to_user_level(sessions, "excluir"),
            "primeira_exposicao": to_user_level(sessions, "primeira_exposicao"),
        }
        self._conversion_bases: dict[Unit, pd.DataFrame] = {
            "sessao": sessions,
            "sessao_sem_contaminados": sessions[~sessions[cfg.CONTAMINATED]],
            "usuario_excluir": self.users["excluir"],
            "usuario_primeira_exposicao": self.users["primeira_exposicao"],
        }

    def srm(self, unit: Unit = "sessao") -> SRMResult:
        """Compara a divisão observada entre os grupos com `config.EXPECTED_SPLIT`.

        A análise principal é por sessão (a unidade de sorteio não é documentada); as demais
        unidades mostram se a divisão muda com o tratamento dado aos `user_id` repetidos.
        """
        counts = self._conversion_bases[unit][cfg.GROUP].value_counts()
        n0, n1 = int(counts.get(cfg.LEVEL_0, 0)), int(counts.get(cfg.LEVEL_1, 0))
        chi2, p_value = srm_test([n0, n1])
        return SRMResult(
            n_nivel_0=n0,
            n_nivel_1=n1,
            proporcao_observada_nivel_0=n0 / (n0 + n1),
            proporcao_esperada_nivel_0=cfg.EXPECTED_SPLIT[0],
            qui2=chi2,
            p_valor=p_value,
            srm_detectado=p_value < cfg.ALPHA,
            n_esperado_nivel_0=(n0 + n1) * cfg.EXPECTED_SPLIT[0],
            n_esperado_nivel_1=(n0 + n1) * cfg.EXPECTED_SPLIT[1],
            alerta=p_value < cfg.SRM_ALPHA,
        )

    def cluster_checks(self) -> tuple[ClusterCheck, ...]:
        """Confere, nas unidades por sessão, se a correlação por usuário muda o erro-padrão."""
        checks = []
        for unit in ("sessao", "sessao_sem_contaminados"):
            base = self._conversion_bases[unit]
            naive, grouped, p_value = cluster_check(
                base[cfg.CONVERTED].to_numpy(dtype=float),
                (base[cfg.GROUP] == cfg.LEVEL_0).to_numpy(),
                base[cfg.USER_ID].to_numpy(),
            )
            checks.append(ClusterCheck(unit, naive, grouped, p_value))
        return tuple(checks)

    def q1(self) -> tuple[UserAccess, ...]:
        """Usuários únicos que acessaram a página, por grupo, nas três regras de contagem.

        A contagem absoluta favorece o grupo com mais exposição (a divisão não é 50/50), por
        isso cada registro traz também a proporção de usuários expostos que acessaram.
        """
        converted = self.sessions[self.sessions[cfg.CONVERTED] == 1]
        overlapping = pd.DataFrame(
            {
                "expostos": self.sessions.groupby(cfg.GROUP)[cfg.USER_ID].nunique(),
                "acessaram": converted.groupby(cfg.GROUP)[cfg.USER_ID].nunique(),
            }
        ).fillna(0)
        views = {"todos": overlapping} | {
            name: users.groupby(cfg.GROUP).agg(
                expostos=(cfg.USER_ID, "size"), acessaram=(cfg.CONVERTED, "sum")
            )
            for name, users in self.users.items()
        }
        return tuple(
            UserAccess(
                grupo=group,
                visao=view,
                usuarios_expostos=int(table.loc[group, "expostos"]),
                usuarios_acessaram=int(table.loc[group, "acessaram"]),
                proporcao=float(table.loc[group, "acessaram"] / table.loc[group, "expostos"]),
            )
            for view, table in views.items()
            for group in cfg.GROUPS
        )

    def q2(self) -> DurationResult:
        """Tempo de sessão por grupo, condicional à conversão, e comparação entre os grupos.

        A média condicional isola o tempo de quem chegou à página. A média sobre todas as
        sessões, com zeros para quem não acessou, é outra métrica: combina frequência de acesso
        e duração após o acesso. Sessões convertidas sem duração ficam fora.
        """
        converted = self.sessions[self.sessions[cfg.CONVERTED] == 1]
        by_group = {group: converted[converted[cfg.GROUP] == group] for group in cfg.GROUPS}
        durations = {group: df[cfg.SESSION_DURATION].dropna() for group, df in by_group.items()}
        summaries = tuple(
            DurationSummary(
                grupo=group,
                n_convertidas=len(by_group[group]),
                n_com_duracao=len(duration),
                media=float(duration.mean()),
                mediana=float(duration.median()),
                desvio_padrao=float(duration.std()),
                p25=float(duration.quantile(0.25)),
                p75=float(duration.quantile(0.75)),
            )
            for group, duration in durations.items()
        )
        level_0, level_1 = durations[cfg.LEVEL_0], durations[cfg.LEVEL_1]
        diff, low, high = bootstrap_mean_diff(level_0, level_1)
        median_diff, median_low, median_high = bootstrap_diff(
            level_0.to_numpy(), level_1.to_numpy(), np.median
        )
        return DurationResult(
            por_grupo=summaries,
            diferenca_media=diff,
            ic_inf=low,
            ic_sup=high,
            p_mann_whitney=mann_whitney(level_0, level_1),
            diferenca_mediana=median_diff,
            ic_mediana_inf=median_low,
            ic_mediana_sup=median_high,
        )

    def q3(self) -> tuple[ConversionRate, ...]:
        """Taxa de conversão por grupo: por sessão (principal) e por usuário (sensibilidade)."""
        return tuple(
            _conversion_rate(base[base[cfg.GROUP] == group], group, unit)
            for unit, base in self._conversion_bases.items()
            for group in cfg.GROUPS
        )

    def segments(
        self, dimensions: tuple[str, ...] = (cfg.DEVICE, cfg.COUNTRY)
    ) -> tuple[SegmentTest, ...]:
        """Diferença de conversão por segmento, com correção de Holm sobre todos os segmentos.

        Todos os segmentos de todas as dimensões formam uma única família de testes: quanto
        mais recortes, maior a chance de um falso positivo, e o Holm compensa isso. Segmentos
        sem sessões em um dos grupos ficam de fora, pois não há o que comparar.
        """
        raw = []
        for dimension in dimensions:
            for segment, df in self.sessions.groupby(dimension, observed=True):
                n0, c0, n1, c1 = _group_counts(df)
                if n0 == 0 or n1 == 0:
                    continue
                _, p_value, low, high = two_proportion_test(c0, n0, c1, n1)
                _, p_srm = srm_test([n0, n1])
                raw.append((dimension, str(segment), n0, c0, n1, c1, low, high, p_value, p_srm))

        adjusted = holm_adjust([row[8] for row in raw])
        return tuple(
            SegmentTest(
                dimensao=dimension,
                segmento=segment,
                n_nivel_0=n0,
                conversoes_nivel_0=c0,
                n_nivel_1=n1,
                conversoes_nivel_1=c1,
                taxa_nivel_0=c0 / n0,
                taxa_nivel_1=c1 / n1,
                diferenca=c0 / n0 - c1 / n1,
                ic_inf=low,
                ic_sup=high,
                p_valor=p_value,
                p_ajustado=p_adj,
                significativo=p_adj < cfg.ALPHA,
                proporcao_nivel_0=n0 / (n0 + n1),
                p_srm=p_srm,
            )
            for (dimension, segment, n0, c0, n1, c1, low, high, p_value, p_srm), p_adj in zip(
                raw, adjusted, strict=True
            )
        )

    def logistic(self) -> LogisticResult:
        """Efeito do grupo controlando device, país e período, e heterogeneidade do efeito.

        Um efeito ajustado muito diferente do bruto indicaria confundimento pela composição dos
        grupos nessas covariáveis. A proximidade não descarta fatores não observados.
        """
        group = f'C({cfg.GROUP}, Treatment("{cfg.LEVEL_1}"))'
        covariates = f"C({cfg.COUNTRY}) + C({cfg.PERIOD})"
        additive = fit_logistic(
            self.sessions, f"{cfg.CONVERTED} ~ {group} + C({cfg.DEVICE}) + {covariates}"
        )

        def interaction_p_value(column: str) -> float:
            others = " + ".join(
                f"C({name})" for name in (cfg.DEVICE, cfg.COUNTRY, cfg.PERIOD) if name != column
            )
            formula = f"{cfg.CONVERTED} ~ {group} * C({column}) + {others}"
            return likelihood_ratio_test(fit_logistic(self.sessions, formula), additive)

        return LogisticResult(
            odds_ratios=tuple(OddsRatio(**row) for row in odds_ratios(additive).to_dict("records")),
            p_interacao_grupo_device=interaction_p_value(cfg.DEVICE),
            p_interacao_grupo_pais=interaction_p_value(cfg.COUNTRY),
            p_interacao_grupo_periodo=interaction_p_value(cfg.PERIOD),
        )

    def engagement(self) -> EngagementResult:
        """Engajamento esperado (s por sessão) por grupo e diferença com IC por bootstrap.

        Sessões convertidas sem duração contam na taxa, mas não na duração média.
        """
        arrays = {
            group: df[[cfg.CONVERTED, cfg.SESSION_DURATION]].to_numpy(dtype=float)
            for group, df in self.sessions.groupby(cfg.GROUP)
        }
        por_grupo = tuple(
            GroupEngagement(
                grupo=group,
                taxa_conversao=float(arrays[group][:, 0].mean()),
                duracao_media=_mean_converted_duration(arrays[group]),
                engajamento_esperado=_expected_engagement(arrays[group]),
            )
            for group in cfg.GROUPS
        )
        diff, low, high = bootstrap_diff(
            arrays[cfg.LEVEL_0], arrays[cfg.LEVEL_1], _expected_engagement
        )
        return EngagementResult(por_grupo=por_grupo, diferenca=diff, ic_inf=low, ic_sup=high)

    def q5(self) -> SegmentsResult:
        """Insights para a navegação: segmentos, modelo ajustado e engajamento esperado."""
        return SegmentsResult(
            segmentos=self.segments(),
            logistica=self.logistic(),
            engajamento=self.engagement(),
        )

    def q6(self) -> TimeResult:
        """Conversão ao longo do dia: por hora, por período e acumulada, por grupo.

        A base cobre um único dia, então a análise é intradiária. Por hora o n é pequeno
        (25–87 sessões por grupo); os períodos de 6 h dão estimativas mais estáveis.
        """
        taxas = tuple(
            _time_rate(df, grain, faixa, group)
            for grain, column in (("hora", cfg.HOUR_OF_DAY), ("periodo", cfg.PERIOD))
            for (faixa, group), df in self.sessions.groupby([column, cfg.GROUP], observed=True)
        )
        hourly = (
            self.sessions.groupby([cfg.GROUP, cfg.HOUR_OF_DAY])[cfg.CONVERTED]
            .agg(["size", "sum"])
            .groupby(level=cfg.GROUP)
            .cumsum()
        )
        acumulada = tuple(
            CumulativeRate(
                hora=int(hour),
                grupo=group,
                sessoes_acumuladas=int(row["size"]),
                conversoes_acumuladas=int(row["sum"]),
                taxa_acumulada=row["sum"] / row["size"],
            )
            for (group, hour), row in hourly.iterrows()
        )
        differences = []
        for hour in sorted(self.sessions[cfg.HOUR_OF_DAY].unique()):
            n0, c0, n1, c1 = _group_counts(self.sessions[self.sessions[cfg.HOUR_OF_DAY] <= hour])
            if n0 == 0 or n1 == 0:
                continue
            _, _, low, high = two_proportion_test(c0, n0, c1, n1)
            differences.append(CumulativeDifference(int(hour), c0 / n0 - c1 / n1, low, high))
        return TimeResult(
            taxas=taxas,
            acumulada=acumulada,
            periodos=self.segments((cfg.PERIOD,)),
            diferenca_acumulada=tuple(differences),
        )

    def q4(self) -> tuple[ProportionTestResult, ...]:
        """Significância da diferença de conversão, por sessão e nas duas visões por usuário.

        A sessão é a análise principal; as visões por usuário mostram se a conclusão depende
        de como os `user_id` presentes nos dois grupos são tratados.
        """
        return tuple(_proportion_test(base, unit) for unit, base in self._conversion_bases.items())


def _conversion_rate(df: pd.DataFrame, group: str, unit: Unit) -> ConversionRate:
    """Taxa de conversão e IC de Wilson de uma base já filtrada para um grupo."""
    n, conversions = len(df), int(df[cfg.CONVERTED].sum())
    low, high = wilson_interval(conversions, n)
    return ConversionRate(
        grupo=group,
        unidade=unit,
        n=n,
        conversoes=conversions,
        taxa_conversao=conversions / n,
        ic_inf=low,
        ic_sup=high,
    )


def _time_rate(df: pd.DataFrame, grain: TimeGrain, faixa, group: str) -> TimeRate:
    """Taxa de conversão e IC de Wilson de um grupo numa faixa do dia."""
    n, conversions = len(df), int(df[cfg.CONVERTED].sum())
    low, high = wilson_interval(conversions, n)
    label = f"{faixa:02d}h" if grain == "hora" else str(faixa)
    return TimeRate(
        granularidade=grain,
        faixa=label,
        grupo=group,
        n=n,
        conversoes=conversions,
        taxa_conversao=conversions / n,
        ic_inf=low,
        ic_sup=high,
    )


def _mean_converted_duration(rows: np.ndarray) -> float:
    """Duração média das sessões convertidas com duração; colunas: (converted, duração).

    Devolve NaN se não houver nenhuma duração registrada entre os convertidos.
    """
    durations = rows[rows[:, 0] == 1, 1]
    durations = durations[~np.isnan(durations)]
    return float(durations.mean()) if len(durations) else float("nan")


def _expected_engagement(rows: np.ndarray) -> float:
    """Taxa de conversão × duração média entre convertidos; colunas: (converted, duração)."""
    return float(rows[:, 0].mean()) * _mean_converted_duration(rows)


def _group_counts(df: pd.DataFrame) -> tuple[int, int, int, int]:
    """Sessões e conversões de cada grupo: (n Nível 0, conv. Nível 0, n Nível 1, conv. Nível 1)."""
    counts = (
        df.groupby(cfg.GROUP)[cfg.CONVERTED].agg(["size", "sum"]).reindex(cfg.GROUPS, fill_value=0)
    )
    n0, c0 = (int(v) for v in counts.loc[cfg.LEVEL_0])
    n1, c1 = (int(v) for v in counts.loc[cfg.LEVEL_1])
    return n0, c0, n1, c1


def _proportion_test(df: pd.DataFrame, unit: Unit) -> ProportionTestResult:
    """Z-test de duas proporções, IC da diferença, lift e MDE entre Nível 0 e Nível 1."""
    n0, c0, n1, c1 = _group_counts(df)
    z, p_value, low, high = two_proportion_test(c0, n0, c1, n1)
    rate_0, rate_1 = c0 / n0, c1 / n1
    return ProportionTestResult(
        unidade=unit,
        n_nivel_0=n0,
        conversoes_nivel_0=c0,
        n_nivel_1=n1,
        conversoes_nivel_1=c1,
        taxa_nivel_0=rate_0,
        taxa_nivel_1=rate_1,
        diferenca=rate_0 - rate_1,
        ic_inf=low,
        ic_sup=high,
        lift_relativo=(rate_0 - rate_1) / rate_1 if rate_1 > 0 else float("nan"),
        z=z,
        p_valor=p_value,
        mde=minimum_detectable_effect(rate_1, n1, n0),
        significativo=p_value < cfg.ALPHA,
    )
