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

ruff check .
pytest
```

## Estrutura

```
data/raw/          # dados originais (versionados, nunca editados)
data/processed/    # saídas geradas para o dashboard (não versionadas)
src/abtest/        # código da análise
tests/             # testes (pytest)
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
