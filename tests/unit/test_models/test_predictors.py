"""
Tests for ML model functionality.
"""

import pytest
import pandas as pd
import numpy as np
import tempfile
import os

from src.models.predictors import RegressionPredictor, ClassificationPredictor, ModelComparison
from src.data.stock_data import get_feature_columns


class TestRegressionPredictor:
    """Test the RegressionPredictor class."""
    
    def test_init(self):
        """Test RegressionPredictor initialization."""
        model = RegressionPredictor("random_forest")
        assert model.model_type == "regression"
        assert model.model_name == "random_forest"
        assert not model.is_trained
    
    def test_init_invalid_model(self):
        """Test initialization with invalid model name."""
        model = RegressionPredictor("invalid_model")
        # Should default to random forest
        assert hasattr(model.model, 'n_estimators')
    
    def test_train_success(self, sample_ml_data):
        """Test successful model training."""
        model = RegressionPredictor("linear")
        feature_cols = get_feature_columns()
        
        metrics = model.train(sample_ml_data, feature_cols)
        
        assert model.is_trained
        assert isinstance(metrics, dict)
        assert 'test_r2' in metrics
        assert 'test_mse' in metrics
        assert 'test_mae' in metrics
    
    def test_predict_before_training(self, sample_ml_data):
        """Test prediction before training raises error."""
        model = RegressionPredictor("linear")
        
        with pytest.raises(ValueError, match="Model must be trained"):
            model.predict(sample_ml_data)
    
    def test_predict_after_training(self, trained_regression_model, sample_ml_data):
        """Test prediction after training."""
        predictions = trained_regression_model.predict(sample_ml_data.head(5))
        
        assert isinstance(predictions, np.ndarray)
        assert len(predictions) == 5
        assert all(isinstance(p, (int, float, np.number)) for p in predictions)
    
    def test_save_and_load_model(self, trained_regression_model, sample_ml_data):
        """Test model saving and loading."""
        with tempfile.NamedTemporaryFile(suffix='.joblib', delete=False) as f:
            model_path = f.name
        
        try:
            # Save model
            trained_regression_model.save_model(model_path)
            assert os.path.exists(model_path)
            
            # Load model
            new_model = RegressionPredictor()
            new_model.load_model(model_path)
            
            assert new_model.is_trained
            assert new_model.model_type == "regression"
            
            # Test that loaded model can make predictions
            predictions = new_model.predict(sample_ml_data.head(3))
            assert len(predictions) == 3
            
        finally:
            if os.path.exists(model_path):
                os.unlink(model_path)


class TestClassificationPredictor:
    """Test the ClassificationPredictor class."""
    
    def test_init(self):
        """Test ClassificationPredictor initialization."""
        model = ClassificationPredictor("random_forest")
        assert model.model_type == "classification"
        assert model.model_name == "random_forest"
        assert not model.is_trained
    
    def test_train_success(self, sample_ml_data):
        """Test successful model training."""
        model = ClassificationPredictor("logistic")
        feature_cols = get_feature_columns()
        
        metrics = model.train(sample_ml_data, feature_cols)
        
        assert model.is_trained
        assert isinstance(metrics, dict)
        assert 'test_accuracy' in metrics
        assert 'train_accuracy' in metrics
        assert 0 <= metrics['test_accuracy'] <= 1
    
    def test_predict_after_training(self, trained_classification_model, sample_ml_data):
        """Test prediction after training."""
        predictions, probabilities = trained_classification_model.predict(sample_ml_data.head(5))
        
        assert isinstance(predictions, np.ndarray)
        assert isinstance(probabilities, np.ndarray)
        assert len(predictions) == 5
        assert len(probabilities) == 5
        
        # Check predictions are binary
        assert all(p in [0, 1] for p in predictions)
        
        # Check probabilities are valid
        assert all(0 <= p <= 1 for p in probabilities)


class TestModelComparison:
    """Test the ModelComparison class."""
    
    def test_init(self):
        """Test ModelComparison initialization."""
        comparison = ModelComparison()
        assert hasattr(comparison, 'regression_models')
        assert hasattr(comparison, 'classification_models')
        assert len(comparison.regression_models) > 0
        assert len(comparison.classification_models) > 0
    
    def test_compare_regression_models(self, sample_ml_data):
        """Test regression model comparison."""
        comparison = ModelComparison()
        # Use only fast models for testing
        comparison.regression_models = ["linear"]
        
        results = comparison.compare_regression_models(
            sample_ml_data, 
            get_feature_columns()
        )
        
        assert isinstance(results, dict)
        assert "linear" in results
        assert 'test_r2' in results["linear"]
    
    def test_compare_classification_models(self, sample_ml_data):
        """Test classification model comparison."""
        comparison = ModelComparison()
        # Use only fast models for testing
        comparison.classification_models = ["logistic"]
        
        results = comparison.compare_classification_models(
            sample_ml_data,
            get_feature_columns()
        )
        
        assert isinstance(results, dict)
        assert "logistic" in results
        assert 'test_accuracy' in results["logistic"]
    
    def test_get_best_model_regression(self, sample_ml_data):
        """Test getting best regression model."""
        comparison = ModelComparison()
        comparison.regression_models = ["linear"]
        
        # First run comparison
        comparison.compare_regression_models(sample_ml_data, get_feature_columns())
        
        best_model = comparison.get_best_model("regression")
        assert best_model == "linear"
    
    def test_get_best_model_no_results(self):
        """Test getting best model with no results."""
        comparison = ModelComparison()
        
        with pytest.raises(ValueError, match="No results available"):
            comparison.get_best_model("regression")


class TestModelMetrics:
    """Test model evaluation metrics."""
    
    def test_calculate_model_metrics_regression(self):
        """Test regression metrics calculation."""
        from src.utils.helpers import calculate_model_metrics
        
        actual = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        predicted = np.array([1.1, 1.9, 3.1, 3.9, 5.1])
        
        metrics = calculate_model_metrics(actual, predicted, task_type="regression")
        
        assert 'mse' in metrics
        assert 'mae' in metrics
        assert 'r2' in metrics
        assert 'rmse' in metrics
        assert 'mape' in metrics
        
        assert metrics['mse'] > 0
        assert metrics['mae'] > 0
        assert metrics['rmse'] > 0
    
    def test_calculate_model_metrics_classification(self):
        """Test classification metrics calculation."""
        from src.utils.helpers import calculate_model_metrics
        
        actual = np.array([0, 1, 1, 0, 1, 0, 1, 1])
        predicted = np.array([0, 1, 0, 0, 1, 1, 1, 1])
        
        metrics = calculate_model_metrics(actual, predicted, task_type="classification")
        
        assert 'accuracy' in metrics
        assert 'precision' in metrics
        assert 'recall' in metrics
        assert 'f1' in metrics
        
        assert 0 <= metrics['accuracy'] <= 1
        assert 0 <= metrics['precision'] <= 1
        assert 0 <= metrics['recall'] <= 1
        assert 0 <= metrics['f1'] <= 1
