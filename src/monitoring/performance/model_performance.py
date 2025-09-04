"""
Model monitoring and drift detection using Evidently AI.
Monitors model performance, data drift, and prediction quality.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import os
import requests
import logging
from typing import Dict, List, Any, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

# Evidently imports
try:
    from evidently.report import Report
    from evidently.metric_preset import DataDriftPreset, TargetDriftPreset, DataQualityPreset
    from evidently.metrics import DatasetDriftMetric, DatasetMissingValuesMetric, ColumnDriftMetric
    from evidently.test_suite import TestSuite
    from evidently.tests import TestNumberOfColumnsWithMissingValues, TestShareOfMissingValues
    EVIDENTLY_AVAILABLE = True
except ImportError:
    EVIDENTLY_AVAILABLE = False
    logging.warning("Evidently AI not available. Monitoring features will be limited.")

# Prometheus metrics
try:
    from prometheus_client import Counter, Histogram, Gauge, CollectorRegistry, push_to_gateway
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    logging.warning("Prometheus client not available. Metrics export will be disabled.")

from src.data.stock_data import StockDataLoader, get_feature_columns
from src.utils.helpers import calculate_model_metrics

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ModelMonitor:
    """Comprehensive model monitoring and drift detection."""
    
    def __init__(self, reference_data_path: str = None, api_url: str = "http://localhost:8000"):
        """
        Initialize model monitor.
        
        Args:
            reference_data_path: Path to reference dataset for drift detection
            api_url: URL of the prediction API
        """
        self.reference_data_path = reference_data_path
        self.api_url = api_url
        self.data_loader = StockDataLoader()
        
        # Create monitoring directories
        os.makedirs("monitoring/reports", exist_ok=True)
        os.makedirs("monitoring/metrics", exist_ok=True)
        os.makedirs("monitoring/alerts", exist_ok=True)
        
        # Initialize Prometheus metrics if available
        if PROMETHEUS_AVAILABLE:
            self.registry = CollectorRegistry()
            self._setup_prometheus_metrics()
    
    def _setup_prometheus_metrics(self):
        """Setup Prometheus metrics collectors."""
        self.prediction_counter = Counter(
            'ml_predictions_total',
            'Total number of predictions made',
            ['model_type', 'ticker'],
            registry=self.registry
        )
        
        self.prediction_latency = Histogram(
            'ml_prediction_duration_seconds',
            'Time spent making predictions',
            ['model_type'],
            registry=self.registry
        )
        
        self.model_accuracy = Gauge(
            'ml_model_accuracy',
            'Current model accuracy',
            ['model_type', 'metric'],
            registry=self.registry
        )
        
        self.data_drift_score = Gauge(
            'ml_data_drift_score',
            'Data drift score',
            ['feature'],
            registry=self.registry
        )
        
        self.api_health_status = Gauge(
            'ml_api_health_status',
            'API health status (1=healthy, 0=unhealthy)',
            registry=self.registry
        )
    
    def check_api_health(self) -> Dict[str, Any]:
        """Check API health and responsiveness."""
        logger.info("🔍 Checking API health...")
        
        health_status = {
            'healthy': False,
            'response_time': None,
            'status_code': None,
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        try:
            start_time = datetime.now()
            response = requests.get(f"{self.api_url}/health", timeout=10)
            end_time = datetime.now()
            
            health_status['response_time'] = (end_time - start_time).total_seconds()
            health_status['status_code'] = response.status_code
            health_status['healthy'] = response.status_code == 200
            
            if response.status_code == 200:
                health_data = response.json()
                health_status['models_loaded'] = health_data.get('models_loaded', False)
                health_status['data_loader_ready'] = health_data.get('data_loader_ready', False)
            
            logger.info(f"✅ API health check: {health_status['healthy']}")
            
        except Exception as e:
            health_status['error'] = str(e)
            logger.error(f"❌ API health check failed: {str(e)}")
        
        # Update Prometheus metrics
        if PROMETHEUS_AVAILABLE:
            self.api_health_status.set(1 if health_status['healthy'] else 0)
        
        return health_status
    
    def test_prediction_functionality(self, test_tickers: List[str] = None) -> Dict[str, Any]:
        """Test prediction functionality with sample requests."""
        if test_tickers is None:
            test_tickers = ['AAPL', 'MSFT']
        
        logger.info(f"🧪 Testing prediction functionality with {test_tickers}...")
        
        test_results = {
            'successful_predictions': 0,
            'failed_predictions': 0,
            'average_response_time': 0,
            'errors': [],
            'predictions': []
        }
        
        response_times = []
        
        for ticker in test_tickers:
            try:
                start_time = datetime.now()
                
                response = requests.post(
                    f"{self.api_url}/predict",
                    json={"ticker": ticker, "days_ahead": 1},
                    timeout=30
                )
                
                end_time = datetime.now()
                response_time = (end_time - start_time).total_seconds()
                response_times.append(response_time)
                
                if response.status_code == 200:
                    prediction_data = response.json()
                    test_results['successful_predictions'] += 1
                    test_results['predictions'].append({
                        'ticker': ticker,
                        'response_time': response_time,
                        'prediction': prediction_data
                    })
                    
                    # Update Prometheus metrics
                    if PROMETHEUS_AVAILABLE:
                        self.prediction_counter.labels(
                            model_type='production',
                            ticker=ticker
                        ).inc()
                        
                        self.prediction_latency.labels(
                            model_type='production'
                        ).observe(response_time)
                    
                else:
                    test_results['failed_predictions'] += 1
                    test_results['errors'].append(f"{ticker}: HTTP {response.status_code}")
                    
            except Exception as e:
                test_results['failed_predictions'] += 1
                test_results['errors'].append(f"{ticker}: {str(e)}")
        
        if response_times:
            test_results['average_response_time'] = np.mean(response_times)
        
        success_rate = test_results['successful_predictions'] / len(test_tickers)
        logger.info(f"✅ Prediction test completed: {success_rate:.2%} success rate")
        
        return test_results
    
    def check_data_drift(self, current_data: pd.DataFrame, reference_data: pd.DataFrame = None) -> Dict[str, Any]:
        """Check for data drift using Evidently AI."""
        if not EVIDENTLY_AVAILABLE:
            logger.warning("Evidently AI not available. Skipping drift detection.")
            return {'drift_detected': False, 'error': 'Evidently AI not available'}
        
        logger.info("🔍 Checking for data drift...")
        
        try:
            # Load reference data if not provided
            if reference_data is None:
                if self.reference_data_path and os.path.exists(self.reference_data_path):
                    reference_data = pd.read_csv(self.reference_data_path)
                else:
                    # Use historical data as reference
                    reference_data = self.data_loader.prepare_ml_dataset(period="6mo")
            
            # Ensure both datasets have the same columns
            feature_columns = get_feature_columns()
            common_columns = [col for col in feature_columns if col in current_data.columns and col in reference_data.columns]
            
            if len(common_columns) < 5:
                raise ValueError(f"Insufficient common columns for drift detection: {len(common_columns)}")
            
            current_subset = current_data[common_columns].copy()
            reference_subset = reference_data[common_columns].copy()
            
            # Create drift report
            drift_report = Report(metrics=[
                DataDriftPreset(),
                DataQualityPreset()
            ])
            
            drift_report.run(reference_data=reference_subset, current_data=current_subset)
            
            # Save report
            report_path = f"monitoring/reports/drift_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            drift_report.save_html(report_path)
            
            # Extract drift metrics
            drift_results = drift_report.as_dict()
            
            # Simplified drift summary
            drift_summary = {
                'drift_detected': False,
                'drift_score': 0.0,
                'drifted_features': [],
                'report_path': report_path,
                'timestamp': datetime.now().isoformat()
            }
            
            # Parse drift results (simplified)
            if 'metrics' in drift_results:
                for metric in drift_results['metrics']:
                    if metric.get('metric', '') == 'DatasetDriftMetric':
                        drift_summary['drift_detected'] = metric.get('result', {}).get('dataset_drift', False)
                        drift_summary['drift_score'] = metric.get('result', {}).get('drift_share', 0.0)
            
            logger.info(f"✅ Drift detection completed. Drift detected: {drift_summary['drift_detected']}")
            
            # Update Prometheus metrics
            if PROMETHEUS_AVAILABLE:
                self.data_drift_score.labels(feature='overall').set(drift_summary['drift_score'])
            
            return drift_summary
            
        except Exception as e:
            logger.error(f"❌ Drift detection failed: {str(e)}")
            return {'drift_detected': False, 'error': str(e)}
    
    def check_prediction_drift(self, prediction_window_hours: int = 24) -> Dict[str, Any]:
        """Check for drift in recent predictions."""
        logger.info(f"🔍 Checking prediction drift over last {prediction_window_hours} hours...")
        
        try:
            # In a real system, this would query prediction logs
            # For demo, we'll simulate with recent API calls
            test_results = self.test_prediction_functionality(['AAPL', 'MSFT', 'GOOGL'])
            
            drift_summary = {
                'drift_detected': False,
                'prediction_success_rate': test_results['successful_predictions'] / (
                    test_results['successful_predictions'] + test_results['failed_predictions']
                ) if (test_results['successful_predictions'] + test_results['failed_predictions']) > 0 else 0,
                'average_response_time': test_results['average_response_time'],
                'errors': test_results['errors'],
                'timestamp': datetime.now().isoformat()
            }
            
            # Flag drift if success rate is too low or response time too high
            if drift_summary['prediction_success_rate'] < 0.8:
                drift_summary['drift_detected'] = True
                drift_summary['drift_reason'] = 'Low prediction success rate'
            
            if drift_summary['average_response_time'] > 10.0:
                drift_summary['drift_detected'] = True
                drift_summary['drift_reason'] = 'High response time'
            
            return drift_summary
            
        except Exception as e:
            logger.error(f"❌ Prediction drift check failed: {str(e)}")
            return {'drift_detected': False, 'error': str(e)}
    
    def evaluate_model_performance(self, test_data: pd.DataFrame, model_id: str = None) -> Dict[str, Any]:
        """Evaluate current model performance."""
        logger.info("📊 Evaluating model performance...")
        
        try:
            # Make predictions on test data
            predictions = []
            actuals = []
            
            # Sample some test data for evaluation
            sample_data = test_data.sample(min(100, len(test_data)))
            
            for _, row in sample_data.iterrows():
                try:
                    response = requests.post(
                        f"{self.api_url}/predict",
                        json={"ticker": row['Ticker'], "days_ahead": 1},
                        timeout=10
                    )
                    
                    if response.status_code == 200:
                        pred_data = response.json()
                        predictions.append(pred_data['predicted_return'])
                        actuals.append(row['Next_Day_Return'])
                    
                except Exception as e:
                    logger.warning(f"Prediction failed for {row['Ticker']}: {str(e)}")
                    continue
            
            if len(predictions) == 0:
                raise ValueError("No successful predictions made")
            
            # Calculate performance metrics
            predictions = np.array(predictions)
            actuals = np.array(actuals)
            
            metrics = calculate_model_metrics(actuals, predictions, task_type="regression")
            
            # Add performance flags
            metrics['performance_drift'] = metrics.get('r2', 0) < 0.01  # Flag if R² too low
            metrics['sample_size'] = len(predictions)
            metrics['timestamp'] = datetime.now().isoformat()
            
            # Update Prometheus metrics
            if PROMETHEUS_AVAILABLE:
                for metric_name, value in metrics.items():
                    if isinstance(value, (int, float)):
                        self.model_accuracy.labels(
                            model_type='production',
                            metric=metric_name
                        ).set(value)
            
            logger.info(f"✅ Model evaluation completed: R² = {metrics.get('r2', 0):.4f}")
            
            return metrics
            
        except Exception as e:
            logger.error(f"❌ Model evaluation failed: {str(e)}")
            return {'error': str(e)}
    
    def generate_monitoring_dashboard(self) -> str:
        """Generate HTML monitoring dashboard."""
        logger.info("📊 Generating monitoring dashboard...")
        
        try:
            # Collect recent monitoring data
            api_health = self.check_api_health()
            prediction_test = self.test_prediction_functionality()
            
            # Load recent data for drift check
            recent_data = self.data_loader.prepare_ml_dataset(period="1mo")
            drift_check = self.check_data_drift(recent_data)
            
            # Generate HTML dashboard
            dashboard_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>MLOps Stock Prediction - Monitoring Dashboard</title>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 40px; }}
                    .header {{ background-color: #2c3e50; color: white; padding: 20px; border-radius: 5px; }}
                    .metric-card {{ background-color: #ecf0f1; padding: 15px; margin: 10px 0; border-radius: 5px; }}
                    .healthy {{ color: #27ae60; }}
                    .warning {{ color: #f39c12; }}
                    .error {{ color: #e74c3c; }}
                    .timestamp {{ font-size: 0.9em; color: #7f8c8d; }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>🚀 MLOps Stock Prediction - Monitoring Dashboard</h1>
                    <p>Real-time monitoring and alerting system</p>
                </div>
                
                <h2>🔍 System Health</h2>
                <div class="metric-card">
                    <h3>API Status: <span class="{'healthy' if api_health['healthy'] else 'error'}">
                        {'🟢 Healthy' if api_health['healthy'] else '🔴 Unhealthy'}
                    </span></h3>
                    <p>Response Time: {api_health.get('response_time', 'N/A')} seconds</p>
                    <p>Models Loaded: {'✅' if api_health.get('models_loaded') else '❌'}</p>
                    <p class="timestamp">Last Check: {api_health['timestamp']}</p>
                </div>
                
                <h2>🧪 Prediction Testing</h2>
                <div class="metric-card">
                    <h3>Success Rate: {prediction_test['successful_predictions']}/{prediction_test['successful_predictions'] + prediction_test['failed_predictions']}</h3>
                    <p>Average Response Time: {prediction_test['average_response_time']:.2f} seconds</p>
                    <p>Errors: {len(prediction_test['errors'])}</p>
                    {f"<p class='error'>Recent Errors: {', '.join(prediction_test['errors'][:3])}</p>" if prediction_test['errors'] else ""}
                </div>
                
                <h2>📊 Data Drift Detection</h2>
                <div class="metric-card">
                    <h3>Drift Status: <span class="{'warning' if drift_check.get('drift_detected') else 'healthy'}">
                        {'⚠️ Drift Detected' if drift_check.get('drift_detected') else '✅ No Drift'}
                    </span></h3>
                    <p>Drift Score: {drift_check.get('drift_score', 'N/A')}</p>
                    <p class="timestamp">Last Check: {drift_check.get('timestamp', 'N/A')}</p>
                </div>
                
                <h2>⚡ Quick Actions</h2>
                <div class="metric-card">
                    <p>🔄 <a href="{self.api_url}/models/retrain">Trigger Model Retraining</a></p>
                    <p>📊 <a href="{self.api_url}/docs">API Documentation</a></p>
                    <p>📈 <a href="http://localhost:3000">Grafana Dashboard</a> (if running)</p>
                </div>
                
                <div class="timestamp">
                    <p>Dashboard generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                </div>
            </body>
            </html>
            """
            
            # Save dashboard
            dashboard_path = "monitoring/dashboard.html"
            with open(dashboard_path, 'w') as f:
                f.write(dashboard_html)
            
            logger.info(f"✅ Dashboard generated: {dashboard_path}")
            return dashboard_path
            
        except Exception as e:
            logger.error(f"❌ Dashboard generation failed: {str(e)}")
            return None
    
    def push_metrics_to_prometheus(self, gateway_url: str = "localhost:9091"):
        """Push metrics to Prometheus pushgateway."""
        if not PROMETHEUS_AVAILABLE:
            logger.warning("Prometheus client not available")
            return False
        
        try:
            push_to_gateway(gateway_url, job='mlops_stock_prediction', registry=self.registry)
            logger.info("✅ Metrics pushed to Prometheus")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to push metrics: {str(e)}")
            return False
    
    def create_alert(self, alert_type: str, message: str, severity: str = "warning"):
        """Create monitoring alert."""
        alert = {
            'type': alert_type,
            'message': message,
            'severity': severity,
            'timestamp': datetime.now().isoformat(),
            'resolved': False
        }
        
        # Save alert
        alert_file = f"monitoring/alerts/alert_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(alert_file, 'w') as f:
            json.dump(alert, f, indent=2)
        
        logger.warning(f"🚨 Alert created: {alert_type} - {message}")
        
        # In production: send to Slack, email, PagerDuty, etc.
        return alert_file


def run_comprehensive_monitoring():
    """Run comprehensive monitoring check."""
    logger.info("🔍 Starting comprehensive monitoring...")
    
    monitor = ModelMonitor()
    
    # Run all monitoring checks
    results = {
        'api_health': monitor.check_api_health(),
        'prediction_test': monitor.test_prediction_functionality(),
        'drift_check': monitor.check_prediction_drift()
    }
    
    # Generate alerts if issues found
    if not results['api_health']['healthy']:
        monitor.create_alert('api_health', 'API is unhealthy', 'critical')
    
    if results['drift_check'].get('drift_detected'):
        monitor.create_alert('data_drift', 'Data drift detected', 'warning')
    
    success_rate = results['prediction_test']['successful_predictions'] / (
        results['prediction_test']['successful_predictions'] + results['prediction_test']['failed_predictions']
    ) if (results['prediction_test']['successful_predictions'] + results['prediction_test']['failed_predictions']) > 0 else 0
    
    if success_rate < 0.8:
        monitor.create_alert('prediction_quality', f'Low prediction success rate: {success_rate:.2%}', 'warning')
    
    # Generate dashboard
    dashboard_path = monitor.generate_monitoring_dashboard()
    
    logger.info("✅ Comprehensive monitoring completed")
    return results, dashboard_path


if __name__ == "__main__":
    # Demo monitoring run
    results, dashboard = run_comprehensive_monitoring()
    print("Monitoring results:", results)
    print("Dashboard:", dashboard)
