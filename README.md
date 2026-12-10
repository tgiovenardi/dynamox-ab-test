# Teste A/B do menu lateral — Desafio Dynamox

## Objetivo

Determinar qual configuração do menu lateral leva a **mais acessos e conversões** para a página específica:

- **Nível 0**: acesso direto à página no menu lateral.
- **Nível 1**: a mesma página, dentro de uma aba mais geral.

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

### Publicação no BigQuery (opcional)

As mesmas tabelas podem ser carregadas no BigQuery, de onde o dashboard lê os dados. O BigQuery
Sandbox é gratuito e não exige cartão de crédito.

1. Em [console.cloud.google.com/bigquery](https://console.cloud.google.com/bigquery), crie um
   projeto sem conta de faturamento (o rótulo "Sandbox" aparece ao lado do nome).
2. Copie `.env.example` para `.env` e preencha o ID do projeto: `GCP_PROJECT_ID=meu-projeto`.
3. Rode:

   ```bash
   python main.py --publish bigquery
   ```

   Na primeira execução o terminal mostra um link de login do Google (e tenta abri-lo no
   navegador). Depois de autorizar o acesso ao BigQuery, o token fica em cache local e as
   execuções seguintes não pedem login.

O pipeline cria o dataset `abtest` (localização `US`) e carrega as 5 tabelas, com a descrição de
cada tabela e coluna. Cada execução substitui as tabelas, então rodar de novo não duplica dados.
No Sandbox as tabelas expiram em 60 dias; basta rodar o comando outra vez para recriá-las.

## Estrutura

```
data/raw/          # dados originais (versionados, nunca editados)
data/processed/    # saídas geradas para o dashboard (não versionadas)
src/abtest/        # código da análise
tests/             # testes (pytest)
main.py            # pipeline ponta a ponta
```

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
