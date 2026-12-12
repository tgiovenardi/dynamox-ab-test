"""Configuração central do projeto: caminhos, schema dos dados e parâmetros estatísticos.

Todas as constantes usadas pelos demais módulos ficam aqui, para que nenhum valor
"mágico" (nome de coluna, caminho, nível de significância) apareça espalhado pelo código.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# --- Caminhos -----------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw" / "ab_test_data.xlsx"
RAW_SHEET_NAME = "ab_data"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

# --- BigQuery -----------------------------------------------------------------------------

# O ID do projeto do Google Cloud vem do `.env` (ver `.env.example`) ou de uma variável de
# ambiente; sem ele, o pipeline só grava os CSVs.
load_dotenv(PROJECT_ROOT / ".env")
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID") or None
BQ_DATASET = "abtest"
BQ_LOCATION = "US"

# --- Colunas ------------------------------------------------------------------------------

USER_ID = "user_id"
DEVICE = "device"
COUNTRY = "country"
TIMESTAMP = "timestamp"
GROUP = "group"
CONVERTED = "converted"
SESSION_DURATION = "session_duration"
HOUR_OF_DAY = "hour_of_day"

# Tipo esperado de cada coluna, na ordem do arquivo: "int", "float", "str" ou "datetime".
SCHEMA: dict[str, str] = {
    USER_ID: "int",
    DEVICE: "str",
    COUNTRY: "str",
    TIMESTAMP: "datetime",
    GROUP: "str",
    CONVERTED: "int",
    SESSION_DURATION: "float",
    HOUR_OF_DAY: "int",
}

# Únicas colunas em que nulos são aceitos na leitura (o tratamento fica na preparação).
NULLABLE_COLUMNS = (SESSION_DURATION,)

# --- Domínios válidos ---------------------------------------------------------------------

LEVEL_0 = "Nível 0"  # acesso direto à página no menu lateral
LEVEL_1 = "Nível 1"  # página dentro de uma aba mais geral
GROUPS = (LEVEL_0, LEVEL_1)

DEVICES = ("Desktop", "Smartphone", "Tablet")
COUNTRIES = (
    "Alemanha",
    "Austrália",
    "Brasil",
    "Canadá",
    "EUA",
    "França",
    "Índia",
    "Reino Unido",
)

# --- Colunas criadas na preparação --------------------------------------------------------

CONTAMINATED = "contaminado"  # user_id que aparece nos dois grupos
PERIOD = "periodo_dia"
DURATION_PROFILE = "perfil_duracao"

# Períodos do dia: limites de hora [início, fim) e rótulos.
PERIOD_BINS = (0, 6, 12, 18, 24)
PERIOD_LABELS = ("madrugada", "manhã", "tarde", "noite")

# Perfis de duração entre convertidos (s): os dados formam três grupos bem separados,
# em torno de ~4 s, ~19 s e de 30 a 64 s.
DURATION_PROFILE_BINS = (0, 10, 30, float("inf"))
DURATION_PROFILE_LABELS = ("curto", "médio", "longo")

# --- Parâmetros estatísticos --------------------------------------------------------------

ALPHA = 0.05  # nível de significância, teste bilateral (definição pré-registrada)
# Segmentos com menos conversões que isso no Nível 1 são sinalizados como pouco precisos.
MIN_CONVERSIONS = 10

# Limiar de alerta de SRM, mais rigoroso que ALPHA (referência da Microsoft ExP).
SRM_ALPHA = 0.0005

# Divisão esperada entre Nível 0 e Nível 1 para o teste de SRM. O enunciado não informa o
# desenho do teste; 50/50 é a hipótese padrão de um A/B com dois braços.
EXPECTED_SPLIT = (0.5, 0.5)

POWER = 0.80  # poder alvo para o efeito mínimo detectável
N_BOOTSTRAP = 10_000  # reamostragens do bootstrap
RANDOM_SEED = 42  # semente fixa: resultados do bootstrap reproduzíveis
