"""
Stock prediction models using scikit-learn.
Implements both regression and classification approaches.
"""

import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score, GridSearchCV
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier, GradientBoostingRegressor, GradientBoostingClassifier
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.svm import SVR, SVC
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, mean_absolute_error, accuracy_score, classification_report, confusion_matrix
import joblib
import logging
from typing import Dict, Tuple, Any, List
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class StockPredictor:
    """Base class for stock prediction models."""
    
    def __init__(self, model_type: str = "regression"):
        self.model_type = model_type
        self.model = None
        self.scaler = StandardScaler()
        self.feature_columns = []
        self.is_trained = False
        
    def prepare_features(self, df: pd.DataFrame, feature_columns: List[str]) -> Tuple[np.ndarray, pd.Series]:
        """Prepare features for ML model."""
        # Store feature columns for later use
        self.feature_columns = feature_columns
        
        # Select features
        X = df[feature_columns].values
        
        # Scale features
        X_scaled = self.scaler.fit_transform(X)
        
        logger.info(f"✓ Features prepared: {X_scaled.shape}")
        return X_scaled, df.index
    
    def save_model(self, filepath: str):
        """Save trained model and scaler."""
        model_data = {
            'model': self.model,
            'scaler': self.scaler,
            'feature_columns': self.feature_columns,
            'model_type': self.model_type,
            'is_trained': self.is_trained
        }
        joblib.dump(model_data, filepath)
        logger.info(f"✓ Model saved to {filepath}")
    
    def load_model(self, filepath: str):
        """Load trained model and scaler."""
        model_data = joblib.load(filepath)
        self.model = model_data['model']
        self.scaler = model_data['scaler']
        self.feature_columns = model_data['feature_columns']
        self.model_type = model_data['model_type']
        self.is_trained = model_data['is_trained']
        logger.info(f"✓ Model loaded from {filepath}")


class RegressionPredictor(StockPredictor):
    """Stock return prediction using regression models."""
    
    def __init__(self, model_name: str = "random_forest"):
        super().__init__(model_type="regression")
        self.model_name = model_name
        self.model = self._get_model(model_name)
    
    def _get_model(self, model_name: str):
        """Get regression model by name."""
        models = {
            "random_forest": RandomForestRegressor(n_estimators=100, random_state=42),
            "gradient_boost": GradientBoostingRegressor(random_state=42),
            "linear": LinearRegression(),
            "svr": SVR(kernel='rbf')
        }
        return models.get(model_name, models["random_forest"])
    
    def train(self, df: pd.DataFrame, feature_columns: List[str], target_column: str = "Next_Day_Return") -> Dict[str, float]:
        """Train regression model."""
        logger.info(f"🏋️ Training {self.model_name} regression model...")
        
        # Prepare features and target
        X, _ = self.prepare_features(df, feature_columns)
        y = df[target_column].values
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # Train model
        self.model.fit(X_train, y_train)
        self.is_trained = True
        
        # Evaluate
        train_pred = self.model.predict(X_train)
        test_pred = self.model.predict(X_test)
        
        metrics = {
            'train_mse': mean_squared_error(y_train, train_pred),
            'test_mse': mean_squared_error(y_test, test_pred),
            'train_mae': mean_absolute_error(y_train, train_pred),
            'test_mae': mean_absolute_error(y_test, test_pred),
            'train_r2': self.model.score(X_train, y_train),
            'test_r2': self.model.score(X_test, y_test)
        }
        
        logger.info(f"✓ Model trained - Test R²: {metrics['test_r2']:.4f}, Test MAE: {metrics['test_mae']:.4f}")
        return metrics
    
    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Make predictions on new data."""
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        X = df[self.feature_columns].values
        X_scaled = self.scaler.transform(X)
        predictions = self.model.predict(X_scaled)
        
        return predictions


class ClassificationPredictor(StockPredictor):
    """Stock direction prediction using classification models."""
    
    def __init__(self, model_name: str = "random_forest"):
        super().__init__(model_type="classification")
        self.model_name = model_name
        self.model = self._get_model(model_name)
    
    def _get_model(self, model_name: str):
        """Get classification model by name."""
        models = {
            "random_forest": RandomForestClassifier(n_estimators=100, random_state=42),
            "gradient_boost": GradientBoostingClassifier(random_state=42),
            "logistic": LogisticRegression(random_state=42, max_iter=1000),
            "svc": SVC(kernel='rbf', probability=True, random_state=42)
        }
        return models.get(model_name, models["random_forest"])
    
    def train(self, df: pd.DataFrame, feature_columns: List[str], target_column: str = "Next_Day_Direction") -> Dict[str, float]:
        """Train classification model."""
        logger.info(f"🏋️ Training {self.model_name} classification model...")
        
        # Prepare features and target
        X, _ = self.prepare_features(df, feature_columns)
        y = df[target_column].values
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # Train model
        self.model.fit(X_train, y_train)
        self.is_trained = True
        
        # Evaluate
        train_pred = self.model.predict(X_train)
        test_pred = self.model.predict(X_test)
        
        metrics = {
            'train_accuracy': accuracy_score(y_train, train_pred),
            'test_accuracy': accuracy_score(y_test, test_pred),
            'train_score': self.model.score(X_train, y_train),
            'test_score': self.model.score(X_test, y_test)
        }
        
        # Detailed classification report
        logger.info("📊 Classification Report:")
        print(classification_report(y_test, test_pred))
        
        logger.info(f"✓ Model trained - Test Accuracy: {metrics['test_accuracy']:.4f}")
        return metrics
    
    def predict(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """Make predictions on new data."""
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        X = df[self.feature_columns].values
        X_scaled = self.scaler.transform(X)
        predictions = self.model.predict(X_scaled)
        probabilities = self.model.predict_proba(X_scaled)[:, 1]  # Probability of positive class
        
        return predictions, probabilities


class ModelComparison:
    """Compare multiple models and select the best one."""
    
    def __init__(self):
        self.regression_models = ["random_forest", "gradient_boost", "linear", "svr"]
        self.classification_models = ["random_forest", "gradient_boost", "logistic", "svc"]
        self.results = {}
    
    def compare_regression_models(self, df: pd.DataFrame, feature_columns: List[str], target_column: str = "Next_Day_Return") -> Dict[str, Dict[str, float]]:
        """Compare regression models."""
        logger.info("🔍 Comparing regression models...")
        
        results = {}
        
        for model_name in self.regression_models:
            try:
                predictor = RegressionPredictor(model_name)
                metrics = predictor.train(df, feature_columns, target_column)
                results[model_name] = metrics
                logger.info(f"✓ {model_name}: R² = {metrics['test_r2']:.4f}")
            except Exception as e:
                logger.error(f"✗ {model_name} failed: {str(e)}")
                continue
        
        self.results['regression'] = results
        return results
    
    def compare_classification_models(self, df: pd.DataFrame, feature_columns: List[str], target_column: str = "Next_Day_Direction") -> Dict[str, Dict[str, float]]:
        """Compare classification models."""
        logger.info("🔍 Comparing classification models...")
        
        results = {}
        
        for model_name in self.classification_models:
            try:
                predictor = ClassificationPredictor(model_name)
                metrics = predictor.train(df, feature_columns, target_column)
                results[model_name] = metrics
                logger.info(f"✓ {model_name}: Accuracy = {metrics['test_accuracy']:.4f}")
            except Exception as e:
                logger.error(f"✗ {model_name} failed: {str(e)}")
                continue
        
        self.results['classification'] = results
        return results
    
    def get_best_model(self, task_type: str = "regression") -> str:
        """Get the best performing model."""
        if task_type not in self.results:
            raise ValueError(f"No results available for {task_type}")
        
        results = self.results[task_type]
        
        if task_type == "regression":
            # Best model by test R²
            best_model = max(results.keys(), key=lambda k: results[k]['test_r2'])
            best_score = results[best_model]['test_r2']
            logger.info(f"🏆 Best regression model: {best_model} (R² = {best_score:.4f})")
        else:
            # Best model by test accuracy
            best_model = max(results.keys(), key=lambda k: results[k]['test_accuracy'])
            best_score = results[best_model]['test_accuracy']
            logger.info(f"🏆 Best classification model: {best_model} (Accuracy = {best_score:.4f})")
        
        return best_model


def create_model_ensemble(df: pd.DataFrame, feature_columns: List[str]) -> Tuple[RegressionPredictor, ClassificationPredictor]:
    """Create ensemble of best performing models."""
    logger.info("🎯 Creating model ensemble...")
    
    # Compare models
    comparison = ModelComparison()
    comparison.compare_regression_models(df, feature_columns)
    comparison.compare_classification_models(df, feature_columns)
    
    # Get best models
    best_regression = comparison.get_best_model("regression")
    best_classification = comparison.get_best_model("classification")
    
    # Train final models
    reg_predictor = RegressionPredictor(best_regression)
    reg_predictor.train(df, feature_columns)
    
    clf_predictor = ClassificationPredictor(best_classification)
    clf_predictor.train(df, feature_columns)
    
    return reg_predictor, clf_predictor


if __name__ == "__main__":
    # Demo usage
    from src.data.stock_data import StockDataLoader, get_feature_columns
    
    # Load data
    loader = StockDataLoader()
    data = loader.prepare_ml_dataset(period="1y")
    features = get_feature_columns()
    
    # Create and compare models
    reg_model, clf_model = create_model_ensemble(data, features)
    
    # Save models
    os.makedirs("models", exist_ok=True)
    reg_model.save_model("models/regression_model.joblib")
    clf_model.save_model("models/classification_model.joblib")
