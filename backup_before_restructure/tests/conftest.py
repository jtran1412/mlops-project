"""
Pytest configuration and fixtures for the MLOps Stock Prediction Pipeline.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import sys

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from src.data.stock_data import StockDataLoader, get_feature_columns
from src.models.predictors import RegressionPredictor, ClassificationPredictor
from src.utils.helpers import ModelRegistry

@pytest.fixture
def sample_stock_data():
    """Create sample stock data for testing."""
    dates = pd.date_range(start='2024-01-01', end='2024-12-31', freq='D')
    dates = dates[dates.weekday < 5]  # Only weekdays
    
    np.random.seed(42)
    n_days = len(dates)
    
    # Generate realistic stock price data
    initial_price = 100.0
    returns = np.random.normal(0.001, 0.02, n_days)  # Daily returns
    prices = [initial_price]
    
    for ret in returns[1:]:
        prices.append(prices[-1] * (1 + ret))
    
    data = []
    for i, (date, price) in enumerate(zip(dates, prices)):
        # Create OHLCV data
        high = price * (1 + abs(np.random.normal(0, 0.01)))
        low = price * (1 - abs(np.random.normal(0, 0.01)))
        open_price = prices[i-1] if i > 0 else price
        volume = np.random.randint(1000000, 10000000)
        
        data.append({
            'Date': date,
            'Ticker': 'TEST',
            'Open': open_price,
            'High': high,
            'Low': low,
            'Close': price,
            'Volume': volume
        })
    
    return pd.DataFrame(data)

@pytest.fixture
def sample_ml_data():
    """Create ML-ready sample data with features and targets."""
    loader = StockDataLoader()
    
    # Create minimal sample data
    dates = pd.date_range(start='2024-01-01', periods=100, freq='D')
    dates = dates[dates.weekday < 5][:50]  # 50 trading days
    
    np.random.seed(42)
    data = []
    
    for i, date in enumerate(dates):
        price = 100 + np.random.normal(0, 5)
        data.append({
            'Date': date,
            'Ticker': 'TEST',
            'Open': price + np.random.normal(0, 1),
            'High': price + abs(np.random.normal(0, 2)),
            'Low': price - abs(np.random.normal(0, 2)),
            'Close': price,
            'Volume': np.random.randint(1000000, 5000000),
            'Price_Change': np.random.normal(0, 0.02),
            'Price_Change_2d': np.random.normal(0, 0.03),
            'Price_Change_5d': np.random.normal(0, 0.05),
            'MA_5': price + np.random.normal(0, 1),
            'MA_20': price + np.random.normal(0, 2),
            'MA_50': price + np.random.normal(0, 3),
            'Volatility_5d': abs(np.random.normal(0.02, 0.01)),
            'Volatility_20d': abs(np.random.normal(0.02, 0.01)),
            'Volume_Ratio': np.random.uniform(0.5, 2.0),
            'RSI': np.random.uniform(20, 80),
            'BB_Position': np.random.uniform(0, 1),
            'Next_Day_Return': np.random.normal(0, 0.02),
            'Next_Day_Direction': np.random.choice([0, 1]),
            'Next_5Day_Return': np.random.normal(0, 0.05),
            'Next_5Day_Direction': np.random.choice([0, 1])
        })
    
    return pd.DataFrame(data)

@pytest.fixture
def trained_regression_model(sample_ml_data):
    """Create a trained regression model for testing."""
    model = RegressionPredictor("linear")  # Use linear for faster training
    feature_cols = get_feature_columns()
    model.train(sample_ml_data, feature_cols)
    return model

@pytest.fixture
def trained_classification_model(sample_ml_data):
    """Create a trained classification model for testing."""
    model = ClassificationPredictor("logistic")  # Use logistic for faster training
    feature_cols = get_feature_columns()
    model.train(sample_ml_data, feature_cols)
    return model

@pytest.fixture
def test_model_registry(tmp_path):
    """Create a temporary model registry for testing."""
    registry_path = tmp_path / "test_registry.json"
    return ModelRegistry(str(registry_path))

@pytest.fixture
def api_client():
    """Create a test client for the FastAPI application."""
    from fastapi.testclient import TestClient
    from src.api.main import app
    
    return TestClient(app)
