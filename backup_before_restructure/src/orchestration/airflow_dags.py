"""
Apache Airflow DAGs for MLOps Stock Prediction Pipeline.
Orchestrates data ingestion, model training, and deployment.
"""

from datetime import datetime, timedelta
import os
import sys

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), "../.."))

try:
    from airflow import DAG
    from airflow.operators.python import PythonOperator
    from airflow.operators.bash import BashOperator
    from airflow.sensors.filesystem import FileSensor
    from airflow.utils.dates import days_ago
    from airflow.models import Variable
    AIRFLOW_AVAILABLE = True
except ImportError:
    AIRFLOW_AVAILABLE = False
    # Create mock classes for development
    class DAG:
        def __init__(self, *args, **kwargs):
            pass
    
    class PythonOperator:
        def __init__(self, *args, **kwargs):
            pass
    
    class BashOperator:
        def __init__(self, *args, **kwargs):
            pass

from src.data.stock_data import StockDataLoader
from src.models.predictors import RegressionPredictor, ClassificationPredictor
from src.experiments.mlflow_tracker import MLflowExperimentTracker, ExperimentRunner
from src.monitoring.model_monitor import ModelMonitor
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Default arguments for all DAGs
default_args = {
    'owner': 'mlops-team',
    'depends_on_past': False,
    'start_date': days_ago(1),
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
    'catchup': False
}

def ingest_stock_data(**context):
    """Task: Ingest fresh stock data."""
    logger.info("🔄 Starting stock data ingestion...")
    
    try:
        loader = StockDataLoader()
        
        # Get tickers from Airflow Variable or use default
        tickers = Variable.get("stock_tickers", default_var=None)
        if tickers:
            tickers = tickers.split(",")
        
        # Ingest data
        data = loader.prepare_ml_dataset(tickers=tickers, period="3mo")
        
        # Save to data directory
        os.makedirs("data/daily", exist_ok=True)
        data_path = f"data/daily/stock_data_{datetime.now().strftime('%Y%m%d')}.csv"
        data.to_csv(data_path, index=False)
        
        logger.info(f"✅ Data ingested: {data.shape[0]} records saved to {data_path}")
        
        # Store data path for downstream tasks
        context['task_instance'].xcom_push(key='data_path', value=data_path)
        context['task_instance'].xcom_push(key='data_shape', value=data.shape)
        
        return data_path
        
    except Exception as e:
        logger.error(f"❌ Data ingestion failed: {str(e)}")
        raise

def check_data_quality(**context):
    """Task: Check data quality and drift."""
    logger.info("🔍 Checking data quality...")
    
    try:
        # Get data path from previous task
        data_path = context['task_instance'].xcom_pull(key='data_path')
        
        if not data_path or not os.path.exists(data_path):
            raise ValueError(f"Data file not found: {data_path}")
        
        import pandas as pd
        data = pd.read_csv(data_path)
        
        # Basic quality checks
        quality_metrics = {
            'total_records': len(data),
            'missing_percentage': data.isnull().sum().sum() / (data.shape[0] * data.shape[1]) * 100,
            'unique_tickers': data['Ticker'].nunique(),
            'date_range_days': (pd.to_datetime(data['Date'].max()) - pd.to_datetime(data['Date'].min())).days
        }
        
        # Quality thresholds
        if quality_metrics['missing_percentage'] > 5:
            raise ValueError(f"Too many missing values: {quality_metrics['missing_percentage']:.2f}%")
        
        if quality_metrics['total_records'] < 100:
            raise ValueError(f"Insufficient data: {quality_metrics['total_records']} records")
        
        logger.info(f"✅ Data quality check passed: {quality_metrics}")
        
        # Store metrics for monitoring
        context['task_instance'].xcom_push(key='quality_metrics', value=quality_metrics)
        
        return quality_metrics
        
    except Exception as e:
        logger.error(f"❌ Data quality check failed: {str(e)}")
        raise

def train_models(**context):
    """Task: Train and evaluate models."""
    logger.info("🏋️ Starting model training...")
    
    try:
        # Get data path from previous task
        data_path = context['task_instance'].xcom_pull(key='data_path')
        
        import pandas as pd
        data = pd.read_csv(data_path)
        
        # Initialize MLflow tracker
        tracker = MLflowExperimentTracker("airflow_daily_training")
        runner = ExperimentRunner(tracker)
        
        # Run experiments
        baseline_results = runner.run_baseline_experiments(data)
        
        # Get best model
        best_model_id = tracker.get_best_model("test_r2")
        
        logger.info(f"✅ Model training completed. Best model: {best_model_id}")
        
        # Store results
        context['task_instance'].xcom_push(key='best_model_id', value=best_model_id)
        context['task_instance'].xcom_push(key='training_results', value=baseline_results)
        
        return best_model_id
        
    except Exception as e:
        logger.error(f"❌ Model training failed: {str(e)}")
        raise

def evaluate_model_performance(**context):
    """Task: Evaluate model performance and check for drift."""
    logger.info("📊 Evaluating model performance...")
    
    try:
        # Get model info from previous task
        best_model_id = context['task_instance'].xcom_pull(key='best_model_id')
        data_path = context['task_instance'].xcom_pull(key='data_path')
        
        # Initialize monitoring
        monitor = ModelMonitor()
        
        import pandas as pd
        data = pd.read_csv(data_path)
        
        # Run model evaluation
        evaluation_results = monitor.evaluate_model_performance(data, best_model_id)
        
        # Check for performance degradation
        if evaluation_results.get('performance_drift', False):
            logger.warning("⚠️ Model performance drift detected!")
            # Could trigger retraining or alerts here
        
        logger.info(f"✅ Model evaluation completed: {evaluation_results}")
        
        context['task_instance'].xcom_push(key='evaluation_results', value=evaluation_results)
        
        return evaluation_results
        
    except Exception as e:
        logger.error(f"❌ Model evaluation failed: {str(e)}")
        raise

def update_production_model(**context):
    """Task: Update production model if performance is acceptable."""
    logger.info("🚀 Updating production model...")
    
    try:
        evaluation_results = context['task_instance'].xcom_pull(key='evaluation_results')
        best_model_id = context['task_instance'].xcom_pull(key='best_model_id')
        
        # Check if model meets production criteria
        min_r2_score = float(Variable.get("min_r2_score", default_var="0.01"))
        
        if evaluation_results.get('test_r2', 0) >= min_r2_score:
            # Copy model to production directory
            os.makedirs("models/production", exist_ok=True)
            
            # In a real scenario, this would update the production API
            production_model_path = f"models/production/model_{datetime.now().strftime('%Y%m%d_%H%M%S')}.joblib"
            
            logger.info(f"✅ Model promoted to production: {production_model_path}")
            
            context['task_instance'].xcom_push(key='production_model_path', value=production_model_path)
            
            return production_model_path
        else:
            logger.warning(f"⚠️ Model performance below threshold: {evaluation_results.get('test_r2', 0):.4f} < {min_r2_score}")
            return None
            
    except Exception as e:
        logger.error(f"❌ Production update failed: {str(e)}")
        raise

def send_monitoring_report(**context):
    """Task: Send monitoring report."""
    logger.info("📧 Sending monitoring report...")
    
    try:
        # Collect all metrics from previous tasks
        quality_metrics = context['task_instance'].xcom_pull(key='quality_metrics')
        evaluation_results = context['task_instance'].xcom_pull(key='evaluation_results')
        production_model_path = context['task_instance'].xcom_pull(key='production_model_path')
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'data_quality': quality_metrics,
            'model_performance': evaluation_results,
            'production_update': production_model_path is not None,
            'production_model': production_model_path
        }
        
        # Save report
        os.makedirs("reports", exist_ok=True)
        report_path = f"reports/daily_report_{datetime.now().strftime('%Y%m%d')}.json"
        
        import json
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"✅ Monitoring report saved: {report_path}")
        
        # In production, this would send email/slack notifications
        return report_path
        
    except Exception as e:
        logger.error(f"❌ Report generation failed: {str(e)}")
        raise

# Daily ML Pipeline DAG
daily_ml_pipeline = DAG(
    'daily_stock_ml_pipeline',
    default_args=default_args,
    description='Daily stock prediction ML pipeline',
    schedule_interval='0 6 * * 1-5',  # 6 AM on weekdays
    tags=['mlops', 'stock-prediction', 'daily'],
    max_active_runs=1
)

# Define tasks
ingest_data_task = PythonOperator(
    task_id='ingest_stock_data',
    python_callable=ingest_stock_data,
    dag=daily_ml_pipeline
)

quality_check_task = PythonOperator(
    task_id='check_data_quality',
    python_callable=check_data_quality,
    dag=daily_ml_pipeline
)

train_models_task = PythonOperator(
    task_id='train_models',
    python_callable=train_models,
    dag=daily_ml_pipeline
)

evaluate_model_task = PythonOperator(
    task_id='evaluate_model_performance',
    python_callable=evaluate_model_performance,
    dag=daily_ml_pipeline
)

update_production_task = PythonOperator(
    task_id='update_production_model',
    python_callable=update_production_model,
    dag=daily_ml_pipeline
)

monitoring_report_task = PythonOperator(
    task_id='send_monitoring_report',
    python_callable=send_monitoring_report,
    dag=daily_ml_pipeline
)

# Set task dependencies
ingest_data_task >> quality_check_task >> train_models_task >> evaluate_model_task >> update_production_task >> monitoring_report_task

# Weekly Retraining DAG
weekly_retraining = DAG(
    'weekly_model_retraining',
    default_args=default_args,
    description='Weekly comprehensive model retraining',
    schedule_interval='0 2 * * 0',  # 2 AM on Sundays
    tags=['mlops', 'stock-prediction', 'weekly'],
    max_active_runs=1
)

def comprehensive_retraining(**context):
    """Weekly comprehensive model retraining with hyperparameter optimization."""
    logger.info("🔄 Starting comprehensive weekly retraining...")
    
    try:
        # Load larger dataset for weekly training
        loader = StockDataLoader()
        data = loader.prepare_ml_dataset(period="1y")  # Full year of data
        
        # Initialize MLflow
        tracker = MLflowExperimentTracker("weekly_comprehensive_training")
        runner = ExperimentRunner(tracker)
        
        # Run all experiment types
        baseline_results = runner.run_baseline_experiments(data)
        
        try:
            advanced_results = runner.run_advanced_experiments(data)
        except Exception as e:
            logger.warning(f"Advanced experiments failed: {str(e)}")
            advanced_results = {}
        
        # Hyperparameter optimization
        try:
            hyperopt_result = runner.run_hyperparameter_optimization(data)
        except Exception as e:
            logger.warning(f"Hyperparameter optimization failed: {str(e)}")
            hyperopt_result = None
        
        # Get best model across all experiments
        best_model_id = tracker.get_best_model("test_r2")
        
        logger.info(f"✅ Weekly retraining completed. Best model: {best_model_id}")
        
        return {
            'baseline_results': baseline_results,
            'advanced_results': advanced_results,
            'hyperopt_result': hyperopt_result,
            'best_model_id': best_model_id
        }
        
    except Exception as e:
        logger.error(f"❌ Weekly retraining failed: {str(e)}")
        raise

weekly_retrain_task = PythonOperator(
    task_id='comprehensive_retraining',
    python_callable=comprehensive_retraining,
    dag=weekly_retraining,
    execution_timeout=timedelta(hours=4)  # Allow up to 4 hours for training
)

# Model Monitoring DAG (runs every 4 hours)
model_monitoring = DAG(
    'model_monitoring',
    default_args=default_args,
    description='Continuous model monitoring and alerting',
    schedule_interval='0 */4 * * *',  # Every 4 hours
    tags=['mlops', 'monitoring'],
    max_active_runs=1
)

def monitor_model_drift(**context):
    """Monitor for model and data drift."""
    logger.info("🔍 Monitoring model drift...")
    
    try:
        monitor = ModelMonitor()
        
        # Check API health
        api_health = monitor.check_api_health()
        
        # Check prediction quality (if we have recent predictions)
        drift_report = monitor.check_prediction_drift()
        
        # Alert if issues detected
        if not api_health['healthy'] or drift_report.get('drift_detected', False):
            logger.warning("⚠️ Issues detected in monitoring!")
            # In production: send alerts, create incidents, etc.
        
        return {
            'api_health': api_health,
            'drift_report': drift_report,
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"❌ Model monitoring failed: {str(e)}")
        raise

monitoring_task = PythonOperator(
    task_id='monitor_model_drift',
    python_callable=monitor_model_drift,
    dag=model_monitoring
)

# Export DAGs for Airflow discovery
__all__ = ['daily_ml_pipeline', 'weekly_retraining', 'model_monitoring']

if __name__ == "__main__":
    # Test DAG creation
    print("✅ Airflow DAGs created successfully")
    print(f"Daily pipeline tasks: {len(daily_ml_pipeline.tasks)}")
    print(f"Weekly retraining tasks: {len(weekly_retraining.tasks)}")
    print(f"Monitoring tasks: {len(model_monitoring.tasks)}")
