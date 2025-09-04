"""
Tests for utility functions.
"""

import pytest
import pandas as pd
import numpy as np
import json
import tempfile
import os

from src.utils.helpers import ModelRegistry, setup_logging, save_json, load_json


class TestModelRegistry:
    """Test the ModelRegistry class."""
    
    def test_init_new_registry(self, tmp_path):
        """Test creating a new model registry."""
        registry_path = tmp_path / "test_registry.json"
        registry = ModelRegistry(str(registry_path))
        
        assert registry.registry == {}
        assert registry.registry_path == str(registry_path)
    
    def test_register_model(self, test_model_registry):
        """Test registering a model."""
        metrics = {"accuracy": 0.85, "precision": 0.80}
        metadata = {"data_version": "v1.0", "features": 16}
        
        test_model_registry.register_model(
            "test_model",
            "/path/to/model.joblib",
            metrics,
            metadata
        )
        
        model_info = test_model_registry.get_model_info("test_model")
        assert model_info is not None
        assert model_info["model_path"] == "/path/to/model.joblib"
        assert model_info["metrics"] == metrics
        assert model_info["metadata"] == metadata
        assert "registered_at" in model_info
    
    def test_get_model_info_nonexistent(self, test_model_registry):
        """Test getting info for non-existent model."""
        model_info = test_model_registry.get_model_info("nonexistent")
        assert model_info is None
    
    def test_list_models(self, test_model_registry):
        """Test listing registered models."""
        # Register some models
        test_model_registry.register_model("model1", "/path1", {"acc": 0.8})
        test_model_registry.register_model("model2", "/path2", {"acc": 0.9})
        
        models = test_model_registry.list_models()
        assert "model1" in models
        assert "model2" in models
        assert len(models) == 2
    
    def test_get_best_model(self, test_model_registry):
        """Test getting the best model by metric."""
        # Register models with different performance
        test_model_registry.register_model("model1", "/path1", {"r2": 0.6, "accuracy": 0.75})
        test_model_registry.register_model("model2", "/path2", {"r2": 0.8, "accuracy": 0.85})
        test_model_registry.register_model("model3", "/path3", {"r2": 0.7, "accuracy": 0.80})
        
        # Test regression metric
        best_reg = test_model_registry.get_best_model("r2", "regression")
        assert best_reg == "model2"
        
        # Test classification metric
        best_clf = test_model_registry.get_best_model("accuracy", "classification")
        assert best_clf == "model2"
    
    def test_get_best_model_empty_registry(self, test_model_registry):
        """Test getting best model from empty registry."""
        best = test_model_registry.get_best_model("accuracy")
        assert best is None
    
    def test_registry_persistence(self, tmp_path):
        """Test that registry persists to disk."""
        registry_path = tmp_path / "persistent_registry.json"
        
        # Create registry and add model
        registry1 = ModelRegistry(str(registry_path))
        registry1.register_model("test_model", "/path", {"acc": 0.9})
        
        # Create new registry instance (should load from disk)
        registry2 = ModelRegistry(str(registry_path))
        model_info = registry2.get_model_info("test_model")
        
        assert model_info is not None
        assert model_info["metrics"]["acc"] == 0.9


class TestUtilityFunctions:
    """Test utility functions."""
    
    def test_setup_logging(self, tmp_path):
        """Test logging setup."""
        log_dir = str(tmp_path / "logs")
        logger = setup_logging("INFO", log_dir)
        
        assert logger is not None
        assert os.path.exists(log_dir)
        
        # Test logging
        logger.info("Test message")
        
        # Check that log file was created
        log_files = os.listdir(log_dir)
        assert len(log_files) > 0
        assert any(f.endswith('.log') for f in log_files)
    
    def test_save_and_load_json(self, tmp_path):
        """Test JSON save/load functions."""
        test_data = {
            "model_name": "test_model",
            "metrics": {"accuracy": 0.85},
            "features": ["feature1", "feature2"],
            "timestamp": "2024-01-01T00:00:00"
        }
        
        json_path = tmp_path / "test.json"
        
        # Save JSON
        save_json(test_data, str(json_path))
        assert json_path.exists()
        
        # Load JSON
        loaded_data = load_json(str(json_path))
        assert loaded_data == test_data
    
    def test_create_prediction_summary(self):
        """Test prediction summary creation."""
        from src.utils.helpers import create_prediction_summary
        
        actual = pd.Series([0.01, -0.02, 0.015])
        predicted = pd.Series([0.012, -0.018, 0.013])
        dates = pd.Series(pd.date_range('2024-01-01', periods=3))
        tickers = pd.Series(['AAPL', 'MSFT', 'GOOGL'])
        
        summary = create_prediction_summary(actual, predicted, dates, tickers)
        
        assert len(summary) == 3
        assert 'Date' in summary.columns
        assert 'Ticker' in summary.columns
        assert 'Actual' in summary.columns
        assert 'Predicted' in summary.columns
        assert 'Error' in summary.columns
        assert 'Abs_Error' in summary.columns
        
        # Check error calculations
        expected_errors = actual - predicted
        pd.testing.assert_series_equal(summary['Error'], expected_errors, check_names=False)
    
    def test_create_backtesting_report(self):
        """Test backtesting report creation."""
        from src.utils.helpers import create_backtesting_report
        
        # Create sample predictions DataFrame
        predictions_df = pd.DataFrame({
            'Predicted_Direction': [1, 0, 1, 1, 0],
            'Actual_Return': [0.02, -0.01, 0.015, -0.005, -0.02]
        })
        
        report = create_backtesting_report(predictions_df)
        
        assert 'total_return_strategy' in report
        assert 'total_return_market' in report
        assert 'sharpe_ratio_strategy' in report
        assert 'sharpe_ratio_market' in report
        assert 'max_drawdown_strategy' in report
        assert 'max_drawdown_market' in report
        assert 'win_rate' in report
        assert 'total_trades' in report
        
        # Check that values are reasonable
        assert isinstance(report['win_rate'], (int, float))
        assert 0 <= report['win_rate'] <= 1
        assert report['total_trades'] >= 0


class TestDataValidation:
    """Test data validation functions."""
    
    def test_validate_data_success(self):
        """Test successful data validation."""
        from src.utils.helpers import validate_data
        
        df = pd.DataFrame({
            'A': [1, 2, 3],
            'B': [4, 5, 6],
            'C': [7, 8, 9]
        })
        
        result = validate_data(df, ['A', 'B'])
        assert result is True
    
    def test_validate_data_missing_columns(self):
        """Test validation with missing columns."""
        from src.utils.helpers import validate_data
        
        df = pd.DataFrame({
            'A': [1, 2, 3],
            'B': [4, 5, 6]
        })
        
        with pytest.raises(ValueError, match="Missing required columns"):
            validate_data(df, ['A', 'B', 'C'])
    
    def test_validate_data_all_nan_columns(self):
        """Test validation with all-NaN columns."""
        from src.utils.helpers import validate_data
        
        df = pd.DataFrame({
            'A': [1, 2, 3],
            'B': [np.nan, np.nan, np.nan]
        })
        
        with pytest.raises(ValueError, match="Columns with all NaN values"):
            validate_data(df, ['A', 'B'])


class TestFinancialMetrics:
    """Test financial calculation functions."""
    
    def test_calculate_sharpe_ratio_normal_case(self):
        """Test Sharpe ratio calculation with normal returns."""
        from src.utils.helpers import calculate_sharpe_ratio
        
        # Create returns with positive mean
        returns = pd.Series([0.01, 0.02, -0.005, 0.015, 0.008])
        sharpe = calculate_sharpe_ratio(returns)
        
        assert isinstance(sharpe, (int, float))
        assert not np.isnan(sharpe)
        assert sharpe > 0  # Should be positive for positive mean returns
    
    def test_calculate_sharpe_ratio_edge_cases(self):
        """Test Sharpe ratio calculation edge cases."""
        from src.utils.helpers import calculate_sharpe_ratio
        
        # Empty series
        empty_returns = pd.Series([])
        sharpe_empty = calculate_sharpe_ratio(empty_returns)
        assert sharpe_empty == 0.0
        
        # Zero variance (constant returns)
        constant_returns = pd.Series([0.01, 0.01, 0.01, 0.01])
        sharpe_constant = calculate_sharpe_ratio(constant_returns)
        assert sharpe_constant == 0.0
    
    def test_calculate_max_drawdown_normal_case(self):
        """Test max drawdown calculation with normal returns."""
        from src.utils.helpers import calculate_max_drawdown
        
        # Returns that should create a drawdown
        returns = pd.Series([0.05, -0.02, -0.03, -0.01, 0.02, 0.01])
        max_dd = calculate_max_drawdown(returns)
        
        assert isinstance(max_dd, (int, float))
        assert max_dd <= 0  # Drawdown should be negative or zero
    
    def test_calculate_max_drawdown_only_positive_returns(self):
        """Test max drawdown with only positive returns."""
        from src.utils.helpers import calculate_max_drawdown
        
        # Only positive returns - should have no drawdown
        returns = pd.Series([0.01, 0.02, 0.015, 0.008])
        max_dd = calculate_max_drawdown(returns)
        
        assert max_dd == 0.0
