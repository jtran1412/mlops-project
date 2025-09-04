"""
Configuration settings for the MLOps Stock Prediction Pipeline.
"""

import os
from dataclasses import dataclass
from typing import List, Dict, Any

@dataclass
class DataConfig:
    """Data-related configuration."""
    # Default S&P 500 tickers (top 20 for demo)
    DEFAULT_TICKERS: List[str] = None
    
    # Yahoo Finance settings
    DEFAULT_PERIOD: str = "2y"
    DEFAULT_INTERVAL: str = "1d"
    
    # Data storage
    DATA_DIR: str = "data"
    RAW_DATA_DIR: str = "data/raw"
    PROCESSED_DATA_DIR: str = "data/processed"
    
    def __post_init__(self):
        if self.DEFAULT_TICKERS is None:
            self.DEFAULT_TICKERS = [
                'AAPL', 'MSFT', 'AMZN', 'NVDA', 'GOOGL', 'TSLA', 'META', 'GOOG',
                'BRK-B', 'UNH', 'XOM', 'JNJ', 'JPM', 'V', 'PG', 'MA', 'HD', 'CVX', 'LLY', 'ABBV'
            ]

@dataclass
class ModelConfig:
    """Model-related configuration."""
    # Model storage
    MODELS_DIR: str = "models"
    
    # Training settings
    TEST_SIZE: float = 0.2
    RANDOM_STATE: int = 42
    
    # Cross-validation
    CV_FOLDS: int = 5
    
    # Model types
    REGRESSION_MODELS: List[str] = None
    CLASSIFICATION_MODELS: List[str] = None
    
    def __post_init__(self):
        if self.REGRESSION_MODELS is None:
            self.REGRESSION_MODELS = ["random_forest", "gradient_boost", "linear", "svr"]
        if self.CLASSIFICATION_MODELS is None:
            self.CLASSIFICATION_MODELS = ["random_forest", "gradient_boost", "logistic", "svc"]

@dataclass
class APIConfig:
    """API-related configuration."""
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False
    
    # API settings
    TITLE: str = "Stock Prediction API"
    VERSION: str = "1.0.0"
    DESCRIPTION: str = "MLOps Stock Prediction Pipeline API"

@dataclass
class Config:
    """Main configuration class."""
    data: DataConfig
    model: ModelConfig
    api: APIConfig
    
    # Environment
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    
    # Directories
    ROOT_DIR: str = "."
    LOGS_DIR: str = "logs"
    
    @classmethod
    def from_env(cls):
        """Create configuration from environment variables."""
        return cls(
            data=DataConfig(),
            model=ModelConfig(),
            api=APIConfig(
                HOST=os.getenv("API_HOST", "0.0.0.0"),
                PORT=int(os.getenv("API_PORT", "8000")),
                DEBUG=os.getenv("DEBUG", "false").lower() == "true"
            ),
            ENVIRONMENT=os.getenv("ENVIRONMENT", "development"),
            LOG_LEVEL=os.getenv("LOG_LEVEL", "INFO")
        )

# Global configuration instance
config = Config.from_env()

# Feature columns (defined here for consistency)
FEATURE_COLUMNS = [
    'Open', 'High', 'Low', 'Close', 'Volume',
    'Price_Change', 'Price_Change_2d', 'Price_Change_5d',
    'MA_5', 'MA_20', 'MA_50',
    'Volatility_5d', 'Volatility_20d',
    'Volume_Ratio', 'RSI', 'BB_Position'
]

TARGET_COLUMNS = [
    'Next_Day_Return', 'Next_Day_Direction', 
    'Next_5Day_Return', 'Next_5Day_Direction'
]
