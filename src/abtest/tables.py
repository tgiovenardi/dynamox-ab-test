"""Catálogo das tabelas de saída: nome, descrição, tipo e descrição de cada coluna.

É o contrato entre o pipeline e o dashboard. As mesmas tabelas saem como CSV e como tabela do
BigQuery, e as descrições daqui viram a documentação das tabelas e colunas no BigQuery e no
Data Studio. Nomes de coluna usam só letras minúsculas sem acento, números e `_`.
"""

from dataclasses import dataclass
from typing import Literal

ColumnType = Literal["STRING", "INT64", "FLOAT64", "BOOL", "TIMESTAMP"]


@dataclass(frozen=True)
class Column:
    """Uma coluna de tabela de saída, com o tipo do BigQuery."""

    name: str
    type: ColumnType
    description: str


@dataclass(frozen=True)
class TableSpec:
    """Uma tabela de saída.

    Attributes:
        alias: identificador da fonte de dados no relatório-modelo do Data Studio, usado pela
            Linking API para apontar cada fonte para a tabela correspondente.
    """

    name: str
    alias: str
    description: str
    columns: tuple[Column, ...]

    @property
    def column_names(self) -> list[str]:
        return [column.name for column in self.columns]


def _group_pair(name: str, type_: ColumnType, description: str) -> tuple[Column, Column]:
    """Mesma métrica para os dois grupos: `<name>_nivel_0` e `<name>_nivel_1`."""
    return (
        Column(f"{name}_nivel_0", type_, f"{description} no Nível 0"),
        Column(f"{name}_nivel_1", type_, f"{description} no Nível 1"),
    )


RESULTADOS_TESTE = TableSpec(
    name="resultados_teste",
    alias="ds0",
    description=(
        "Resultado do teste A/B por unidade de análise: uma linha por unidade e uma coluna por "
        "indicador. A sessão é a análise principal; as unidades por usuário são sensibilidade. "
        "Diferenças são Nível 0 − Nível 1. Indicadores que só existem por sessão (tempo, "
        "engajamento, modelo e SRM) ficam nulos nas demais unidades."
    ),
    columns=(
        Column(
            "unidade",
            "STRING",
            "sessao (principal); sessao_sem_contaminados (sem os user_id dos dois grupos); "
            "usuario_excluir (sem user_id dos dois grupos); usuario_primeira_exposicao "
            "(grupo da primeira sessão); usuario_todos (contagem simples, user_id pode estar "
            "nos dois grupos e não há teste)",
        ),
        *_group_pair("n", "INT64", "Sessões ou usuários expostos"),
        *_group_pair("conversoes", "INT64", "Sessões convertidas ou usuários que acessaram"),
        *_group_pair("taxa_conversao", "FLOAT64", "Taxa de conversão"),
        *_group_pair("taxa_ic_inf", "FLOAT64", "Limite inferior do IC 95% (Wilson) da taxa"),
        *_group_pair("taxa_ic_sup", "FLOAT64", "Limite superior do IC 95% (Wilson) da taxa"),
        *_group_pair("n_esperado", "FLOAT64", "Exposições esperadas na divisão planejada"),
        Column("divisao_grupos", "STRING", "Divisão observada entre Nível 0 e Nível 1, em %"),
        Column("srm_qui2", "FLOAT64", "Qui-quadrado do teste de SRM da unidade"),
        Column("srm_p_valor", "FLOAT64", "p-valor do teste de SRM da unidade"),
        Column("srm_alerta", "BOOL", "p-valor do SRM abaixo de 0,0005"),
        Column("observacao", "STRING", "Motivo quando a unidade não tem teste"),
        Column("erro_padrao_diferenca", "FLOAT64", "Erro-padrão da diferença sem agrupar"),
        Column(
            "erro_padrao_diferenca_agrupado",
            "FLOAT64",
            "Erro-padrão da diferença agrupado por user_id (só nas unidades por sessão)",
        ),
        Column("p_valor_agrupado", "FLOAT64", "p-valor com o erro-padrão agrupado por user_id"),
        Column("diferenca", "FLOAT64", "Diferença de taxa de conversão (proporção)"),
        Column("diferenca_pp", "FLOAT64", "Diferença de taxa de conversão em pontos percentuais"),
        Column(
            "razao_conversao",
            "FLOAT64",
            "Taxa do Nível 0 dividida pela do Nível 1 (quantas vezes o Nível 0 converte mais)",
        ),
        Column("diferenca_ic_inf", "FLOAT64", "Limite inferior do IC 95% (Newcombe)"),
        Column("diferenca_ic_sup", "FLOAT64", "Limite superior do IC 95% (Newcombe)"),
        Column("lift_relativo", "FLOAT64", "Diferença relativa à taxa do Nível 1"),
        Column("z", "FLOAT64", "Estatística do z-test de duas proporções"),
        Column("p_valor", "FLOAT64", "p-valor bilateral do z-test de duas proporções"),
        Column("mde", "FLOAT64", "Menor diferença detectável com poder de 80%"),
        Column("significativo", "BOOL", "p-valor abaixo de 0,05"),
        *_group_pair("duracao_media", "FLOAT64", "Tempo médio (s) das sessões convertidas"),
        *_group_pair("duracao_mediana", "FLOAT64", "Tempo mediano (s) das sessões convertidas"),
        *_group_pair("duracao_p25", "FLOAT64", "Percentil 25 do tempo (s) das convertidas"),
        *_group_pair("duracao_p75", "FLOAT64", "Percentil 75 do tempo (s) das convertidas"),
        Column("diferenca_duracao_mediana", "FLOAT64", "Diferença do tempo mediano (s)"),
        Column(
            "diferenca_duracao_mediana_ic_inf",
            "FLOAT64",
            "Limite inferior do IC 95% (bootstrap) da diferença de medianas",
        ),
        Column(
            "diferenca_duracao_mediana_ic_sup",
            "FLOAT64",
            "Limite superior do IC 95% (bootstrap) da diferença de medianas",
        ),
        Column("diferenca_duracao", "FLOAT64", "Diferença do tempo médio (s)"),
        Column("diferenca_duracao_ic_inf", "FLOAT64", "Limite inferior do IC 95% (bootstrap)"),
        Column("diferenca_duracao_ic_sup", "FLOAT64", "Limite superior do IC 95% (bootstrap)"),
        Column("p_mann_whitney", "FLOAT64", "p-valor do Mann-Whitney para o tempo"),
        *_group_pair(
            "engajamento", "FLOAT64", "Engajamento esperado (s por sessão: taxa × tempo médio)"
        ),
        Column("diferenca_engajamento", "FLOAT64", "Diferença do engajamento esperado (s)"),
        Column("diferenca_engajamento_ic_inf", "FLOAT64", "Limite inferior do IC 95% (bootstrap)"),
        Column("diferenca_engajamento_ic_sup", "FLOAT64", "Limite superior do IC 95% (bootstrap)"),
        Column(
            "odds_ratio",
            "FLOAT64",
            "Odds ratio do Nível 0 sobre o Nível 1 na regressão logística ajustada por device, "
            "país e período do dia",
        ),
        Column("odds_ratio_ic_inf", "FLOAT64", "Limite inferior do IC 95% do odds ratio"),
        Column("odds_ratio_ic_sup", "FLOAT64", "Limite superior do IC 95% do odds ratio"),
        Column(
            "p_interacao_grupo_device",
            "FLOAT64",
            "p-valor do teste de razão de verossimilhança para o efeito variar entre devices",
        ),
        Column("p_interacao_device", "FLOAT64", "p-valor da interação grupo × device"),
        Column("p_interacao_pais", "FLOAT64", "p-valor da interação grupo × país"),
        Column("p_interacao_periodo", "FLOAT64", "p-valor da interação grupo × período do dia"),
        Column("proporcao_esperada_nivel_0", "FLOAT64", "Fração esperada das sessões no Nível 0"),
        Column("proporcao_observada_nivel_0", "FLOAT64", "Fração observada das sessões no Nível 0"),
        Column("p_srm", "FLOAT64", "p-valor do qui-quadrado de SRM (divisão entre os grupos)"),
        Column("srm_detectado", "BOOL", "Divisão entre os grupos diferente da esperada"),
    ),
)

SERIE_TEMPORAL = TableSpec(
    name="serie_temporal",
    alias="ds1",
    description=(
        "Conversão ao longo do dia por grupo: por hora, por período de 6 h e acumulada hora a "
        "hora. A base cobre um único dia."
    ),
    columns=(
        Column("granularidade", "STRING", "hora, periodo ou acumulada"),
        Column(
            "ordem",
            "INT64",
            "Posição no eixo do tempo: hora do dia (0–23) ou índice do período (0–3)",
        ),
        Column("faixa", "STRING", "Rótulo da hora ou do período (madrugada, manhã, tarde, noite)"),
        Column("grupo", "STRING", "Nível 0 ou Nível 1"),
        Column("n", "INT64", "Sessões na faixa (na acumulada, desde a hora 0)"),
        Column("conversoes", "INT64", "Sessões convertidas na faixa"),
        Column("taxa_conversao", "FLOAT64", "Taxa de conversão"),
        Column("ic_inf", "FLOAT64", "Limite inferior do IC 95% (Wilson); nulo na acumulada"),
        Column("ic_sup", "FLOAT64", "Limite superior do IC 95% (Wilson); nulo na acumulada"),
        Column("rotulo", "STRING", "Hora, ou período com o intervalo de horas"),
        Column(
            "diferenca_acumulada_pp",
            "FLOAT64",
            "Diferença Nível 0 − Nível 1 acumulada até a hora (p.p.); só na acumulada",
        ),
        Column(
            "diferenca_acumulada_ic_inferior_pp",
            "FLOAT64",
            "Limite inferior do IC 95% (Newcombe) da diferença acumulada (p.p.)",
        ),
        Column(
            "diferenca_acumulada_ic_superior_pp",
            "FLOAT64",
            "Limite superior do IC 95% (Newcombe) da diferença acumulada (p.p.)",
        ),
    ),
)

SEGMENTOS = TableSpec(
    name="segmentos",
    alias="ds2",
    description=(
        "Comparação Nível 0 − Nível 1 dentro de cada segmento (device, país e período do dia), "
        "com p-valor ajustado por Holm e SRM do segmento."
    ),
    columns=(
        Column(
            "familia",
            "STRING",
            "Família da correção de Holm: devices e países juntos; períodos do dia à parte",
        ),
        Column("dimensao", "STRING", "Dispositivo, País ou Período do dia"),
        Column("ordem", "INT64", "Posição do segmento dentro da dimensão"),
        Column("segmento", "STRING", "Valor do segmento"),
        Column("segmento_rotulo", "STRING", "Segmento para exibição; períodos com as horas"),
        *_group_pair("n", "INT64", "Sessões"),
        *_group_pair("conversoes", "INT64", "Sessões convertidas"),
        *_group_pair("taxa_conversao", "FLOAT64", "Taxa de conversão"),
        Column("diferenca", "FLOAT64", "Diferença de taxa de conversão (proporção)"),
        Column("diferenca_pp", "FLOAT64", "Diferença de taxa de conversão em pontos percentuais"),
        Column("ic_inf", "FLOAT64", "Limite inferior do IC 95% (Newcombe) da diferença"),
        Column("ic_sup", "FLOAT64", "Limite superior do IC 95% (Newcombe) da diferença"),
        Column("ic_inferior_pp", "FLOAT64", "Limite inferior do IC 95% (Newcombe), em p.p."),
        Column("ic_superior_pp", "FLOAT64", "Limite superior do IC 95% (Newcombe), em p.p."),
        Column("p_valor", "FLOAT64", "p-valor do z-test de duas proporções"),
        Column("p_ajustado", "FLOAT64", "p-valor ajustado por Holm dentro da família"),
        Column(
            "p_valor_ajustado_texto",
            "STRING",
            'p-valor ajustado para exibição: "< 0,001" quando menor, senão três casas decimais',
        ),
        Column("significativo", "BOOL", "p-valor ajustado abaixo de 0,05"),
        Column(
            "n_baixo",
            "BOOL",
            "Menos de 10 conversões no Nível 1 no segmento: diferença pouco precisa",
        ),
        Column("proporcao_nivel_0", "FLOAT64", "Fração das sessões do segmento no Nível 0"),
        Column("p_srm", "FLOAT64", "p-valor do qui-quadrado de SRM no segmento"),
    ),
)

QUALIDADE_DADOS = TableSpec(
    name="qualidade_dados",
    alias="ds3",
    description=(
        "Linhas antes e depois de cada passo da limpeza da base bruta. O passo de contaminação "
        "não remove linhas da base por sessão: marca os user_id presentes nos dois grupos, que "
        "só saem na visão por usuário."
    ),
    columns=(
        Column("ordem", "INT64", "Ordem do passo na limpeza"),
        Column("etapa", "STRING", "Passo da limpeza"),
        Column("linhas_antes", "INT64", "Linhas antes do passo"),
        Column("linhas_depois", "INT64", "Linhas depois do passo"),
        Column("linhas_removidas", "INT64", "Linhas removidas pelo passo"),
        Column("observacao", "STRING", "O que o passo faz"),
        Column("motivo", "STRING", "Por que o passo remove ou mantém as linhas"),
    ),
)

AB_CLEAN = TableSpec(
    name="ab_clean",
    alias="ds4",
    description="Base limpa, uma linha por sessão, com as colunas derivadas na preparação.",
    columns=(
        Column("user_id", "INT64", "Identificador do usuário (não identifica uma pessoa estável)"),
        Column("device", "STRING", "Desktop, Smartphone ou Tablet"),
        Column("country", "STRING", "País da sessão"),
        Column(
            "timestamp",
            "TIMESTAMP",
            "Início da sessão, sem fuso no arquivo original (gravado como UTC); para a hora "
            "do dia, usar hour_of_day",
        ),
        Column("grupo", "STRING", "Nível 0 (acesso direto) ou Nível 1 (dentro de uma aba)"),
        Column("converted", "INT64", "1 se a sessão acessou a página, 0 caso contrário"),
        Column(
            "session_duration",
            "FLOAT64",
            "Tempo na página (s); 0 sem conversão; nulo quando a sessão tinha duas durações",
        ),
        Column("hour_of_day", "INT64", "Hora do dia da sessão (0–23)"),
        Column("contaminado", "BOOL", "user_id aparece nos dois grupos"),
        Column("periodo_dia", "STRING", "madrugada, manhã, tarde ou noite (blocos de 6 h)"),
        Column(
            "perfil_duracao",
            "STRING",
            "curto (< 10 s), médio (10–30 s) ou longo (≥ 30 s); nulo sem conversão ou duração",
        ),
    ),
)

TABLES: tuple[TableSpec, ...] = (
    RESULTADOS_TESTE,
    SERIE_TEMPORAL,
    SEGMENTOS,
    QUALIDADE_DADOS,
    AB_CLEAN,
)
