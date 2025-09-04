"""
MLflow experiment tracking for stock prediction models.
Tracks experiments, parameters, metrics, and model artifacts.
"""

import mlflow
import mlflow.sklearn
import mlflow.tensorflow
import mlflow.xgboost
from mlflow.tracking import MlflowClient
import pandas as pd
import numpy as np
from datetime import datetime
import json
import os
from typing import Dict, Any, List, Optional, Tuple
import logging

from src.data.stock_data import StockDataLoader, get_feature_columns
from src.models.predictors import RegressionPredictor, ClassificationPredictor
from src.utils.helpers import calculate_model_metrics, ModelRegistry

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MLflowExperimentTracker:
    """MLflow experiment tracking for stock prediction models."""
    
    def __init__(self, experiment_name: str = "stock_prediction_experiments", tracking_uri: str = None):
        """
        Initialize MLflow experiment tracker.
        
        Args:
            experiment_name: Name of the MLflow experiment
            tracking_uri: MLflow tracking server URI (None for local)
        """
        self.experiment_name = experiment_name
        
        # Set tracking URI (local by default)
        if tracking_uri:
            mlflow.set_tracking_uri(tracking_uri)
        else:
            # Use local SQLite database
            os.makedirs("mlruns", exist_ok=True)
            mlflow.set_tracking_uri("sqlite:///mlruns/mlflow.db")
        
        # Set or create experiment
        try:
            self.experiment_id = mlflow.create_experiment(experiment_name)
        except mlflow.exceptions.MlflowException:
            # Experiment already exists
            experiment = mlflow.get_experiment_by_name(experiment_name)
            self.experiment_id = experiment.experiment_id
        
        mlflow.set_experiment(experiment_name)
        
        self.client = MlflowClient()
        logger.info(f"✅ MLflow tracker initialized - Experiment: {experiment_name}")
    
    def start_run(self, run_name: str = None, tags: Dict[str, str] = None) -> str:
        """
        Start a new MLflow run.
        
        Args:
            run_name: Name for the run
            tags: Dictionary of tags
            
        Returns:
            Run ID
        """
        run_tags = {
            "project": "stock_prediction",
            "version": "1.0.0",
            "environment": "development",
            "timestamp": datetime.now().isoformat()
        }
        
        if tags:
            run_tags.update(tags)
        
        run = mlflow.start_run(run_name=run_name, tags=run_tags)
        return run.info.run_id
    
    def log_dataset_info(self, data: pd.DataFrame, dataset_name: str = "stock_data"):
        """Log dataset information."""
        mlflow.log_param(f"{dataset_name}_shape", f"{data.shape[0]}x{data.shape[1]}")
        mlflow.log_param(f"{dataset_name}_start_date", data['Date'].min().strftime('%Y-%m-%d'))
        mlflow.log_param(f"{dataset_name}_end_date", data['Date'].max().strftime('%Y-%m-%d'))
        mlflow.log_param(f"{dataset_name}_tickers", sorted(data['Ticker'].unique()))
        mlflow.log_param(f"{dataset_name}_features", len(get_feature_columns()))
        
        # Log data quality metrics
        missing_pct = data.isnull().sum().sum() / (data.shape[0] * data.shape[1]) * 100
        mlflow.log_metric(f"{dataset_name}_missing_percentage", missing_pct)
        
        # Log target distribution
        if 'Next_Day_Direction' in data.columns:
            pos_ratio = data['Next_Day_Direction'].mean()
            mlflow.log_metric(f"{dataset_name}_positive_ratio", pos_ratio)
    
    def log_model_params(self, model, model_name: str):
        """Log model parameters."""
        if hasattr(model, 'get_params'):
            params = model.get_params()
            for param, value in params.items():
                mlflow.log_param(f"{model_name}_{param}", str(value))
        
        mlflow.log_param(f"{model_name}_type", type(model).__name__)
    
    def log_training_metrics(self, metrics: Dict[str, float], model_name: str):
        """Log training metrics."""
        for metric_name, value in metrics.items():
            mlflow.log_metric(f"{model_name}_{metric_name}", value)
    
    def log_model_artifact(self, model, model_name: str, model_type: str = "sklearn"):
        """Log model as MLflow artifact."""
        if model_type == "sklearn":
            mlflow.sklearn.log_model(model, f"{model_name}_model")
        elif model_type == "tensorflow":
            mlflow.tensorflow.log_model(model, f"{model_name}_model")
        elif model_type == "xgboost":
            mlflow.xgboost.log_model(model, f"{model_name}_model")
        else:
            # Generic Python model
            mlflow.pyfunc.log_model(f"{model_name}_model", python_model=model)
    
    def log_feature_importance(self, model, feature_names: List[str], model_name: str):
        """Log feature importance if available."""
        if hasattr(model, 'feature_importances_'):
            importance_df = pd.DataFrame({
                'feature': feature_names,
                'importance': model.feature_importances_
            }).sort_values('importance', ascending=False)
            
            # Log top 10 features as parameters
            for i, (_, row) in enumerate(importance_df.head(10).iterrows()):
                mlflow.log_param(f"{model_name}_top_feature_{i+1}", 
                               f"{row['feature']}:{row['importance']:.4f}")
            
            # Save full importance as artifact
            importance_path = f"{model_name}_feature_importance.csv"
            importance_df.to_csv(importance_path, index=False)
            mlflow.log_artifact(importance_path)
            os.remove(importance_path)  # Clean up
    
    def log_predictions(self, y_true: np.ndarray, y_pred: np.ndarray, 
                       model_name: str, task_type: str = "regression"):
        """Log prediction results."""
        # Calculate and log metrics
        metrics = calculate_model_metrics(y_true, y_pred, task_type)
        for metric_name, value in metrics.items():
            mlflow.log_metric(f"{model_name}_final_{metric_name}", value)
        
        # Save predictions as artifact
        pred_df = pd.DataFrame({
            'actual': y_true,
            'predicted': y_pred,
            'error': y_true - y_pred if task_type == "regression" else None
        })
        
        pred_path = f"{model_name}_predictions.csv"
        pred_df.to_csv(pred_path, index=False)
        mlflow.log_artifact(pred_path)
        os.remove(pred_path)  # Clean up
    
    def compare_models(self, experiment_name: str = None) -> pd.DataFrame:
        """Compare models from experiment runs."""
        exp_name = experiment_name or self.experiment_name
        experiment = mlflow.get_experiment_by_name(exp_name)
        
        runs = mlflow.search_runs(experiment_ids=[experiment.experiment_id])
        
        if runs.empty:
            logger.warning("No runs found in experiment")
            return pd.DataFrame()
        
        # Select relevant columns for comparison
        comparison_cols = [
            'run_id', 'start_time', 'status', 'tags.model_type',
            'params.model_name', 'metrics.test_r2', 'metrics.test_accuracy',
            'metrics.test_mse', 'metrics.test_mae'
        ]
        
        available_cols = [col for col in comparison_cols if col in runs.columns]
        comparison_df = runs[available_cols].copy()
        
        # Sort by performance metrics
        if 'metrics.test_r2' in comparison_df.columns:
            comparison_df = comparison_df.sort_values('metrics.test_r2', ascending=False)
        elif 'metrics.test_accuracy' in comparison_df.columns:
            comparison_df = comparison_df.sort_values('metrics.test_accuracy', ascending=False)
        
        return comparison_df
    
    def get_best_model(self, metric: str = "test_r2", task_type: str = "regression") -> Optional[str]:
        """Get the best model run ID based on a metric."""
        runs = mlflow.search_runs(experiment_ids=[self.experiment_id])
        
        if runs.empty:
            return None
        
        metric_col = f"metrics.{metric}"
        if metric_col not in runs.columns:
            logger.warning(f"Metric {metric} not found in runs")
            return None
        
        # Get best run (highest value for most metrics)
        best_run = runs.loc[runs[metric_col].idxmax()]
        return best_run['run_id']
    
    def load_model(self, run_id: str, model_name: str):
        """Load a model from MLflow."""
        model_uri = f"runs:/{run_id}/{model_name}_model"
        return mlflow.pyfunc.load_model(model_uri)
    
    def end_run(self):
        """End the current MLflow run."""
        mlflow.end_run()


class ExperimentRunner:
    """Run comprehensive model experiments with MLflow tracking."""
    
    def __init__(self, tracker: MLflowExperimentTracker):
        self.tracker = tracker
        self.data_loader = StockDataLoader()
    
    def run_baseline_experiments(self, data: pd.DataFrame) -> Dict[str, str]:
        """Run baseline model experiments."""
        feature_cols = get_feature_columns()
        results = {}
        
        # Regression models
        regression_models = ["random_forest", "gradient_boost", "linear", "svr"]
        for model_name in regression_models:
            run_id = self.tracker.start_run(
                run_name=f"baseline_regression_{model_name}",
                tags={"model_type": "regression", "experiment_type": "baseline"}
            )
            
            try:
                # Train model
                model = RegressionPredictor(model_name)
                metrics = model.train(data, feature_cols)
                
                # Log everything
                self.tracker.log_dataset_info(data)
                self.tracker.log_model_params(model.model, model_name)
                self.tracker.log_training_metrics(metrics, model_name)
                self.tracker.log_model_artifact(model.model, model_name, "sklearn")
                self.tracker.log_feature_importance(model.model, feature_cols, model_name)
                
                results[f"regression_{model_name}"] = run_id
                logger.info(f"✅ Completed regression experiment: {model_name}")
                
            except Exception as e:
                logger.error(f"❌ Failed regression experiment {model_name}: {str(e)}")
            finally:
                self.tracker.end_run()
        
        # Classification models
        classification_models = ["random_forest", "gradient_boost", "logistic", "svc"]
        for model_name in classification_models:
            run_id = self.tracker.start_run(
                run_name=f"baseline_classification_{model_name}",
                tags={"model_type": "classification", "experiment_type": "baseline"}
            )
            
            try:
                # Train model
                model = ClassificationPredictor(model_name)
                metrics = model.train(data, feature_cols)
                
                # Log everything
                self.tracker.log_dataset_info(data)
                self.tracker.log_model_params(model.model, model_name)
                self.tracker.log_training_metrics(metrics, model_name)
                self.tracker.log_model_artifact(model.model, model_name, "sklearn")
                self.tracker.log_feature_importance(model.model, feature_cols, model_name)
                
                results[f"classification_{model_name}"] = run_id
                logger.info(f"✅ Completed classification experiment: {model_name}")
                
            except Exception as e:
                logger.error(f"❌ Failed classification experiment {model_name}: {str(e)}")
            finally:
                self.tracker.end_run()
        
        return results
    
    def run_advanced_experiments(self, data: pd.DataFrame) -> Dict[str, str]:
        """Run advanced model experiments (LSTM, XGBoost)."""
        from src.experiments.advanced_models import LSTMPredictor, XGBoostPredictor
        
        feature_cols = get_feature_columns()
        results = {}
        
        # XGBoost experiments
        xgb_configs = [
            {"n_estimators": 100, "max_depth": 6, "learning_rate": 0.1},
            {"n_estimators": 200, "max_depth": 8, "learning_rate": 0.05},
            {"n_estimators": 300, "max_depth": 4, "learning_rate": 0.2}
        ]
        
        for i, config in enumerate(xgb_configs):
            run_id = self.tracker.start_run(
                run_name=f"xgboost_config_{i+1}",
                tags={"model_type": "regression", "experiment_type": "advanced", "algorithm": "xgboost"}
            )
            
            try:
                model = XGBoostPredictor(**config)
                metrics = model.train(data, feature_cols)
                
                # Log configuration
                for param, value in config.items():
                    mlflow.log_param(param, value)
                
                self.tracker.log_dataset_info(data)
                self.tracker.log_training_metrics(metrics, "xgboost")
                self.tracker.log_model_artifact(model.model, "xgboost", "xgboost")
                self.tracker.log_feature_importance(model.model, feature_cols, "xgboost")
                
                results[f"xgboost_{i+1}"] = run_id
                logger.info(f"✅ Completed XGBoost experiment {i+1}")
                
            except Exception as e:
                logger.error(f"❌ Failed XGBoost experiment {i+1}: {str(e)}")
            finally:
                self.tracker.end_run()
        
        # LSTM experiments
        lstm_configs = [
            {"units": 50, "dropout": 0.2, "epochs": 50},
            {"units": 100, "dropout": 0.3, "epochs": 100},
            {"units": 75, "dropout": 0.25, "epochs": 75}
        ]
        
        for i, config in enumerate(lstm_configs):
            run_id = self.tracker.start_run(
                run_name=f"lstm_config_{i+1}",
                tags={"model_type": "regression", "experiment_type": "advanced", "algorithm": "lstm"}
            )
            
            try:
                model = LSTMPredictor(**config)
                metrics = model.train(data, feature_cols)
                
                # Log configuration
                for param, value in config.items():
                    mlflow.log_param(param, value)
                
                self.tracker.log_dataset_info(data)
                self.tracker.log_training_metrics(metrics, "lstm")
                self.tracker.log_model_artifact(model.model, "lstm", "tensorflow")
                
                results[f"lstm_{i+1}"] = run_id
                logger.info(f"✅ Completed LSTM experiment {i+1}")
                
            except Exception as e:
                logger.error(f"❌ Failed LSTM experiment {i+1}: {str(e)}")
            finally:
                self.tracker.end_run()
        
        return results
    
    def run_hyperparameter_optimization(self, data: pd.DataFrame, model_type: str = "xgboost") -> str:
        """Run hyperparameter optimization experiment."""
        from sklearn.model_selection import RandomizedSearchCV
        import xgboost as xgb
        
        run_id = self.tracker.start_run(
            run_name=f"hyperopt_{model_type}",
            tags={"experiment_type": "hyperparameter_optimization", "algorithm": model_type}
        )
        
        try:
            feature_cols = get_feature_columns()
            X = data[feature_cols].values
            y = data['Next_Day_Return'].values
            
            # Define parameter search space
            param_grid = {
                'n_estimators': [100, 200, 300, 500],
                'max_depth': [3, 4, 5, 6, 7, 8],
                'learning_rate': [0.01, 0.05, 0.1, 0.2],
                'subsample': [0.8, 0.9, 1.0],
                'colsample_bytree': [0.8, 0.9, 1.0]
            }
            
            # Random search
            xgb_model = xgb.XGBRegressor(random_state=42)
            random_search = RandomizedSearchCV(
                xgb_model, param_grid, n_iter=20, cv=3, 
                scoring='r2', random_state=42, n_jobs=-1
            )
            
            random_search.fit(X, y)
            
            # Log best parameters
            for param, value in random_search.best_params_.items():
                mlflow.log_param(f"best_{param}", value)
            
            mlflow.log_metric("best_cv_score", random_search.best_score_)
            
            # Log model
            self.tracker.log_model_artifact(random_search.best_estimator_, "hyperopt_xgboost", "xgboost")
            
            logger.info(f"✅ Completed hyperparameter optimization")
            return run_id
            
        except Exception as e:
            logger.error(f"❌ Failed hyperparameter optimization: {str(e)}")
            return run_id
        finally:
            self.tracker.end_run()


if __name__ == "__main__":
    # Demo usage
    tracker = MLflowExperimentTracker()
    runner = ExperimentRunner(tracker)
    
    # Load data
    loader = StockDataLoader()
    data = loader.prepare_ml_dataset(period="1y")
    
    # Run experiments
    baseline_results = runner.run_baseline_experiments(data)
    print("Baseline experiments completed:", baseline_results)
    
    # Compare models
    comparison = tracker.compare_models()
    print("\nModel comparison:")
    print(comparison)
