"""`ABTestAnalyzer`: um método por questão do desafio, com resultados em dataclasses imutáveis.

Os resultados são registros planos por grupo, com nomes de campo sem acento, para que uma lista
deles vire diretamente uma tabela (`results_to_frame`) para o notebook e para o dashboard.
"""

from dataclasses import asdict, dataclass
from typing import Literal

import pandas as pd

from abtest import config as cfg
from abtest.preparation import to_user_level
from abtest.stats import wilson_interval

UserView = Literal["todos", "excluir", "primeira_exposicao"]
Unit = Literal["sessao", "usuario_excluir", "usuario_primeira_exposicao"]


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

    def q2(self) -> tuple[DurationSummary, ...]:
        """Tempo de sessão por grupo, condicional à conversão.

        Quem não converte tem duração 0, então a média sobre todas as sessões só repetiria a
        taxa de conversão. Sessões convertidas sem duração ficam fora da métrica.
        """
        converted = self.sessions[self.sessions[cfg.CONVERTED] == 1]
        summaries = []
        for group in cfg.GROUPS:
            in_group = converted[converted[cfg.GROUP] == group]
            duration = in_group[cfg.SESSION_DURATION].dropna()
            summaries.append(
                DurationSummary(
                    grupo=group,
                    n_convertidas=len(in_group),
                    n_com_duracao=len(duration),
                    media=float(duration.mean()),
                    mediana=float(duration.median()),
                    desvio_padrao=float(duration.std()),
                )
            )
        return tuple(summaries)

    def q3(self) -> tuple[ConversionRate, ...]:
        """Taxa de conversão por grupo: por sessão (principal) e por usuário (sensibilidade)."""
        bases = {
            "sessao": self.sessions,
            "usuario_excluir": self.users["excluir"],
            "usuario_primeira_exposicao": self.users["primeira_exposicao"],
        }
        return tuple(
            _conversion_rate(base[base[cfg.GROUP] == group], group, unit)
            for unit, base in bases.items()
            for group in cfg.GROUPS
        )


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
