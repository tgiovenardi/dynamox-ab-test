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
    q2 = _by_key(analyzer.q2().por_grupo, "grupo")
    assert (q2[(L0,)].n_convertidas, q2[(L0,)].n_com_duracao) == (3, 2)
    assert q2[(L0,)].media == pytest.approx(15.0)
    assert q2[(L0,)].mediana == pytest.approx(15.0)
    assert q2[(L0,)].desvio_padrao == pytest.approx(math.sqrt(50))
    assert q2[(L1,)].media == pytest.approx(6.0)


def test_q2_compara_os_grupos(analyzer: ABTestAnalyzer) -> None:
    q2 = analyzer.q2()
    assert q2.diferenca_media == pytest.approx(15.0 - 6.0)
    assert q2.ic_inf <= q2.diferenca_media <= q2.ic_sup
    assert 0 <= q2.p_mann_whitney <= 1


def test_srm_compara_com_a_divisao_esperada(analyzer: ABTestAnalyzer) -> None:
    srm = analyzer.srm()
    assert (srm.n_nivel_0, srm.n_nivel_1) == (5, 3)
    assert srm.proporcao_observada_nivel_0 == pytest.approx(5 / 8)
    assert not srm.srm_detectado


def test_q3_taxa_por_sessao_e_por_usuario(analyzer: ABTestAnalyzer) -> None:
    q3 = _by_key(analyzer.q3(), "unidade", "grupo")
    assert q3[("sessao", L0)].taxa_conversao == pytest.approx(3 / 5)
    assert q3[("sessao", L1)].taxa_conversao == pytest.approx(1 / 3)
    assert q3[("usuario_excluir", L1)].taxa_conversao == 0
    assert q3[("usuario_primeira_exposicao", L0)].n == 4
    for rate in q3.values():
        assert rate.ic_inf <= rate.taxa_conversao <= rate.ic_sup


def test_q4_diferenca_lift_e_sensibilidade(analyzer: ABTestAnalyzer) -> None:
    q4 = _by_key(analyzer.q4(), "unidade")
    assert set(q4) == {
        ("sessao",),
        ("sessao_sem_contaminados",),
        ("usuario_excluir",),
        ("usuario_primeira_exposicao",),
    }
    session = q4[("sessao",)]
    assert session.diferenca == pytest.approx(3 / 5 - 1 / 3)
    assert session.lift_relativo == pytest.approx((3 / 5 - 1 / 3) / (1 / 3))
    assert session.ic_inf <= session.diferenca <= session.ic_sup
    assert session.significativo == (session.p_valor < cfg.ALPHA)


def test_q4_lift_indefinido_sem_conversoes_no_nivel_1(analyzer: ABTestAnalyzer) -> None:
    excluded = _by_key(analyzer.q4(), "unidade")[("usuario_excluir",)]
    assert excluded.conversoes_nivel_1 == 0
    assert math.isnan(excluded.lift_relativo)


def test_segmentos_por_device_com_holm(make_sessions) -> None:
    rows = [
        (1, "08:00", L0, 1, 4.0),
        (2, "08:10", L0, 0, 0.0),
        (3, "08:20", L1, 0, 0.0),
        (4, "08:30", L0, 1, 4.0),
        (5, "08:40", L1, 1, 4.0),
        (6, "08:50", L1, 0, 0.0),
    ]
    devices = ["Desktop", "Desktop", "Desktop", "Tablet", "Tablet", "Tablet"]
    sessions = prepare(make_sessions(rows).assign(**{cfg.DEVICE: devices})).sessions
    segments = _by_key(ABTestAnalyzer(sessions).segments((cfg.DEVICE,)), "segmento")

    desktop = segments[("Desktop",)]
    assert (desktop.n_nivel_0, desktop.conversoes_nivel_0) == (2, 1)
    assert (desktop.n_nivel_1, desktop.conversoes_nivel_1) == (1, 0)
    assert desktop.proporcao_nivel_0 == pytest.approx(2 / 3)
    for segment in segments.values():
        assert segment.p_ajustado >= segment.p_valor


def test_engajamento_esperado(analyzer: ABTestAnalyzer) -> None:
    result = analyzer.engagement()
    groups = _by_key(result.por_grupo, "grupo")
    assert groups[(L0,)].engajamento_esperado == pytest.approx(3 / 5 * 15.0)
    assert groups[(L1,)].engajamento_esperado == pytest.approx(1 / 3 * 6.0)
    assert result.diferenca == pytest.approx(9.0 - 2.0)


def test_q6_taxas_por_hora_e_periodo(analyzer: ABTestAnalyzer) -> None:
    q6 = analyzer.q6()
    rates = _by_key(q6.taxas, "granularidade", "faixa", "grupo")
    assert rates[("hora", "08h", L0)].taxa_conversao == pytest.approx(1 / 1)
    assert rates[("hora", "09h", L0)].taxa_conversao == 0
    manha_l0 = rates[("periodo", "manhã", L0)]
    assert (manha_l0.n, manha_l0.conversoes) == (4, 3)  # 08h–11h; 12h já é tarde


def test_q6_acumulada_termina_na_taxa_do_dia(analyzer: ABTestAnalyzer) -> None:
    acumulada = analyzer.q6().acumulada
    last = {g: max((r for r in acumulada if r.grupo == g), key=lambda r: r.hora) for g in (L0, L1)}
    assert last[L0].taxa_acumulada == pytest.approx(3 / 5)
    assert last[L1].taxa_acumulada == pytest.approx(1 / 3)
    first_l0 = min((r for r in acumulada if r.grupo == L0), key=lambda r: r.hora)
    assert (first_l0.hora, first_l0.sessoes_acumuladas) == (8, 1)


def test_q6_periodo_sem_um_dos_grupos_fica_fora_do_teste(analyzer: ABTestAnalyzer) -> None:
    periods = {s.segmento for s in analyzer.q6().periodos}
    assert periods == {"tarde"}  # a manhã só tem sessões do Nível 0


def test_resultados_viram_tabela_com_nomes_sem_acento(analyzer: ABTestAnalyzer) -> None:
    table = results_to_frame(analyzer.q3())
    assert len(table) == 8
    assert all(col.isascii() for col in table.columns)


def test_analyzer_nao_altera_a_base(make_sessions) -> None:
    rows = [(1, "08:00", L0, 1, 4.0), (2, "09:00", L1, 1, 2.0), (3, "10:00", L1, 0, 0.0)]
    sessions = prepare(make_sessions(rows)).sessions
    original = sessions.copy()
    analyzer = ABTestAnalyzer(sessions)
    analyzer.srm(), analyzer.q1(), analyzer.q2(), analyzer.q3(), analyzer.q4()
    analyzer.segments()
    pd.testing.assert_frame_equal(sessions, original)


@pytest.mark.skipif(not cfg.RAW_DATA_PATH.exists(), reason="xlsx ausente em data/raw/")
def test_base_real_taxa_por_sessao() -> None:
    q3 = _by_key(ABTestAnalyzer(prepare(load_raw()).sessions).q3(), "unidade", "grupo")
    assert (q3[("sessao", L0)].conversoes, q3[("sessao", L0)].n) == (550, 1364)
    assert (q3[("sessao", L1)].conversoes, q3[("sessao", L1)].n) == (112, 794)


@pytest.mark.skipif(not cfg.RAW_DATA_PATH.exists(), reason="xlsx ausente em data/raw/")
def test_base_real_conclusao_da_q4_vale_nas_tres_unidades() -> None:
    q4 = ABTestAnalyzer(prepare(load_raw()).sessions).q4()
    assert all(r.significativo and r.diferenca > 0 for r in q4)


@pytest.mark.skipif(not cfg.RAW_DATA_PATH.exists(), reason="xlsx ausente em data/raw/")
def test_base_real_logistica_efeito_do_grupo_ajustado() -> None:
    result = ABTestAnalyzer(prepare(load_raw()).sessions).logistic()
    group = _by_key(result.odds_ratios, "termo")[(f"{cfg.GROUP} = {L0}",)]
    assert group.ic_inf > 1
    assert 0 <= result.p_interacao_grupo_device <= 1


@pytest.mark.skipif(not cfg.RAW_DATA_PATH.exists(), reason="xlsx ausente em data/raw/")
def test_base_real_q5_reune_segmentos_modelo_e_engajamento() -> None:
    q5 = ABTestAnalyzer(prepare(load_raw()).sessions).q5()
    assert len(q5.segmentos) == len(cfg.DEVICES) + len(cfg.COUNTRIES)
    assert q5.engajamento.ic_inf > 0
