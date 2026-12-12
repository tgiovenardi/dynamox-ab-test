"""Montagem das tabelas de saída e publicação em destinos plugáveis.

`build_output_tables` devolve uma tabela por item de `tables.TABLES`, já com as colunas na
ordem e nos tipos do catálogo. Um `Sink` recebe essas tabelas e as grava num destino: o
`CsvSink` grava um CSV por tabela e o `BigQuerySink` carrega cada uma como tabela do BigQuery.
"""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

import numpy as np
import pandas as pd
import pydata_google_auth
from google.cloud import bigquery

from abtest import config as cfg
from abtest.analyzer import (
    ABTestAnalyzer,
    ConversionRate,
    DurationResult,
    ProportionTestResult,
    SegmentsResult,
    SegmentTest,
    SRMResult,
    TimeResult,
    UserAccess,
)
from abtest.preparation import PreparedData
from abtest.tables import TABLES, TableSpec

_SPECS = {spec.name: spec for spec in TABLES}
_BIGQUERY_SCOPES = ("https://www.googleapis.com/auth/bigquery",)

# Sufixo das colunas de cada grupo nas tabelas largas.
_SUFFIX = {cfg.LEVEL_0: "_nivel_0", cfg.LEVEL_1: "_nivel_1"}

# Tipo do pandas usado para cada tipo do catálogo. Os tipos com suporte a nulo (Int64,
# boolean, string) evitam que uma coluna inteira vire float ou que um nulo vire o texto "nan".
_PANDAS_DTYPES = {"STRING": "string", "INT64": "Int64", "FLOAT64": "float64", "BOOL": "boolean"}

# Rótulos das dimensões de segmento e ordem de exibição dos seus valores.
_DIMENSION_LABELS = {
    cfg.DEVICE: "Dispositivo",
    cfg.COUNTRY: "País",
    cfg.PERIOD: "Período do dia",
}
_SEGMENT_ORDER = {
    cfg.DEVICE: cfg.DEVICES,
    cfg.COUNTRY: cfg.COUNTRIES,
    cfg.PERIOD: cfg.PERIOD_LABELS,
}


class Sink(Protocol):
    """Destino de publicação das tabelas de saída."""

    def write(self, tables: dict[str, pd.DataFrame]) -> None:
        """Grava cada tabela, substituindo o conteúdo de uma execução anterior."""
        ...


@dataclass(frozen=True)
class CsvSink:
    """Grava cada tabela em `<directory>/<nome>.csv` (UTF-8, nulos como campo vazio)."""

    directory: Path = cfg.PROCESSED_DIR

    def write(self, tables: dict[str, pd.DataFrame]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        for name, frame in tables.items():
            frame.to_csv(self.directory / f"{name}.csv", index=False)


@dataclass(frozen=True)
class BigQuerySink:
    """Carrega cada tabela em `<projeto>.<dataset>.<nome>`, substituindo a versão anterior.

    O schema, a descrição da tabela e a de cada coluna vêm do catálogo (`tables.py`). A carga
    é um *load job* com `WRITE_TRUNCATE`: o BigQuery Sandbox não aceita DML, e substituir a
    tabela torna a publicação idempotente. A tabela existente é removida antes da carga porque
    o BigQuery recusa uma carga cuja descrição difere da da tabela já criada.

    Args:
        client: cliente do BigQuery (ou um objeto com a mesma interface, nos testes).
    """

    client: bigquery.Client
    dataset: str = cfg.BQ_DATASET
    location: str = cfg.BQ_LOCATION

    def write(self, tables: dict[str, pd.DataFrame]) -> None:
        dataset = bigquery.Dataset(f"{self.client.project}.{self.dataset}")
        dataset.location = self.location
        dataset.description = "Tabelas de saída da análise do teste A/B do menu lateral."
        self.client.create_dataset(dataset, exists_ok=True)
        for name, frame in tables.items():
            spec = _SPECS[name]
            destination = f"{dataset.project}.{dataset.dataset_id}.{name}"
            self.client.delete_table(destination, not_found_ok=True)
            job_config = bigquery.LoadJobConfig(
                schema=[
                    bigquery.SchemaField(column.name, column.type, description=column.description)
                    for column in spec.columns
                ],
                write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
                destination_table_description=spec.description,
            )
            self.client.load_table_from_dataframe(
                frame, destination, job_config=job_config
            ).result()


def bigquery_client(project_id: str) -> bigquery.Client:
    """Cliente do BigQuery autenticado com a conta Google do usuário.

    Na primeira execução abre o navegador para o login; o token fica em cache local e é
    reutilizado nas seguintes.
    """
    credentials = pydata_google_auth.get_user_credentials(list(_BIGQUERY_SCOPES))
    return bigquery.Client(project=project_id, credentials=credentials, location=cfg.BQ_LOCATION)


def build_output_tables(prepared: PreparedData) -> dict[str, pd.DataFrame]:
    """Roda todas as análises uma única vez e monta as tabelas de saída, na ordem do catálogo."""
    analyzer = ABTestAnalyzer(prepared.sessions)
    q5 = analyzer.q5()
    q6 = analyzer.q6()
    frames = {
        "resultados_teste": _test_results(
            analyzer, analyzer.q1(), analyzer.q3(), analyzer.q4(), analyzer.q2(), q5
        ),
        "serie_temporal": _time_series(q6),
        "segmentos": _segments(q5.segmentos, q6.periodos),
        "qualidade_dados": _data_quality(prepared.quality),
        "ab_clean": prepared.sessions.rename(columns={cfg.GROUP: "grupo"}),
    }
    return {spec.name: conform(frames[spec.name], spec) for spec in TABLES}


def conform(df: pd.DataFrame, spec: TableSpec) -> pd.DataFrame:
    """Ordena as colunas como no catálogo e converte cada uma para o tipo declarado.

    Raises:
        ValueError: se as colunas da tabela não forem exatamente as do catálogo.
    """
    if set(df.columns) != set(spec.column_names):
        missing = sorted(set(spec.column_names) - set(df.columns))
        extra = sorted(set(df.columns) - set(spec.column_names))
        raise ValueError(f"Tabela {spec.name}: colunas ausentes {missing}, inesperadas {extra}.")
    out = df[spec.column_names].reset_index(drop=True)
    for column in spec.columns:
        if column.type == "TIMESTAMP":
            out[column.name] = pd.to_datetime(out[column.name])
        else:
            out[column.name] = out[column.name].astype(_PANDAS_DTYPES[column.type])
    return out


def _test_results(
    analyzer: ABTestAnalyzer,
    q1: tuple[UserAccess, ...],
    q3: tuple[ConversionRate, ...],
    q4: tuple[ProportionTestResult, ...],
    q2: DurationResult,
    q5: SegmentsResult,
) -> pd.DataFrame:
    """Uma linha por unidade de análise; os indicadores só calculados por sessão vão na dela."""
    rates = {(rate.unidade, rate.grupo): rate for rate in q3}
    rows = []
    for test in q4:
        row = {
            "unidade": test.unidade,
            "diferenca": test.diferenca,
            "diferenca_pp": test.diferenca * 100,
            "diferenca_ic_inf": test.ic_inf,
            "diferenca_ic_sup": test.ic_sup,
            "lift_relativo": test.lift_relativo,
            "z": test.z,
            "p_valor": test.p_valor,
            "mde": test.mde,
            "significativo": test.significativo,
        }
        for group, suffix in _SUFFIX.items():
            rate = rates[(test.unidade, group)]
            row |= {
                f"n{suffix}": rate.n,
                f"conversoes{suffix}": rate.conversoes,
                f"taxa_conversao{suffix}": rate.taxa_conversao,
                f"taxa_ic_inf{suffix}": rate.ic_inf,
                f"taxa_ic_sup{suffix}": rate.ic_sup,
            }
        row["razao_conversao"] = row["taxa_conversao_nivel_0"] / row["taxa_conversao_nivel_1"]
        srm = analyzer.srm(test.unidade)
        row |= _srm_columns(srm)
        rows.append(row)

    overlapping = {"unidade": "usuario_todos"}
    for access in q1:
        if access.visao == "todos":
            suffix = _SUFFIX[access.grupo]
            overlapping |= {
                f"n{suffix}": access.usuarios_expostos,
                f"conversoes{suffix}": access.usuarios_acessaram,
                f"taxa_conversao{suffix}": access.proporcao,
            }
    overlapping["divisao_grupos"] = _split_text(overlapping["n_nivel_0"], overlapping["n_nivel_1"])
    shared = int(analyzer.sessions.loc[analyzer.sessions[cfg.CONTAMINATED], cfg.USER_ID].nunique())
    overlapping["observacao"] = (
        f"Sem teste: {shared} ids aparecem nos dois grupos, e as amostras não são independentes"
    )
    rows.append(overlapping)
    for check in analyzer.cluster_checks():
        row = next(row for row in rows if row["unidade"] == check.unidade)
        row |= {
            "erro_padrao_diferenca": check.erro_padrao,
            "erro_padrao_diferenca_agrupado": check.erro_padrao_agrupado,
            "p_valor_agrupado": check.p_valor_agrupado,
        }

    session_row = next(row for row in rows if row["unidade"] == "sessao")
    durations = {summary.grupo: summary for summary in q2.por_grupo}
    engagement = {group.grupo: group for group in q5.engajamento.por_grupo}
    group_term = f"{cfg.GROUP} = {cfg.LEVEL_0}"
    odds = next(term for term in q5.logistica.odds_ratios if term.termo == group_term)
    for group, suffix in _SUFFIX.items():
        session_row |= {
            f"duracao_media{suffix}": durations[group].media,
            f"duracao_mediana{suffix}": durations[group].mediana,
            f"duracao_p25{suffix}": durations[group].p25,
            f"duracao_p75{suffix}": durations[group].p75,
            f"engajamento{suffix}": engagement[group].engajamento_esperado,
        }
    session_srm = analyzer.srm()
    session_row |= {
        "diferenca_duracao": q2.diferenca_media,
        "diferenca_duracao_ic_inf": q2.ic_inf,
        "diferenca_duracao_ic_sup": q2.ic_sup,
        "p_mann_whitney": q2.p_mann_whitney,
        "diferenca_duracao_mediana": q2.diferenca_mediana,
        "diferenca_duracao_mediana_ic_inf": q2.ic_mediana_inf,
        "diferenca_duracao_mediana_ic_sup": q2.ic_mediana_sup,
        "diferenca_engajamento": q5.engajamento.diferenca,
        "diferenca_engajamento_ic_inf": q5.engajamento.ic_inf,
        "diferenca_engajamento_ic_sup": q5.engajamento.ic_sup,
        "odds_ratio": odds.odds_ratio,
        "odds_ratio_ic_inf": odds.ic_inf,
        "odds_ratio_ic_sup": odds.ic_sup,
        "p_interacao_grupo_device": q5.logistica.p_interacao_grupo_device,
        "p_interacao_device": q5.logistica.p_interacao_grupo_device,
        "p_interacao_pais": q5.logistica.p_interacao_grupo_pais,
        "p_interacao_periodo": q5.logistica.p_interacao_grupo_periodo,
        "proporcao_esperada_nivel_0": session_srm.proporcao_esperada_nivel_0,
        "proporcao_observada_nivel_0": session_srm.proporcao_observada_nivel_0,
        "p_srm": session_srm.p_valor,
        "srm_detectado": session_srm.srm_detectado,
    }
    return pd.DataFrame(rows)


def _split_text(n0: int, n1: int) -> str:
    """Divisão entre os grupos em percentuais inteiros, como "63/37"."""
    share = round(100 * n0 / (n0 + n1))
    return f"{share}/{100 - share}"


def _srm_columns(srm: SRMResult) -> dict:
    """Colunas de SRM de uma unidade de análise."""
    return {
        "n_esperado_nivel_0": srm.n_esperado_nivel_0,
        "n_esperado_nivel_1": srm.n_esperado_nivel_1,
        "divisao_grupos": _split_text(srm.n_nivel_0, srm.n_nivel_1),
        "srm_qui2": srm.qui2,
        "srm_p_valor": srm.p_valor,
        "srm_alerta": srm.alerta,
    }


def _period_label(period: str) -> str:
    """Período com o intervalo de horas, como "madrugada (00–05h)"."""
    index = cfg.PERIOD_LABELS.index(period)
    start, end = cfg.PERIOD_BINS[index], cfg.PERIOD_BINS[index + 1] - 1
    return f"{period} ({start:02d}–{end:02d}h)"


def _time_series(q6: TimeResult) -> pd.DataFrame:
    """Taxas por hora e por período e taxa acumulada, empilhadas numa tabela longa por grupo."""
    rows = []
    for rate in q6.taxas:
        if rate.granularidade == "hora":
            order = int(rate.faixa.removesuffix("h"))
        else:
            order = cfg.PERIOD_LABELS.index(rate.faixa)
        rows.append(
            {
                "granularidade": rate.granularidade,
                "ordem": order,
                "faixa": rate.faixa,
                "rotulo": rate.faixa if rate.granularidade == "hora" else _period_label(rate.faixa),
                "grupo": rate.grupo,
                "n": rate.n,
                "conversoes": rate.conversoes,
                "taxa_conversao": rate.taxa_conversao,
                "ic_inf": rate.ic_inf,
                "ic_sup": rate.ic_sup,
            }
        )
    differences = {item.hora: item for item in q6.diferenca_acumulada}
    for point in q6.acumulada:
        difference = differences.get(point.hora)
        rows.append(
            {
                "granularidade": "acumulada",
                "ordem": point.hora,
                "faixa": _hour_label(point.hora),
                "grupo": point.grupo,
                "n": point.sessoes_acumuladas,
                "conversoes": point.conversoes_acumuladas,
                "taxa_conversao": point.taxa_acumulada,
                "ic_inf": np.nan,
                "ic_sup": np.nan,
                "rotulo": _hour_label(point.hora),
                "diferenca_acumulada_pp": difference.diferenca * 100 if difference else np.nan,
                "diferenca_acumulada_ic_inferior_pp": difference.ic_inf * 100
                if difference
                else np.nan,
                "diferenca_acumulada_ic_superior_pp": difference.ic_sup * 100
                if difference
                else np.nan,
            }
        )
    return pd.DataFrame(rows)


def _segments(
    devices_and_countries: tuple[SegmentTest, ...], periods: tuple[SegmentTest, ...]
) -> pd.DataFrame:
    """Segmentos das duas famílias de Holm, cada uma com o p-valor ajustado da própria família.

    Os períodos do dia vêm da Q6, corrigidos à parte; juntá-los aos devices e países mudaria o
    p-valor ajustado em relação ao relatado na análise.
    """
    families = (("device e país", devices_and_countries), ("período do dia", periods))
    rows = [
        {
            "familia": family,
            "ordem": _SEGMENT_ORDER[segment.dimensao].index(segment.segmento),
            **asdict(segment),
            "dimensao": _DIMENSION_LABELS[segment.dimensao],
        }
        for family, segments in families
        for segment in sorted(
            segments,
            key=lambda s: (s.dimensao != cfg.DEVICE, _SEGMENT_ORDER[s.dimensao].index(s.segmento)),
        )
    ]
    segments = pd.DataFrame(rows).rename(
        columns={f"taxa{suffix}": f"taxa_conversao{suffix}" for suffix in _SUFFIX.values()}
    )
    return segments.assign(
        diferenca_pp=segments["diferenca"] * 100,
        ic_inferior_pp=segments["ic_inf"] * 100,
        ic_superior_pp=segments["ic_sup"] * 100,
        segmento_rotulo=[
            _period_label(value) if value in cfg.PERIOD_LABELS else value
            for value in segments["segmento"]
        ],
        p_valor_ajustado_texto=segments["p_ajustado"].map(_p_value_text),
        n_baixo=segments["conversoes_nivel_1"] < cfg.MIN_CONVERSIONS,
    )


def _p_value_text(p_value: float) -> str:
    """p-valor para exibição: "< 0,001" quando menor, senão três casas com vírgula decimal."""
    return "< 0,001" if p_value < 0.001 else f"{p_value:.3f}".replace(".", ",")


def _data_quality(quality: pd.DataFrame) -> pd.DataFrame:
    """Relatório de limpeza com a ordem dos passos e as linhas removidas em cada um."""
    return quality.assign(
        ordem=range(1, len(quality) + 1),
        linhas_removidas=quality["linhas_antes"] - quality["linhas_depois"],
    )


def _hour_label(hour: int) -> str:
    return f"{hour:02d}h"
