"""Preparação da base: limpeza e features derivadas, sempre com funções puras.

Cada função recebe um DataFrame e devolve um novo, sem alterar a entrada. `prepare` encadeia
os passos e registra quantas linhas cada um removeu (relatório de qualidade de dados).

Decisões:
- Duplicatas exatas são removidas.
- Quase-duplicatas (mesma sessão registrada duas vezes, divergindo só na duração) viram uma
  única sessão com duração nula: a conversão é certa, a duração não.
- A unidade principal é a sessão. O `user_id` não se comporta como identificador de uma pessoa
  (muda de país, device e grupo entre sessões como se fosse sorteado), então a "contaminação"
  é só marcada. A visão por usuário fica em `to_user_level`, usada como sensibilidade.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from abtest import config as cfg

UserStrategy = Literal["excluir", "primeira_exposicao"]

# Colunas que identificam uma sessão; em quase-duplicatas, só `session_duration` difere.
_SESSION_KEY = [col for col in cfg.SCHEMA if col != cfg.SESSION_DURATION]


@dataclass(frozen=True)
class PreparedData:
    """Resultado da preparação: base por sessão e relatório de qualidade de dados."""

    sessions: pd.DataFrame
    quality: pd.DataFrame


# --- Limpeza ------------------------------------------------------------------------------


def remove_exact_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Remove linhas idênticas em todas as colunas, mantendo a primeira ocorrência."""
    return df.drop_duplicates(ignore_index=True)


def resolve_near_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Une registros da mesma sessão que divergem só na duração, anulando essa duração.

    Não há como saber qual das durações é a correta, então a sessão é mantida (a conversão
    é a mesma nos dois registros) e a duração fica de fora da métrica de tempo.
    """
    conflicting = df.duplicated(_SESSION_KEY, keep=False)
    return df.assign(
        **{cfg.SESSION_DURATION: df[cfg.SESSION_DURATION].mask(conflicting)}
    ).drop_duplicates(_SESSION_KEY, ignore_index=True)


def flag_contaminated(df: pd.DataFrame) -> pd.DataFrame:
    """Marca as sessões de `user_id` que aparecem nos dois grupos do teste."""
    n_groups = df.groupby(cfg.USER_ID)[cfg.GROUP].transform("nunique")
    return df.assign(**{cfg.CONTAMINATED: n_groups > 1})


# --- Features -----------------------------------------------------------------------------


def add_period(df: pd.DataFrame) -> pd.DataFrame:
    """Adiciona o período do dia (madrugada, manhã, tarde, noite) a partir da hora."""
    period = pd.cut(
        df[cfg.HOUR_OF_DAY], bins=cfg.PERIOD_BINS, labels=cfg.PERIOD_LABELS, right=False
    )
    return df.assign(**{cfg.PERIOD: period})


def add_duration_profile(df: pd.DataFrame) -> pd.DataFrame:
    """Adiciona o perfil de duração (curto, médio, longo); nulo se não converteu ou sem duração."""
    duration = df[cfg.SESSION_DURATION].where(df[cfg.CONVERTED] == 1)
    profile = pd.cut(
        duration,
        bins=cfg.DURATION_PROFILE_BINS,
        labels=cfg.DURATION_PROFILE_LABELS,
        right=False,
    )
    return df.assign(**{cfg.DURATION_PROFILE: profile})


# --- Pipeline -----------------------------------------------------------------------------


def prepare(raw: pd.DataFrame) -> PreparedData:
    """Aplica limpeza e features à base bruta (já validada) e registra cada passo."""
    deduplicated = remove_exact_duplicates(raw)
    resolved = resolve_near_duplicates(deduplicated)
    sessions = resolved.pipe(flag_contaminated).pipe(add_period).pipe(add_duration_profile)

    contaminated_rows = sessions[sessions[cfg.CONTAMINATED]]
    contaminated_users = contaminated_rows[cfg.USER_ID].nunique()
    null_durations = int(resolved[cfg.SESSION_DURATION].isna().sum())
    null_durations_raw = int(raw[cfg.SESSION_DURATION].isna().sum())
    null_durations_after_exact = int(deduplicated[cfg.SESSION_DURATION].isna().sum())
    quality = pd.DataFrame(
        [
            ("base bruta", len(raw), len(raw), "arquivo original"),
            ("duplicatas exatas", len(raw), len(deduplicated), "linhas idênticas removidas"),
            (
                "quase-duplicatas",
                len(deduplicated),
                len(resolved),
                "mesma sessão com duas durações: mantida uma, com duração nula",
            ),
            (
                "duração nula",
                len(resolved),
                len(resolved),
                f"{null_durations} sessões sem duração, fora da métrica de tempo: "
                f"{null_durations_after_exact} nulas na base original (de {null_durations_raw}, "
                "as demais estavam em duplicatas exatas) e "
                f"{null_durations - null_durations_after_exact} de quase-duplicatas",
            ),
            (
                "user_id nos dois grupos",
                len(resolved),
                len(resolved),
                f"{contaminated_users} ids ({len(contaminated_rows)} sessões) marcados; removidos "
                "só na visão por usuário",
            ),
        ],
        columns=["etapa", "linhas_antes", "linhas_depois", "observacao"],
    )
    reasons = {
        "base bruta": "ponto de partida, sem remoção",
        "duplicatas exatas": "linhas repetidas em todas as colunas",
        "quase-duplicatas": "mesma sessão registrada duas vezes",
        "duração nula": "mantidas; ficam fora só da métrica de tempo",
        "user_id nos dois grupos": "mantidas; a análise principal é por sessão",
    }
    quality = quality.assign(motivo=quality["etapa"].map(reasons))
    return PreparedData(sessions=sessions, quality=quality)


# --- Visão por usuário (sensibilidade) ----------------------------------------------------


def to_user_level(sessions: pd.DataFrame, strategy: UserStrategy) -> pd.DataFrame:
    """Agrega as sessões por usuário: converteu se converteu em pelo menos uma sessão.

    Args:
        sessions: base por sessão, com a coluna de contaminação (saída de `prepare`).
        strategy: como tratar `user_id` presente nos dois grupos.
            - "excluir": remove esses usuários.
            - "primeira_exposicao": mantém só as sessões do grupo da primeira sessão.
    """
    if strategy == "excluir":
        kept = sessions[~sessions[cfg.CONTAMINATED]]
    elif strategy == "primeira_exposicao":
        ordered = sessions.sort_values([cfg.USER_ID, cfg.TIMESTAMP])
        first_group = ordered.groupby(cfg.USER_ID)[cfg.GROUP].transform("first")
        kept = ordered[ordered[cfg.GROUP] == first_group]
    else:
        raise ValueError(f"estratégia desconhecida: {strategy!r}")

    return kept.groupby([cfg.USER_ID, cfg.GROUP], as_index=False).agg(
        **{cfg.CONVERTED: (cfg.CONVERTED, "max"), "n_sessoes": (cfg.CONVERTED, "size")}
    )


# --- Diagnóstico do user_id ---------------------------------------------------------------


def attribute_change_rate(sessions: pd.DataFrame, column: str) -> float:
    """Fração dos `user_id` com 2+ sessões que aparecem com mais de um valor em `column`."""
    n_sessions = sessions.groupby(cfg.USER_ID)[cfg.USER_ID].transform("size")
    repeated = sessions[n_sessions > 1]
    return float(repeated.groupby(cfg.USER_ID)[column].nunique().gt(1).mean())


def id_consistency(
    sessions: pd.DataFrame,
    columns: tuple[str, ...] = (cfg.COUNTRY, cfg.DEVICE, cfg.GROUP),
    n_permutations: int = 500,
    seed: int = cfg.RANDOM_SEED,
) -> pd.DataFrame:
    """Compara a mudança de atributos entre sessões do mesmo `user_id` com o acaso.

    Se o id identificasse uma pessoa, país e device quase nunca mudariam entre as sessões
    dela, e o grupo do teste não mudaria. A referência "ao acaso" embaralha cada coluna
    entre as sessões (teste de permutação): se o observado cai dentro dessa faixa, o id
    se comporta como um rótulo sorteado, e não como uma pessoa.

    Returns:
        Uma linha por atributo: taxa observada, média e faixa de 95% sob permutação.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for column in columns:
        values = sessions[column].to_numpy()
        permuted = np.array(
            [
                attribute_change_rate(sessions.assign(**{column: rng.permutation(values)}), column)
                for _ in range(n_permutations)
            ]
        )
        rows.append(
            {
                "atributo": column,
                "observado": attribute_change_rate(sessions, column),
                "acaso_media": permuted.mean(),
                "acaso_p2_5": np.percentile(permuted, 2.5),
                "acaso_p97_5": np.percentile(permuted, 97.5),
            }
        )
    return pd.DataFrame(rows)
