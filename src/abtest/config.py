"""Configuração central do projeto: caminhos, schema dos dados e parâmetros estatísticos.

Todas as constantes usadas pelos demais módulos ficam aqui, para que nenhum valor
"mágico" (nome de coluna, caminho, nível de significância) apareça espalhado pelo código.
"""

from pathlib import Path

# --- Caminhos -----------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw" / "ab_test_data.xlsx"
RAW_SHEET_NAME = "ab_data"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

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

# --- Parâmetros estatísticos --------------------------------------------------------------

ALPHA = 0.05  # nível de significância, teste bilateral (definição pré-registrada)
