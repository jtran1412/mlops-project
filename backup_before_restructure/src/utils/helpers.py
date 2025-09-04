"""
Utility functions for the MLOps Stock Prediction Pipeline.
"""

import pandas as pd
import numpy as np
import logging
import os
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
import joblib

def setup_logging(log_level: str = "INFO", log_dir: str = "logs"):
    """Set up logging configuration."""
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, f"mlops_pipeline_{datetime.now().strftime('%Y%m%d')}.log")
    
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )
    
    return logging.getLogger(__name__)

def ensure_dir_exists(directory: str):
    """Ensure directory exists, create if it doesn't."""
    os.makedirs(directory, exist_ok=True)

def save_json(data: Dict[Any, Any], filepath: str):
    """Save dictionary as JSON file."""
    ensure_dir_exists(os.path.dirname(filepath))
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2, default=str)

def load_json(filepath: str) -> Dict[Any, Any]:
    """Load JSON file as dictionary."""
    with open(filepath, 'r') as f:
        return json.load(f)

def calculate_returns(prices: pd.Series, periods: int = 1) -> pd.Series:
    """Calculate returns for given periods."""
    return prices.pct_change(periods=periods)

def calculate_sharpe_ratio(returns: pd.Series, risk_free_rate: float = 0.02) -> float:
    """Calculate Sharpe ratio for returns."""
    if len(returns) == 0 or returns.std() == 0:
        return 0.0
    
    excess_returns = returns.mean() - risk_free_rate / 252  # Daily risk-free rate
    return excess_returns / returns.std() * np.sqrt(252)  # Annualized

def calculate_max_drawdown(returns: pd.Series) -> float:
    """Calculate maximum drawdown."""
    cumulative = (1 + returns).cumprod()
    running_max = cumulative.expanding().max()
    drawdown = (cumulative - running_max) / running_max
    return drawdown.min()

def validate_data(df: pd.DataFrame, required_columns: List[str]) -> bool:
    """Validate that DataFrame has required columns and no all-NaN columns."""
    missing_columns = set(required_columns) - set(df.columns)
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")
    
    # Check for all-NaN columns
    all_nan_columns = df.columns[df.isnull().all()].tolist()
    if all_nan_columns:
        raise ValueError(f"Columns with all NaN values: {all_nan_columns}")
    
    return True

def split_by_date(df: pd.DataFrame, 
                  date_column: str = 'Date', 
                  train_ratio: float = 0.8) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Split DataFrame by date to avoid look-ahead bias."""
    df_sorted = df.sort_values(date_column)
    split_idx = int(len(df_sorted) * train_ratio)
    
    train_df = df_sorted.iloc[:split_idx].copy()
    test_df = df_sorted.iloc[split_idx:].copy()
    
    return train_df, test_df

def create_prediction_summary(actual: pd.Series, 
                            predicted: pd.Series, 
                            dates: pd.Series,
                            tickers: pd.Series) -> pd.DataFrame:
    """Create a summary DataFrame for predictions."""
    return pd.DataFrame({
        'Date': dates,
        'Ticker': tickers,
        'Actual': actual,
        'Predicted': predicted,
        'Error': actual - predicted,
        'Abs_Error': np.abs(actual - predicted)
    })

def calculate_model_metrics(actual: np.ndarray, predicted: np.ndarray, task_type: str = "regression") -> Dict[str, float]:
    """Calculate comprehensive model metrics."""
    from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score, accuracy_score, precision_score, recall_score, f1_score
    
    if task_type == "regression":
        return {
            'mse': mean_squared_error(actual, predicted),
            'mae': mean_absolute_error(actual, predicted),
            'rmse': np.sqrt(mean_squared_error(actual, predicted)),
            'r2': r2_score(actual, predicted),
            'mape': np.mean(np.abs((actual - predicted) / actual)) * 100
        }
    else:  # classification
        return {
            'accuracy': accuracy_score(actual, predicted),
            'precision': precision_score(actual, predicted, average='weighted'),
            'recall': recall_score(actual, predicted, average='weighted'),
            'f1': f1_score(actual, predicted, average='weighted')
        }

class ModelRegistry:
    """Simple model registry for tracking trained models."""
    
    def __init__(self, registry_path: str = "models/registry.json"):
        self.registry_path = registry_path
        ensure_dir_exists(os.path.dirname(registry_path))
        self.registry = self._load_registry()
    
    def _load_registry(self) -> Dict[str, Any]:
        """Load model registry from file."""
        if os.path.exists(self.registry_path):
            return load_json(self.registry_path)
        return {}
    
    def _save_registry(self):
        """Save model registry to file."""
        save_json(self.registry, self.registry_path)
    
    def register_model(self, 
                      model_name: str, 
                      model_path: str, 
                      metrics: Dict[str, float],
                      metadata: Dict[str, Any] = None):
        """Register a trained model."""
        model_info = {
            'model_path': model_path,
            'metrics': metrics,
            'registered_at': datetime.now().isoformat(),
            'metadata': metadata or {}
        }
        
        self.registry[model_name] = model_info
        self._save_registry()
    
    def get_model_info(self, model_name: str) -> Optional[Dict[str, Any]]:
        """Get information about a registered model."""
        return self.registry.get(model_name)
    
    def list_models(self) -> List[str]:
        """List all registered models."""
        return list(self.registry.keys())
    
    def get_best_model(self, metric: str, task_type: str = "regression") -> Optional[str]:
        """Get the best model based on a specific metric."""
        if not self.registry:
            return None
        
        best_model = None
        best_score = float('-inf') if task_type == "regression" else float('-inf')
        
        for model_name, model_info in self.registry.items():
            if metric in model_info['metrics']:
                score = model_info['metrics'][metric]
                if score > best_score:
                    best_score = score
                    best_model = model_name
        
        return best_model

def create_backtesting_report(predictions_df: pd.DataFrame, 
                            initial_capital: float = 10000) -> Dict[str, float]:
    """Create a simple backtesting report for trading strategy."""
    # Simple strategy: buy when predicted direction is 1, sell when 0
    predictions_df = predictions_df.copy()
    predictions_df['Position'] = predictions_df['Predicted_Direction'].shift(1)  # Use previous prediction
    predictions_df['Strategy_Return'] = predictions_df['Position'] * predictions_df['Actual_Return']
    
    # Calculate cumulative returns
    predictions_df['Cumulative_Strategy'] = (1 + predictions_df['Strategy_Return']).cumprod()
    predictions_df['Cumulative_Market'] = (1 + predictions_df['Actual_Return']).cumprod()
    
    # Calculate metrics
    strategy_returns = predictions_df['Strategy_Return'].dropna()
    market_returns = predictions_df['Actual_Return'].dropna()
    
    report = {
        'total_return_strategy': predictions_df['Cumulative_Strategy'].iloc[-1] - 1,
        'total_return_market': predictions_df['Cumulative_Market'].iloc[-1] - 1,
        'sharpe_ratio_strategy': calculate_sharpe_ratio(strategy_returns),
        'sharpe_ratio_market': calculate_sharpe_ratio(market_returns),
        'max_drawdown_strategy': calculate_max_drawdown(strategy_returns),
        'max_drawdown_market': calculate_max_drawdown(market_returns),
        'win_rate': (strategy_returns > 0).mean(),
        'total_trades': len(strategy_returns)
    }
    
    return report

# Logging setup
logger = setup_logging()
