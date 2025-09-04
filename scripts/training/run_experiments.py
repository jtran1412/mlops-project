#!/usr/bin/env python3
"""
Run comprehensive ML experiments with MLflow tracking.
Compares traditional ML, XGBoost, and LSTM models.
"""

import os
import sys
import argparse
from datetime import datetime

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from src.data.stock_data import StockDataLoader, get_feature_columns
from src.experiments.mlflow_tracker import MLflowExperimentTracker, ExperimentRunner
from src.experiments.advanced_models import ModelComparison


def main():
    """Main experiment runner."""
    parser = argparse.ArgumentParser(description="Run ML experiments with MLflow tracking")
    parser.add_argument("--experiment-name", default="stock_prediction_comparison", 
                       help="MLflow experiment name")
    parser.add_argument("--tickers", nargs="+", default=["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"],
                       help="Stock tickers to analyze")
    parser.add_argument("--period", default="2y", help="Data period")
    parser.add_argument("--run-baseline", action="store_true", help="Run baseline experiments")
    parser.add_argument("--run-advanced", action="store_true", help="Run advanced experiments")
    parser.add_argument("--run-comparison", action="store_true", help="Run model comparison")
    parser.add_argument("--run-all", action="store_true", help="Run all experiments")
    
    args = parser.parse_args()
    
    if args.run_all:
        args.run_baseline = True
        args.run_advanced = True
        args.run_comparison = True
    
    print("🚀 Starting MLOps Stock Prediction Experiments")
    print(f"📊 Experiment: {args.experiment_name}")
    print(f"📈 Tickers: {args.tickers}")
    print(f"📅 Period: {args.period}")
    print(f"🕒 Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Initialize MLflow tracker
    tracker = MLflowExperimentTracker(experiment_name=args.experiment_name)
    runner = ExperimentRunner(tracker)
    
    # Load data
    print("\n📥 Loading stock data...")
    loader = StockDataLoader()
    data = loader.prepare_ml_dataset(tickers=args.tickers, period=args.period)
    feature_cols = get_feature_columns()
    
    print(f"✅ Data loaded: {data.shape[0]} samples, {len(feature_cols)} features")
    print(f"   Date range: {data['Date'].min()} to {data['Date'].max()}")
    print(f"   Tickers: {sorted(data['Ticker'].unique())}")
    
    results = {}
    
    # Run baseline experiments
    if args.run_baseline:
        print("\n🔬 Running baseline experiments...")
        baseline_results = runner.run_baseline_experiments(data)
        results.update(baseline_results)
        print(f"✅ Baseline experiments completed: {len(baseline_results)} models")
    
    # Run advanced experiments
    if args.run_advanced:
        print("\n🧠 Running advanced experiments (XGBoost + LSTM)...")
        try:
            advanced_results = runner.run_advanced_experiments(data)
            results.update(advanced_results)
            print(f"✅ Advanced experiments completed: {len(advanced_results)} models")
        except Exception as e:
            print(f"⚠️ Advanced experiments partially failed: {str(e)}")
    
    # Run model comparison
    if args.run_comparison:
        print("\n📊 Running comprehensive model comparison...")
        try:
            comparison = ModelComparison()
            comparison_results = comparison.compare_all_models(data, feature_cols)
            
            # Log comparison results to MLflow
            run_id = tracker.start_run(
                run_name="model_comparison_summary",
                tags={"experiment_type": "comparison", "summary": "true"}
            )
            
            # Log best models
            best_model, best_score = comparison.get_best_model("test_r2")
            tracker.client.log_param(run_id, "best_model", best_model)
            tracker.client.log_metric(run_id, "best_r2_score", best_score)
            
            # Generate and save comparison report
            report = comparison.generate_comparison_report()
            report_path = f"comparison_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            report.to_csv(report_path, index=False)
            tracker.client.log_artifact(run_id, report_path)
            
            tracker.end_run()
            
            print(f"✅ Model comparison completed")
            print(f"🏆 Best model: {best_model} (R² = {best_score:.4f})")
            print(f"📄 Comparison report saved: {report_path}")
            
            # Clean up
            if os.path.exists(report_path):
                os.remove(report_path)
            
        except Exception as e:
            print(f"⚠️ Model comparison failed: {str(e)}")
    
    # Generate final summary
    print("\n📋 Experiment Summary")
    print("=" * 50)
    
    if results:
        print(f"🔬 Total experiments run: {len(results)}")
        print("📊 Results:")
        for exp_name, run_id in results.items():
            print(f"   • {exp_name}: {run_id[:8]}...")
    
    # Show model comparison from MLflow
    try:
        comparison_df = tracker.compare_models()
        if not comparison_df.empty:
            print("\n🏆 Top 5 Models by Performance:")
            display_cols = ['tags.model_type', 'params.model_name', 'metrics.test_r2', 'metrics.test_accuracy']
            available_cols = [col for col in display_cols if col in comparison_df.columns]
            
            if available_cols:
                top_models = comparison_df[available_cols].head(5)
                print(top_models.to_string(index=False))
    except Exception as e:
        print(f"⚠️ Could not display model comparison: {str(e)}")
    
    print(f"\n🎉 Experiments completed at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📊 View results in MLflow UI: mlflow ui")
    print(f"🔗 Experiment: {args.experiment_name}")


if __name__ == "__main__":
    main()
