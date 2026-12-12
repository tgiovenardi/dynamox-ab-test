# Teste A/B do menu lateral — Desafio Dynamox

## Objetivo

Determinar qual configuração do menu lateral leva a **mais acessos e conversões** para a página específica:

- **Nível 0**: acesso direto à página no menu lateral.
- **Nível 1**: a mesma página, dentro de uma aba mais geral.

## Resultado

**Recomendação: adotar o Nível 0 (acesso direto no menu lateral).** Ele converte 2,9 vezes mais
que o Nível 1 (40,3% × 14,1% das sessões), quem acessa a página fica mais tempo nela, e a
vantagem aparece em todos os devices, países e períodos do dia.

| Questão | Nível 0 | Nível 1 | Leitura |
|---|---|---|---|
| **Q1.** Sessões que acessaram a página | 550 de 1.364 (40,3%) | 112 de 794 (14,1%) | Mais acessos no Nível 0, em número e em proporção. Por usuário, sem os 332 `user_id` presentes nos dois grupos: 48,5% × 16,4% (319 de 658 × 50 de 305) |
| **Q2.** Tempo médio na página (entre sessões convertidas) | 19,8 s (mediana 18,7 s) | 11,2 s (mediana 12,4 s) | +8,5 s (IC 95%: 6,2 a 10,9; Mann-Whitney p ≈ 1e-7) |
| **Q3.** Taxa de conversão por sessão | 40,3% (IC 95%: 37,8–42,9%) | 14,1% (11,9–16,7%) | Métrica primária |
| **Q4.** A diferença é significativa? | | | Sim: +26,2 p.p. (IC 95%: 22,6 a 29,7), z = 12,7, p ≈ 4e-37 |
| **Q5.** Insights para a navegação | | | Ver abaixo |
| **Q6.** Conversão ao longo do dia | 31% a 46% | 11% a 18% | O Nível 0 vence em todos os períodos |
| **Q7.** Recomendações | | | Ver abaixo |

![Taxa de conversão por grupo](reports/figures/07_q3_conversao.png)

### Q4 — Por que o resultado é confiável

- O efeito mínimo detectável com 80% de poder é de 4,6 p.p.; a diferença observada é 5,7 vezes
  maior.
- Contando por usuário em vez de sessão, a diferença é ainda maior (+32 a +33 p.p.), nas duas
  regras para os `user_id` que aparecem nos dois grupos (sem os 332 ids repetidos, ou só a
  primeira exposição de cada um). Mantendo todos os ids, as taxas são 48,9% × 16,8%: a conclusão
  não muda nas três visões.
- Numa regressão logística ajustada por device, país e período do dia, as chances de conversão
  no Nível 0 são 4,1 vezes as do Nível 1 (IC 95%: 3,3 a 5,2), próximo do efeito bruto.

### Q5 — Insights para a navegação

- **O efeito é universal.** O Nível 0 converte mais em todos os 3 devices e 8 países, de +22 p.p.
  (Brasil) a +38 p.p. (Alemanha), todos significativos após a correção de Holm. O efeito não
  varia entre devices (teste de interação: p = 0,80): a vantagem não depende do tamanho da
  tela.
- **Mais acesso e mais uso.** Entre quem acessa, 25% das sessões do Nível 0 passam de 30 s,
  contra 1% no Nível 1. Combinando taxa e tempo, o engajamento esperado é de 8,0 s por sessão
  no Nível 0 contra 1,6 s no Nível 1 (+6,4 s; IC 95%: 5,5 a 7,3).
- **Leitura de produto.** Um clique a menos multiplica o acesso: a página tem demanda que a
  navegação em dois níveis esconde. Quem a encontra direto também a usa por mais tempo.

![Conversão por segmento](reports/figures/09_q5_segmentos.png)

### Q6 — Conversão ao longo do dia

| Período | Nível 0 | Nível 1 | Diferença |
|---|---|---|---|
| Madrugada (0–6 h) | 31,2% | 11,1% | +20,1 p.p. |
| Manhã (6–12 h) | 45,8% | 17,6% | +28,3 p.p. |
| Tarde (12–18 h) | 45,9% | 14,7% | +31,2 p.p. |
| Noite (18–24 h) | 35,4% | 12,9% | +22,5 p.p. |

A vantagem existe em todos os períodos e é maior no horário comercial, quando o uso provavelmente é
de trabalho e achar a página em um clique pesa mais. A taxa acumulada fica estável desde as
primeiras horas, então a conclusão não depende do momento em que o teste foi encerrado.

![Conversão ao longo do dia](reports/figures/12_q6_conversao_no_dia.png)

### Q7 — Recomendações

1. **Adotar o Nível 0** para esta página.
2. **Revisar a arquitetura do menu**: outras páginas muito usadas, hoje dentro de abas, podem ter
   o mesmo ganho com acesso direto. Vale priorizar por volume de uso e testar.
3. **Investigar a alocação do teste** antes do próximo experimento (ver limitações) e validar a
   divisão entre grupos já no primeiro dia.
4. **Medir o resultado de negócio**, não só o acesso: o que o usuário faz na página depois de
   chegar (uso da funcionalidade, retenção).

### Limitações

- **Divisão desbalanceada:** 63% das sessões ficaram no Nível 0, quando o esperado seria 50%
  (teste de SRM: p ≈ 1e-34). O desequilíbrio aparece em todos os segmentos, o que aponta para a
  regra de alocação ou de registro. As taxas não dependem do tamanho de cada grupo, e o efeito
  se mantém em todos os recortes, mas a causa deve ser entendida.
- **Um único dia de dados:** não dá para separar efeito de novidade nem variação por dia da
  semana.
- **`user_id` instável:** o mesmo id muda de país, device e grupo entre sessões, por isso a
  unidade principal é a sessão e a visão por usuário entra como sensibilidade.

### Próximos passos

Repetir o teste por pelo menos duas semanas, com divisão 50/50 verificada diariamente e um
identificador de usuário estável, e acompanhar uma métrica de resultado além do acesso.

A análise passo a passo, com todos os gráficos, está em
[`notebooks/analise.ipynb`](notebooks/analise.ipynb).

## Como rodar

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev]"

python main.py                  # análises completas; tabelas de saída em data/processed/
ruff check .
pytest
```

`main.py` lê `data/raw/ab_test_data.xlsx`, aplica a limpeza, roda as análises e grava as
tabelas que alimentam o dashboard:

| Tabela | Conteúdo |
|---|---|
| `resultados_teste` | Um registro por unidade de análise: taxas, diferença com IC, p-valor, tempo, engajamento, odds ratio e SRM |
| `serie_temporal` | Conversão por hora, por período do dia e acumulada, por grupo |
| `segmentos` | Diferença de conversão por device, país e período, com p-valor ajustado por Holm |
| `qualidade_dados` | Linhas antes e depois de cada passo da limpeza |
| `ab_clean` | Base limpa, uma linha por sessão |

A descrição de cada coluna está em `src/abtest/tables.py`.

### Dashboard e BigQuery

O dashboard não calcula nada: lê as tabelas que `python main.py --publish bigquery` carrega no
BigQuery. Para publicar num projeto próprio (BigQuery Sandbox, gratuito), preencha
`GCP_PROJECT_ID` no `.env` (modelo em `.env.example`) e rode o comando; o primeiro uso pede
login na conta Google.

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
| `preparation.py` | Limpeza (duplicatas, quase-duplicatas, marcação de `user_id` nos dois grupos) e colunas derivadas |
| `stats.py` | Testes e intervalos: SRM, z-test, Wilson, Newcombe, MDE, Mann-Whitney, bootstrap, Holm, regressão logística |
| `analyzer.py` | `ABTestAnalyzer`: um método por questão (`q1()` … `q6()`), resultados em dataclasses |
| `tables.py` | Catálogo das tabelas de saída: colunas, tipos e descrições |
| `export.py` | Montagem das tabelas e destinos de publicação (`CsvSink`, `BigQuerySink`) |

## Definições pré-registradas

Fixadas **antes** de olhar os resultados, para evitar escolher a análise mais conveniente.

- **Acesso à página** = `converted == 1`.
- **Unidade de análise principal** = **sessão**, a unidade em que o grupo é atribuído. O `user_id`
  não se comporta como identificador de uma pessoa: entre sessões do mesmo id, país, device e
  grupo variam como se fossem sorteados. A Q1 é respondida em usuários únicos, como pede o
  enunciado; a visão por usuário (converteu em pelo menos uma sessão) entra como sensibilidade.
- **Métrica primária** = taxa de conversão por sessão.
- **Métricas secundárias** = tempo de sessão entre convertidos; engajamento esperado (taxa × tempo condicional).
- **Nível de significância** α = 0,05, teste bilateral.
- **`user_id` nos dois grupos**: só marcado. Na visão por usuário, duas estratégias: excluir esses
  usuários ou atribuí-los ao grupo da primeira exposição.
- **Duplicatas**: exatas são removidas; registros da mesma sessão que divergem só na duração viram
  uma sessão com duração nula. Tudo antes de qualquer métrica.
- **Nulos de duração**: excluídos da métrica de duração, sem imputação.
- **Múltiplas comparações (segmentos)**: correção de Holm.
