from pathlib import Path

# Project paths
APP_DIR = Path(__file__).resolve().parent
BASE_DIR = APP_DIR.parent
DATA_DIR = APP_DIR / "data"

# Application details
APP_NAME = "MediRaksha AI"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = (
    "AI-powered healthcare medicine supply "
    "and inventory intelligence platform."
)

# Geographic configuration
REGION_NAME = "Vijayawada / NTR District"
COUNTRY = "India"

# Inventory risk thresholds
CRITICAL_STOCK_DAYS = 7
WARNING_STOCK_DAYS = 14

# Inventory planning assumptions
DEFAULT_SAFETY_STOCK_DAYS = 7
DEFAULT_REVIEW_PERIOD_DAYS = 14
DEFAULT_SERVICE_LEVEL_Z = 1.65

# Redistribution assumptions
MAX_TRANSFER_DISTANCE_KM = 75
MAX_TRANSFER_TIME_HOURS = 3
MINIMUM_SHELF_LIFE_ON_ARRIVAL_DAYS = 5
MINIMUM_TRANSFER_QUANTITY = 5

# Transport assumptions
ROAD_DISTANCE_FACTOR = 1.35
AVERAGE_TRANSPORT_SPEED_KMPH = 40
LOADING_TIME_HOURS = 0.5
ESTIMATED_ARRIVAL_DAYS = 1

# Warehouse reserve assumption
WAREHOUSE_RESERVE_PERCENTAGE = 30

# Forecasting configuration
HISTORY_DAYS = 90
FORECAST_HORIZON_DAYS = 30

# Real-time dashboard refresh intervals (seconds)
STOCK_REFRESH_SECONDS = 2
MAP_REFRESH_SECONDS = 4
EXPIRY_REFRESH_SECONDS = 5
PROCUREMENT_REFRESH_SECONDS = 5
NOTIFICATION_REFRESH_SECONDS = 2

# WebSocket configuration
WEBSOCKET_ENABLED = True

# All initial data is simulated
SIMULATED_DATA = True