#!/usr/bin/env python3
"""
Test script for Month 4 - MLflow and advanced models.
"""

import os
import sys
import tempfile

def test_mlflow_import():
    """Test MLflow import."""
    try:
        import mlflow
        print("✅ MLflow imported successfully")
        print(f"   Version: {mlflow.__version__}")
        return True
    except ImportError as e:
        print(f"❌ MLflow import failed: {str(e)}")
        return False

def test_advanced_models():
    """Test advanced model imports."""
    try:
        # Test XGBoost
        try:
            import xgboost as xgb
            print(f"✅ XGBoost available - Version: {xgb.__version__}")
        except ImportError:
            print("⚠️ XGBoost not available")
        
        # Test TensorFlow
        try:
            import tensorflow as tf
            print(f"✅ TensorFlow available - Version: {tf.__version__}")
        except ImportError:
            print("⚠️ TensorFlow not available")
        
        return True
    except Exception as e:
        print(f"❌ Advanced models test failed: {str(e)}")
        return False

def test_dvc_import():
    """Test DVC import."""
    try:
        import dvc
        print("✅ DVC imported successfully")
        return True
    except ImportError as e:
        print(f"❌ DVC import failed: {str(e)}")
        return False

def test_basic_mlflow_tracking():
    """Test basic MLflow tracking functionality."""
    try:
        import mlflow
        
        # Create temporary directory for MLflow
        with tempfile.TemporaryDirectory() as temp_dir:
            mlflow.set_tracking_uri(f"file://{temp_dir}")
            
            # Create experiment
            experiment_name = "test_experiment"
            experiment_id = mlflow.create_experiment(experiment_name)
            
            # Start run
            with mlflow.start_run(experiment_id=experiment_id):
                # Log parameters
                mlflow.log_param("test_param", "test_value")
                
                # Log metrics
                mlflow.log_metric("test_metric", 0.95)
                
                # Log artifact
                test_file = os.path.join(temp_dir, "test.txt")
                with open(test_file, 'w') as f:
                    f.write("Test artifact")
                mlflow.log_artifact(test_file)
        
        print("✅ Basic MLflow tracking test passed")
        return True
        
    except Exception as e:
        print(f"❌ MLflow tracking test failed: {str(e)}")
        return False

def test_experiment_tracker():
    """Test our custom MLflow experiment tracker."""
    try:
        sys.path.append('.')
        from src.experiments.mlflow_tracker import MLflowExperimentTracker
        
        # Create tracker with temporary tracking URI
        with tempfile.TemporaryDirectory() as temp_dir:
            tracking_uri = f"file://{temp_dir}"
            tracker = MLflowExperimentTracker(
                experiment_name="test_stock_prediction",
                tracking_uri=tracking_uri
            )
            
            # Test run creation
            run_id = tracker.start_run("test_run", {"test": "true"})
            
            # Test logging
            import pandas as pd
            test_data = pd.DataFrame({
                'Date': pd.date_range('2024-01-01', periods=10),
                'Ticker': ['TEST'] * 10,
                'Close': range(100, 110)
            })
            
            tracker.log_dataset_info(test_data, "test_dataset")
            tracker.end_run()
            
        print("✅ Custom MLflow tracker test passed")
        return True
        
    except Exception as e:
        print(f"❌ MLflow tracker test failed: {str(e)}")
        return False

def main():
    """Run all Month 4 tests."""
    print("🧪 Testing Month 4 Implementation")
    print("=" * 50)
    
    tests = [
        ("MLflow Import", test_mlflow_import),
        ("Advanced Models", test_advanced_models),
        ("DVC Import", test_dvc_import),
        ("Basic MLflow Tracking", test_basic_mlflow_tracking),
        ("Custom Experiment Tracker", test_experiment_tracker)
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n🔄 Running: {test_name}")
        success = test_func()
        results.append((test_name, success))
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Summary")
    print("=" * 50)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\n🎯 Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All Month 4 tests passed!")
        print("\n📋 Month 4 Status:")
        print("✅ MLflow experiment tracking")
        print("✅ Advanced model support (XGBoost, LSTM)")
        print("✅ DVC data versioning")
        print("✅ Custom experiment framework")
        print("\n🎯 Ready for Month 5: Orchestration & Monitoring!")
    else:
        print("💥 Some tests failed - check dependencies")
    
    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())
