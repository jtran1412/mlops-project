"""
Advanced ML models for stock prediction: LSTM and XGBoost.
Implements deep learning and gradient boosting approaches.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Any
import logging
from sklearn.preprocessing import MinMaxScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import joblib

# TensorFlow/Keras imports
try:
    import tensorflow as tf
    from tensorflow.keras.models import Sequential
    from tensorflow.keras.layers import LSTM, Dense, Dropout
    from tensorflow.keras.optimizers import Adam
    from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau
    TENSORFLOW_AVAILABLE = True
except ImportError:
    TENSORFLOW_AVAILABLE = False
    logging.warning("TensorFlow not available. LSTM models will not work.")

# XGBoost imports
try:
    import xgboost as xgb
    XGBOOST_AVAILABLE = True
except ImportError:
    XGBOOST_AVAILABLE = False
    logging.warning("XGBoost not available. XGBoost models will not work.")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LSTMPredictor:
    """LSTM model for stock price prediction."""
    
    def __init__(self, units: int = 50, dropout: float = 0.2, epochs: int = 100, 
                 batch_size: int = 32, sequence_length: int = 60):
        """
        Initialize LSTM predictor.
        
        Args:
            units: Number of LSTM units
            dropout: Dropout rate
            epochs: Training epochs
            batch_size: Batch size
            sequence_length: Length of input sequences
        """
        if not TENSORFLOW_AVAILABLE:
            raise ImportError("TensorFlow is required for LSTM models")
        
        self.units = units
        self.dropout = dropout
        self.epochs = epochs
        self.batch_size = batch_size
        self.sequence_length = sequence_length
        
        self.model = None
        self.scaler = MinMaxScaler()
        self.feature_scaler = MinMaxScaler()
        self.is_trained = False
        self.feature_columns = []
        
    def create_sequences(self, data: np.ndarray, target: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Create sequences for LSTM training."""
        X, y = [], []
        
        for i in range(self.sequence_length, len(data)):
            X.append(data[i-self.sequence_length:i])
            y.append(target[i])
        
        return np.array(X), np.array(y)
    
    def build_model(self, input_shape: Tuple[int, int]):
        """Build LSTM model architecture."""
        model = Sequential([
            LSTM(units=self.units, return_sequences=True, input_shape=input_shape),
            Dropout(self.dropout),
            
            LSTM(units=self.units//2, return_sequences=True),
            Dropout(self.dropout),
            
            LSTM(units=self.units//4, return_sequences=False),
            Dropout(self.dropout),
            
            Dense(units=25, activation='relu'),
            Dense(units=1)
        ])
        
        model.compile(
            optimizer=Adam(learning_rate=0.001),
            loss='mean_squared_error',
            metrics=['mae']
        )
        
        return model
    
    def train(self, df: pd.DataFrame, feature_columns: List[str], 
              target_column: str = "Next_Day_Return") -> Dict[str, float]:
        """Train LSTM model."""
        logger.info(f"🏋️ Training LSTM model with {self.units} units...")
        
        self.feature_columns = feature_columns
        
        # Prepare data
        X = df[feature_columns].values
        y = df[target_column].values
        
        # Scale features and target
        X_scaled = self.feature_scaler.fit_transform(X)
        y_scaled = self.scaler.fit_transform(y.reshape(-1, 1)).flatten()
        
        # Create sequences
        X_seq, y_seq = self.create_sequences(X_scaled, y_scaled)
        
        if len(X_seq) == 0:
            raise ValueError(f"Not enough data for sequence length {self.sequence_length}")
        
        # Train/test split
        X_train, X_test, y_train, y_test = train_test_split(
            X_seq, y_seq, test_size=0.2, random_state=42, shuffle=False
        )
        
        # Build model
        self.model = self.build_model((X_train.shape[1], X_train.shape[2]))
        
        # Callbacks
        early_stopping = EarlyStopping(
            monitor='val_loss', patience=10, restore_best_weights=True
        )
        reduce_lr = ReduceLROnPlateau(
            monitor='val_loss', factor=0.2, patience=5, min_lr=0.0001
        )
        
        # Train model
        history = self.model.fit(
            X_train, y_train,
            epochs=self.epochs,
            batch_size=self.batch_size,
            validation_data=(X_test, y_test),
            callbacks=[early_stopping, reduce_lr],
            verbose=0
        )
        
        # Evaluate
        train_pred_scaled = self.model.predict(X_train, verbose=0)
        test_pred_scaled = self.model.predict(X_test, verbose=0)
        
        # Inverse transform predictions
        train_pred = self.scaler.inverse_transform(train_pred_scaled).flatten()
        test_pred = self.scaler.inverse_transform(test_pred_scaled).flatten()
        
        # Inverse transform actual values
        y_train_actual = self.scaler.inverse_transform(y_train.reshape(-1, 1)).flatten()
        y_test_actual = self.scaler.inverse_transform(y_test.reshape(-1, 1)).flatten()
        
        # Calculate metrics
        metrics = {
            'train_mse': mean_squared_error(y_train_actual, train_pred),
            'test_mse': mean_squared_error(y_test_actual, test_pred),
            'train_mae': mean_absolute_error(y_train_actual, train_pred),
            'test_mae': mean_absolute_error(y_test_actual, test_pred),
            'train_r2': r2_score(y_train_actual, train_pred),
            'test_r2': r2_score(y_test_actual, test_pred),
            'final_train_loss': history.history['loss'][-1],
            'final_val_loss': history.history['val_loss'][-1]
        }
        
        self.is_trained = True
        logger.info(f"✅ LSTM model trained - Test R²: {metrics['test_r2']:.4f}")
        
        return metrics
    
    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Make predictions with LSTM model."""
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        # Prepare data
        X = df[self.feature_columns].values
        X_scaled = self.feature_scaler.transform(X)
        
        # Create sequences
        if len(X_scaled) < self.sequence_length:
            # Pad with last available data if not enough history
            padding = np.repeat(X_scaled[-1:], self.sequence_length - len(X_scaled), axis=0)
            X_scaled = np.vstack([padding, X_scaled])
        
        X_seq = []
        for i in range(self.sequence_length, len(X_scaled) + 1):
            X_seq.append(X_scaled[i-self.sequence_length:i])
        
        if not X_seq:
            raise ValueError("Not enough data for prediction")
        
        X_seq = np.array(X_seq)
        
        # Predict
        pred_scaled = self.model.predict(X_seq, verbose=0)
        predictions = self.scaler.inverse_transform(pred_scaled).flatten()
        
        return predictions
    
    def save_model(self, filepath: str):
        """Save LSTM model and scalers."""
        if not self.is_trained:
            raise ValueError("Cannot save untrained model")
        
        # Save model
        model_path = filepath.replace('.joblib', '.h5')
        self.model.save(model_path)
        
        # Save scalers and metadata
        model_data = {
            'scaler': self.scaler,
            'feature_scaler': self.feature_scaler,
            'feature_columns': self.feature_columns,
            'units': self.units,
            'dropout': self.dropout,
            'sequence_length': self.sequence_length,
            'is_trained': self.is_trained
        }
        joblib.dump(model_data, filepath)
        
        logger.info(f"✅ LSTM model saved to {filepath} and {model_path}")
    
    def load_model(self, filepath: str):
        """Load LSTM model and scalers."""
        # Load metadata
        model_data = joblib.load(filepath)
        
        self.scaler = model_data['scaler']
        self.feature_scaler = model_data['feature_scaler']
        self.feature_columns = model_data['feature_columns']
        self.units = model_data['units']
        self.dropout = model_data['dropout']
        self.sequence_length = model_data['sequence_length']
        self.is_trained = model_data['is_trained']
        
        # Load model
        model_path = filepath.replace('.joblib', '.h5')
        self.model = tf.keras.models.load_model(model_path)
        
        logger.info(f"✅ LSTM model loaded from {filepath}")


class XGBoostPredictor:
    """XGBoost model for stock prediction."""
    
    def __init__(self, n_estimators: int = 100, max_depth: int = 6, 
                 learning_rate: float = 0.1, subsample: float = 1.0,
                 colsample_bytree: float = 1.0, random_state: int = 42):
        """
        Initialize XGBoost predictor.
        
        Args:
            n_estimators: Number of boosting rounds
            max_depth: Maximum tree depth
            learning_rate: Boosting learning rate
            subsample: Subsample ratio of training instances
            colsample_bytree: Subsample ratio of columns when constructing each tree
            random_state: Random seed
        """
        if not XGBOOST_AVAILABLE:
            raise ImportError("XGBoost is required for XGBoost models")
        
        self.model = xgb.XGBRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth,
            learning_rate=learning_rate,
            subsample=subsample,
            colsample_bytree=colsample_bytree,
            random_state=random_state,
            objective='reg:squarederror'
        )
        
        self.scaler = None  # XGBoost doesn't typically require scaling
        self.feature_columns = []
        self.is_trained = False
        
    def train(self, df: pd.DataFrame, feature_columns: List[str], 
              target_column: str = "Next_Day_Return") -> Dict[str, float]:
        """Train XGBoost model."""
        logger.info("🏋️ Training XGBoost model...")
        
        self.feature_columns = feature_columns
        
        # Prepare data
        X = df[feature_columns].values
        y = df[target_column].values
        
        # Train/test split
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        
        # Train model with early stopping
        self.model.fit(
            X_train, y_train,
            eval_set=[(X_test, y_test)],
            early_stopping_rounds=10,
            verbose=False
        )
        
        # Evaluate
        train_pred = self.model.predict(X_train)
        test_pred = self.model.predict(X_test)
        
        metrics = {
            'train_mse': mean_squared_error(y_train, train_pred),
            'test_mse': mean_squared_error(y_test, test_pred),
            'train_mae': mean_absolute_error(y_train, train_pred),
            'test_mae': mean_absolute_error(y_test, test_pred),
            'train_r2': r2_score(y_train, train_pred),
            'test_r2': r2_score(y_test, test_pred)
        }
        
        self.is_trained = True
        logger.info(f"✅ XGBoost model trained - Test R²: {metrics['test_r2']:.4f}")
        
        return metrics
    
    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Make predictions with XGBoost model."""
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        X = df[self.feature_columns].values
        predictions = self.model.predict(X)
        
        return predictions
    
    def save_model(self, filepath: str):
        """Save XGBoost model."""
        model_data = {
            'model': self.model,
            'feature_columns': self.feature_columns,
            'is_trained': self.is_trained
        }
        joblib.dump(model_data, filepath)
        logger.info(f"✅ XGBoost model saved to {filepath}")
    
    def load_model(self, filepath: str):
        """Load XGBoost model."""
        model_data = joblib.load(filepath)
        self.model = model_data['model']
        self.feature_columns = model_data['feature_columns']
        self.is_trained = model_data['is_trained']
        logger.info(f"✅ XGBoost model loaded from {filepath}")


class ModelComparison:
    """Compare different model types: Traditional ML, XGBoost, and LSTM."""
    
    def __init__(self):
        self.results = {}
    
    def compare_all_models(self, df: pd.DataFrame, feature_columns: List[str]) -> Dict[str, Dict[str, float]]:
        """Compare all available model types."""
        logger.info("🔍 Starting comprehensive model comparison...")
        
        results = {}
        
        # Traditional ML models (from existing implementation)
        from src.models.predictors import RegressionPredictor
        
        traditional_models = ["random_forest", "gradient_boost", "linear"]
        for model_name in traditional_models:
            try:
                model = RegressionPredictor(model_name)
                metrics = model.train(df, feature_columns)
                results[f"traditional_{model_name}"] = metrics
                logger.info(f"✅ {model_name}: R² = {metrics['test_r2']:.4f}")
            except Exception as e:
                logger.error(f"❌ {model_name} failed: {str(e)}")
        
        # XGBoost models
        if XGBOOST_AVAILABLE:
            xgb_configs = [
                {"n_estimators": 100, "max_depth": 6, "learning_rate": 0.1},
                {"n_estimators": 200, "max_depth": 4, "learning_rate": 0.05}
            ]
            
            for i, config in enumerate(xgb_configs):
                try:
                    model = XGBoostPredictor(**config)
                    metrics = model.train(df, feature_columns)
                    results[f"xgboost_{i+1}"] = metrics
                    logger.info(f"✅ XGBoost {i+1}: R² = {metrics['test_r2']:.4f}")
                except Exception as e:
                    logger.error(f"❌ XGBoost {i+1} failed: {str(e)}")
        
        # LSTM models
        if TENSORFLOW_AVAILABLE:
            lstm_configs = [
                {"units": 50, "epochs": 50, "sequence_length": 30},
                {"units": 100, "epochs": 30, "sequence_length": 60}
            ]
            
            for i, config in enumerate(lstm_configs):
                try:
                    model = LSTMPredictor(**config)
                    metrics = model.train(df, feature_columns)
                    results[f"lstm_{i+1}"] = metrics
                    logger.info(f"✅ LSTM {i+1}: R² = {metrics['test_r2']:.4f}")
                except Exception as e:
                    logger.error(f"❌ LSTM {i+1} failed: {str(e)}")
        
        self.results = results
        return results
    
    def get_best_model(self, metric: str = "test_r2") -> Tuple[str, float]:
        """Get the best performing model."""
        if not self.results:
            raise ValueError("No results available. Run comparison first.")
        
        best_model = None
        best_score = float('-inf')
        
        for model_name, metrics in self.results.items():
            if metric in metrics and metrics[metric] > best_score:
                best_score = metrics[metric]
                best_model = model_name
        
        return best_model, best_score
    
    def generate_comparison_report(self) -> pd.DataFrame:
        """Generate a comprehensive comparison report."""
        if not self.results:
            raise ValueError("No results available. Run comparison first.")
        
        report_data = []
        
        for model_name, metrics in self.results.items():
            report_data.append({
                'Model': model_name,
                'Test R²': metrics.get('test_r2', np.nan),
                'Test MSE': metrics.get('test_mse', np.nan),
                'Test MAE': metrics.get('test_mae', np.nan),
                'Train R²': metrics.get('train_r2', np.nan),
                'Overfitting': metrics.get('train_r2', 0) - metrics.get('test_r2', 0)
            })
        
        report_df = pd.DataFrame(report_data)
        report_df = report_df.sort_values('Test R²', ascending=False)
        
        return report_df


if __name__ == "__main__":
    # Demo usage
    from src.data.stock_data import StockDataLoader, get_feature_columns
    
    # Load data
    loader = StockDataLoader()
    data = loader.prepare_ml_dataset(tickers=['AAPL'], period="1y")
    features = get_feature_columns()
    
    # Run comparison
    comparison = ModelComparison()
    results = comparison.compare_all_models(data, features)
    
    # Generate report
    report = comparison.generate_comparison_report()
    print("\n📊 Model Comparison Report:")
    print(report)
