"""Testes do `ABTestAnalyzer` em uma base pequena com resultados contados à mão."""

import math

import pandas as pd
import pytest

from abtest import config as cfg
from abtest.analyzer import ABTestAnalyzer, results_to_frame
from abtest.loader import load_raw
from abtest.preparation import prepare

L0, L1 = cfg.LEVEL_0, cfg.LEVEL_1


@pytest.fixture
def analyzer(make_sessions) -> ABTestAnalyzer:
    """Nível 0: 5 sessões, 3 conversões (uma sem duração). Nível 1: 3 sessões, 1 conversão.

    O usuário 4 aparece nos dois grupos: primeiro no Nível 0 (sem converter), depois no
    Nível 1 (convertendo).
    """
    raw = make_sessions(
        [
            (1, "08:00", L0, 1, 10.0),
            (1, "09:00", L0, 0, 0.0),
            (2, "10:00", L0, 1, 20.0),
            (3, "11:00", L0, 1, float("nan")),
            (4, "12:00", L0, 0, 0.0),
            (4, "13:00", L1, 1, 6.0),
            (5, "14:00", L1, 0, 0.0),
            (6, "15:00", L1, 0, 0.0),
        ]
    )
    return ABTestAnalyzer(prepare(raw).sessions)


def _by_key(results: tuple, *keys: str) -> dict:
    """Indexa resultados pelos campos `keys` para facilitar as asserções."""
    return {tuple(getattr(r, k) for k in keys): r for r in results}


def test_q1_conta_usuarios_unicos_nas_tres_visoes(analyzer: ABTestAnalyzer) -> None:
    q1 = _by_key(analyzer.q1(), "visao", "grupo")
    expected = {
        ("todos", L0): (4, 3),
        ("todos", L1): (3, 1),
        ("excluir", L0): (3, 3),
        ("excluir", L1): (2, 0),
        ("primeira_exposicao", L0): (4, 3),
        ("primeira_exposicao", L1): (2, 0),
    }
    for key, (exposed, accessed) in expected.items():
        assert (q1[key].usuarios_expostos, q1[key].usuarios_acessaram) == (exposed, accessed)
        assert q1[key].proporcao == pytest.approx(accessed / exposed)


def test_q2_duracao_so_entre_convertidas_com_duracao(analyzer: ABTestAnalyzer) -> None:
    q2 = _by_key(analyzer.q2(), "grupo")
    assert (q2[(L0,)].n_convertidas, q2[(L0,)].n_com_duracao) == (3, 2)
    assert q2[(L0,)].media == pytest.approx(15.0)
    assert q2[(L0,)].mediana == pytest.approx(15.0)
    assert q2[(L0,)].desvio_padrao == pytest.approx(math.sqrt(50))
    assert q2[(L1,)].media == pytest.approx(6.0)


def test_q3_taxa_por_sessao_e_por_usuario(analyzer: ABTestAnalyzer) -> None:
    q3 = _by_key(analyzer.q3(), "unidade", "grupo")
    assert q3[("sessao", L0)].taxa_conversao == pytest.approx(3 / 5)
    assert q3[("sessao", L1)].taxa_conversao == pytest.approx(1 / 3)
    assert q3[("usuario_excluir", L1)].taxa_conversao == 0
    assert q3[("usuario_primeira_exposicao", L0)].n == 4
    for rate in q3.values():
        assert rate.ic_inf <= rate.taxa_conversao <= rate.ic_sup


def test_resultados_viram_tabela_com_nomes_sem_acento(analyzer: ABTestAnalyzer) -> None:
    table = results_to_frame(analyzer.q3())
    assert len(table) == 6
    assert all(col.isascii() for col in table.columns)


def test_analyzer_nao_altera_a_base(make_sessions) -> None:
    sessions = prepare(make_sessions([(1, "08:00", L0, 1, 4.0), (2, "09:00", L1, 0, 0.0)])).sessions
    original = sessions.copy()
    analyzer = ABTestAnalyzer(sessions)
    analyzer.q1(), analyzer.q2(), analyzer.q3()
    pd.testing.assert_frame_equal(sessions, original)


@pytest.mark.skipif(not cfg.RAW_DATA_PATH.exists(), reason="xlsx ausente em data/raw/")
def test_base_real_taxa_por_sessao() -> None:
    q3 = _by_key(ABTestAnalyzer(prepare(load_raw()).sessions).q3(), "unidade", "grupo")
    assert (q3[("sessao", L0)].conversoes, q3[("sessao", L0)].n) == (550, 1364)
    assert (q3[("sessao", L1)].conversoes, q3[("sessao", L1)].n) == (112, 794)
