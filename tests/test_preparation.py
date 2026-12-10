"""Testes da preparação (`abtest.preparation`) com dados sintéticos de resultado conhecido."""

import numpy as np
import pandas as pd
import pytest

from abtest import config as cfg
from abtest.loader import load_raw
from abtest.preparation import (
    add_duration_profile,
    add_period,
    attribute_change_rate,
    flag_contaminated,
    id_consistency,
    prepare,
    remove_exact_duplicates,
    resolve_near_duplicates,
    to_user_level,
)

L0, L1 = cfg.LEVEL_0, cfg.LEVEL_1


@pytest.fixture
def sessions(make_sessions) -> pd.DataFrame:
    """Uma duplicata exata, um par de quase-duplicatas e um usuário nos dois grupos."""
    return make_sessions(
        [
            (1, "08:00", L0, 1, 4.0),
            (1, "08:00", L0, 1, 4.0),  # duplicata exata da linha anterior
            (2, "13:00", L0, 1, 3.5),
            (2, "13:00", L0, 1, 18.5),  # quase-duplicata: só a duração muda
            (3, "19:00", L0, 0, 0.0),
            (3, "21:00", L1, 1, 40.0),  # usuário 3 aparece nos dois grupos
            (4, "02:00", L1, 0, 0.0),
        ]
    )


def test_remove_duplicatas_exatas(sessions: pd.DataFrame) -> None:
    result = remove_exact_duplicates(sessions)
    assert len(result) == len(sessions) - 1


def test_quase_duplicata_vira_uma_sessao_sem_duracao(sessions: pd.DataFrame) -> None:
    result = resolve_near_duplicates(remove_exact_duplicates(sessions))
    user2 = result[result[cfg.USER_ID] == 2]
    assert len(user2) == 1
    assert user2[cfg.CONVERTED].item() == 1
    assert np.isnan(user2[cfg.SESSION_DURATION].item())


def test_sessoes_distintas_no_mesmo_horario_sao_mantidas(make_sessions) -> None:
    df = make_sessions([(5, "14:09", L1, 1, 1.7), (5, "14:09", L0, 0, 0.0)])
    assert len(resolve_near_duplicates(df)) == 2


def test_marca_usuario_nos_dois_grupos(sessions: pd.DataFrame) -> None:
    result = flag_contaminated(sessions)
    flagged = set(result.loc[result[cfg.CONTAMINATED], cfg.USER_ID])
    assert flagged == {3}


def test_periodo_do_dia(make_sessions) -> None:
    df = make_sessions([(1, f"{h:02d}:00", L0, 0, 0.0) for h in (0, 5, 6, 12, 18, 23)])
    periods = add_period(df)[cfg.PERIOD].astype(str).tolist()
    assert periods == ["madrugada", "madrugada", "manhã", "tarde", "noite", "noite"]


def test_perfil_de_duracao(make_sessions) -> None:
    df = make_sessions(
        [
            (1, "08:00", L0, 1, 4.0),
            (2, "08:00", L0, 1, 19.0),
            (3, "08:00", L0, 1, 45.0),
            (4, "08:00", L0, 0, 0.0),  # não converteu: sem perfil
            (5, "08:00", L0, 1, np.nan),  # sem duração: sem perfil
        ]
    )
    profiles = add_duration_profile(df)[cfg.DURATION_PROFILE]
    assert profiles.iloc[:3].astype(str).tolist() == ["curto", "médio", "longo"]
    assert profiles.iloc[3:].isna().all()


def test_prepare_registra_cada_passo(sessions: pd.DataFrame) -> None:
    result = prepare(sessions)
    quality = result.quality.set_index("etapa")
    assert quality.loc["duplicatas exatas", "linhas_depois"] == 6
    assert quality.loc["quase-duplicatas", "linhas_depois"] == 5
    assert len(result.sessions) == 5


def test_prepare_nao_altera_a_entrada(sessions: pd.DataFrame) -> None:
    original = sessions.copy()
    prepare(sessions)
    pd.testing.assert_frame_equal(sessions, original)


def test_usuario_excluir_remove_contaminados(sessions: pd.DataFrame) -> None:
    users = to_user_level(prepare(sessions).sessions, "excluir")
    assert set(users[cfg.USER_ID]) == {1, 2, 4}


def test_usuario_primeira_exposicao_fica_no_primeiro_grupo(sessions: pd.DataFrame) -> None:
    users = to_user_level(prepare(sessions).sessions, "primeira_exposicao")
    user3 = users[users[cfg.USER_ID] == 3]
    assert user3[cfg.GROUP].item() == L0
    assert user3[cfg.CONVERTED].item() == 0  # a conversão foi na sessão do outro grupo


def test_usuario_estrategia_invalida(sessions: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="estratégia desconhecida"):
        to_user_level(prepare(sessions).sessions, "outra")  # type: ignore[arg-type]


def test_taxa_de_mudanca_de_atributo(make_sessions) -> None:
    df = make_sessions(
        [
            (1, "08:00", L0, 0, 0.0),
            (1, "09:00", L1, 0, 0.0),  # usuário 1 muda de grupo
            (2, "10:00", L0, 0, 0.0),
            (2, "11:00", L0, 0, 0.0),
            (3, "12:00", L1, 0, 0.0),  # sessão única: fora do cálculo
        ]
    )
    assert attribute_change_rate(df, cfg.GROUP) == pytest.approx(0.5)


def test_id_consistente_fica_abaixo_do_acaso(make_sessions) -> None:
    rows = [(u, f"{h:02d}:00", L0 if u % 2 else L1, 0, 0.0) for u in range(20) for h in (8, 9)]
    result = id_consistency(make_sessions(rows), columns=(cfg.GROUP,), n_permutations=50)
    row = result.iloc[0]
    assert row["observado"] == 0
    assert row["observado"] < row["acaso_p2_5"]


@pytest.mark.skipif(not cfg.RAW_DATA_PATH.exists(), reason="xlsx ausente em data/raw/")
def test_base_real() -> None:
    quality = prepare(load_raw()).quality.set_index("etapa")["linhas_depois"]
    assert quality["duplicatas exatas"] == 2196
    assert quality["quase-duplicatas"] == 2158
