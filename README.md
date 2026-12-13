# Teste A/B do menu lateral — Desafio Dynamox

## Objetivo

Determinar qual configuração do menu lateral leva a **mais acessos e conversões** para a página
específica:

- **Nível 0**: acesso direto à página no menu lateral.
- **Nível 1**: a mesma página, dentro de uma aba mais geral.

## Principais resultados

**Priorizar o acesso direto à página de interesse no menu lateral.** Por sessão, a taxa de acesso
foi de 40,3% no Nível 0 e 14,1% no Nível 1 (+26,2 p.p.; IC 95%: 22,6 a 29,7; p < 0,001).

Os dados cobrem um único dia, com 2.158 sessões após o tratamento (2.305 registros originais, 109
duplicatas exatas e 38 registros excedentes de sessões repetidas). A análise completa, com os
gráficos, está em [`notebooks/analise.ipynb`](notebooks/analise.ipynb).

## Respostas às sete perguntas

### Q1 — Qual configuração levou mais usuários a acessarem a página?

**Nível 0:** 484 de 990 IDs expostos (48,9%), contra 107 de 637 (16,8%) no Nível 1. Há 332 IDs
presentes nos dois grupos: cada um conta nos dois, e os totais não se somam.

### Q2 — Qual o tempo médio de sessão em cada configuração?

| Média | Nível 0 | Nível 1 |
|---|---|---|
| Por sessão, incluindo zeros de quem não acessou | 7,45 s (1.307) | 1,54 s (790) |
| Após o acesso | 19,75 s (493) | 11,24 s (108) |

Há 61 sessões sem duração (ausente na origem ou com dois valores conflitantes): ficam fora das
duas médias, sem imputação, e seguem nas métricas de acesso e conversão. A primeira média combina
frequência de acesso e tempo na página. Após o acesso, a diferença é de 8,5 s (IC 95% por
bootstrap: 6,2 a 10,9) e as medianas são 18,7 s e 12,4 s.

### Q3 — Qual é a taxa de conversão de cada configuração?

Conversão = sessões com acesso ÷ total de sessões do grupo.

| | Nível 0 | Nível 1 |
|---|---|---|
| Sessões com acesso | 550 de 1.364 | 112 de 794 |
| Taxa (IC 95% de Wilson) | 40,3% (37,8 a 42,9%) | 14,1% (11,9 a 16,7%) |

Diferença de +26,2 p.p.; a taxa do Nível 0 é 2,86 vezes a do Nível 1.

![Taxa de conversão por grupo](reports/figures/07_q3_conversao.png)

### Q4 — A diferença é estatisticamente significativa?

**Sim:** +26,2 p.p. (IC 95% de Newcombe: +22,6 a +29,7), teste bilateral de duas proporções com
p < 0,001 (α = 0,05). O teste supõe observações independentes, e há IDs com várias sessões; por
isso a comparação é repetida em outras unidades:

| Comparação | Nível 0 × Nível 1 | Diferença |
|---|---|---|
| Sessão (principal) | 40,3% × 14,1% | +26,2 p.p. |
| Sessão, sem os 332 IDs presentes nos dois grupos | 40,2% × 14,7% | +25,5 p.p. |
| Usuário, sem esses IDs | 48,5% × 16,4% | +32,1 p.p. |
| Usuário, grupo da primeira exposição | 49,0% × 16,3% | +32,7 p.p. |

A direção se mantém e a magnitude muda com a unidade. O erro-padrão agrupado por ID não altera a
conclusão. Uma regressão logística ajustada por dispositivo, país e período resulta em *odds ratio*
de 4,1 (IC 95%: 3,3 a 5,2), uma razão de chances, não de taxas. Significância não demonstra
causalidade.

### Q5 — Quais insights ajudam a navegação e o engajamento?

- **Dispositivos:** diferenças próximas no Desktop (39,4% × 12,5%; +26,8 p.p.), no Smartphone
  (42,5% × 16,7%; +25,8) e no Tablet (39,1% × 13,5%; +25,6).
- **Países:** Nível 0 à frente nos oito, de +21,8 a +37,8 p.p., significativo após a correção de
  Holm. A Alemanha tem só 3 conversões no Nível 1, e sua diferença é pouco precisa.
- **Heterogeneidade:** os testes de interação não detectaram variação do efeito por dispositivo
  (p ≈ 0,80), país (p ≈ 0,17) ou período (p ≈ 0,72). Isso não comprova efeitos equivalentes.
- **Permanência:** após o acesso, 122 de 493 sessões do Nível 0 (24,7%) passam de 30 s, contra 1 de
  108 (0,9%) do Nível 1. Só com os acessos de até 30 s, as duas médias são de 11,1 s. O corte é
  exploratório, e tempo maior não demonstra satisfação.

![Conversão por segmento](reports/figures/09_q5_segmentos.png)

### Q6 — Há tendência ao longo do dia?

| Período | Nível 0 | Nível 1 | Diferença |
|---|---|---|---|
| Madrugada (00–05 h) | 31,2% | 11,1% | +20,1 p.p. |
| Manhã (06–11 h) | 45,8% | 17,6% | +28,3 p.p. |
| Tarde (12–17 h) | 45,9% | 14,7% | +31,2 p.p. |
| Noite (18–23 h) | 35,4% | 12,9% | +22,5 p.p. |

As taxas variam no dia e o Nível 0 fica à frente nas quatro faixas. É um único dia (01/06/2024, um
sábado), com fuso desconhecido: não descreve um padrão recorrente.

![Conversão ao longo do dia](reports/figures/12_q6_conversao_no_dia.png)

### Q7 — Quais recomendações para otimizar a navegação?

**Priorizar o acesso direto à página de interesse no menu lateral.** A cada 1.000 sessões, são
cerca de 403 acessos no Nível 0 e 141 no Nível 1: **+262 acessos**, considerando a manutenção das
taxas observadas. Não é uma previsão causal garantida.

Aplicações propostas, sem garantia do mesmo benefício em outras páginas:

1. **Visibilidade:** destacar funcionalidades prioritárias no primeiro nível.
2. **Hierarquia:** reduzir etapas de navegação para tarefas prioritárias.
3. **Consistência:** manter uma estrutura de navegação comum entre dispositivos.

## Limitações

- **Um único dia de dados:** não separa efeito de novidade nem variação semanal.
- **Distribuição das sessões entre os grupos:** a amostra tem 63,2% das sessões no Nível 0 e
  36,8% no Nível 1. A proporção planejada e a unidade de sorteio não podem ser determinadas apenas
  pelos registros. Contra uma referência hipotética de 50/50, que não se assume ser o plano do
  teste, a divisão é incompatível (p < 0,001). Comparar taxas não elimina viés de seleção.
- **IDs:** 332 dos 1.295 (25,6%) aparecem nos dois grupos. Um ID não é necessariamente uma pessoa.
- **Causalidade:** a comparação não identifica por que o acesso difere; uma leitura causal depende
  de confirmar o desenho da alocação e a instrumentação.

## Arquitetura

```mermaid
flowchart LR
    A[Excel] --> B[Python] --> C[BigQuery] --> D[Power BI]
```

- **Excel:** base original (`data/raw/`), nunca editada.
- **Python:** valida, limpa, roda a estatística e monta as tabelas de saída.
- **BigQuery:** armazena as tabelas publicadas, de onde o Power BI importa.
- **Power BI:** apresenta o relatório. P-valores, IC das diferenças e testes por segmento vêm do
  Python; medidas DAX calculam taxas, contagens, médias e ICs por período no contexto do filtro.

## Como rodar

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev]"

python main.py                  # análises completas; tabelas de saída em data/processed/
ruff check .
pytest
```

`main.py` lê `data/raw/ab_test_data.xlsx`, aplica a limpeza, roda as análises e grava as tabelas
que alimentam o dashboard (a descrição de cada coluna está em `src/abtest/tables.py`):

| Tabela | Conteúdo |
|---|---|
| `resultados_teste` | Um registro por unidade de análise: taxas, diferença com IC, p-valor, tempo, engajamento, odds ratio e SRM |
| `serie_temporal` | Conversão por hora, por período do dia e acumulada, por grupo |
| `segmentos` | Diferença de conversão por dispositivo, país e período, com p-valor ajustado por Holm |
| `qualidade_dados` | Linhas antes e depois de cada passo da limpeza |
| `ab_clean` | Base limpa, uma linha por sessão |

A publicação no BigQuery é opcional. Para usar um projeto próprio (Sandbox gratuito), preencha
`GCP_PROJECT_ID` no `.env` (modelo em `.env.example`) e rode `python main.py --publish bigquery`;
o primeiro uso pede login na conta Google. O dashboard interativo foi desenvolvido no Power BI e disponibilizado
separadamente para avaliação.

## Estrutura

```
data/raw/          # dados originais (versionados, nunca editados)
data/processed/    # saídas geradas para o dashboard (não versionadas)
notebooks/         # analise.ipynb: o processo e as respostas em gráficos
reports/figures/   # figuras geradas pelo notebook
src/abtest/        # código da análise
tests/             # testes (pytest)
main.py            # pipeline ponta a ponta
```

O pipeline é linear: `load_raw → prepare → build_output_tables → Sink`.

| Módulo | Responsabilidade |
|---|---|
| `config.py` | Caminhos, colunas, parâmetros estatísticos e configuração do BigQuery |
| `loader.py` | Leitura do xlsx e validação de schema (colunas, tipos, domínios) |
| `preparation.py` | Limpeza (duplicatas, quase-duplicatas, IDs nos dois grupos) e colunas derivadas |
| `stats.py` | Testes e intervalos: SRM, z-test, Wilson, Newcombe, MDE, Mann-Whitney, bootstrap, Holm, regressão logística |
| `analyzer.py` | `ABTestAnalyzer`: um método por questão (`q1()` … `q6()`), resultados em dataclasses |
| `tables.py` | Catálogo das tabelas de saída: colunas, tipos e descrições |
| `export.py` | Montagem das tabelas e destinos de publicação (`CsvSink`, `BigQuerySink`) |

## Definições adotadas

- **Acesso à página** = `converted == 1`.
- **Unidade de análise principal** = **sessão** (registro após o tratamento). A unidade de sorteio
  não consta no enunciado. O plano inicial considerava o usuário; a exploração mostrou que país,
  dispositivo e grupo mudam entre sessões do mesmo ID como se fossem sorteados, e a sessão passou a
  ser a unidade, com a visão por usuário como sensibilidade. Esse padrão não prova o mecanismo de
  sorteio. A Q1 é respondida em IDs distintos, como pede o enunciado.
- **Métrica primária** = taxa de conversão por sessão.
- **Métricas secundárias** = tempo na página (por sessão e após o acesso).
- **Nível de significância** α = 0,05, teste bilateral.
- **IDs nos dois grupos**: mantidos na análise principal. Na sensibilidade, são excluídos ou
  atribuídos ao grupo da primeira exposição.
- **Duplicatas**: exatas são removidas; registros da mesma sessão que divergem só na duração viram
  uma sessão com duração nula. Tudo antes de qualquer métrica.
- **Múltiplas comparações (segmentos)**: correção de Holm.

No notebook estão ainda o tratamento dos dados passo a passo (seção 2), as comparações por unidade
de análise (Q3 e Q4), os testes por segmento com Holm (Q5 e Q6), os quartis e medianas (Q2) e a
evolução acumulada (Q6).
