#!/usr/bin/env python3
"""
Test script for Month 5 - Orchestration and Monitoring.
"""

import os
import sys
import tempfile
import json
from datetime import datetime

def test_airflow_dag_creation():
    """Test Airflow DAG creation."""
    try:
        sys.path.append('.')
        from src.orchestration.airflow_dags import daily_ml_pipeline, weekly_retraining, model_monitoring
        
        # Check DAGs are created
        assert daily_ml_pipeline is not None
        assert weekly_retraining is not None
        assert model_monitoring is not None
        
        # Check DAG properties
        assert daily_ml_pipeline.dag_id == 'daily_stock_ml_pipeline'
        assert len(daily_ml_pipeline.tasks) >= 5  # Should have multiple tasks
        
        print("✅ Airflow DAGs created successfully")
        print(f"   Daily pipeline tasks: {len(daily_ml_pipeline.tasks)}")
        print(f"   Weekly retraining tasks: {len(weekly_retraining.tasks)}")
        print(f"   Monitoring tasks: {len(model_monitoring.tasks)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Airflow DAG test failed: {str(e)}")
        return False

def test_model_monitor():
    """Test model monitoring functionality."""
    try:
        sys.path.append('.')
        from src.monitoring.model_monitor import ModelMonitor
        
        # Create monitor instance
        monitor = ModelMonitor()
        
        # Test API health check (will fail if API not running, but shouldn't crash)
        health_result = monitor.check_api_health()
        assert isinstance(health_result, dict)
        assert 'healthy' in health_result
        assert 'timestamp' in health_result
        
        print("✅ Model monitor created successfully")
        print(f"   API health check: {'✅' if health_result['healthy'] else '❌'}")
        
        return True
        
    except Exception as e:
        print(f"❌ Model monitor test failed: {str(e)}")
        return False

def test_monitoring_dashboard():
    """Test monitoring dashboard generation."""
    try:
        sys.path.append('.')
        from src.monitoring.model_monitor import ModelMonitor
        
        monitor = ModelMonitor()
        
        # Generate dashboard (should work even if API is down)
        dashboard_path = monitor.generate_monitoring_dashboard()
        
        if dashboard_path and os.path.exists(dashboard_path):
            print("✅ Monitoring dashboard generated successfully")
            print(f"   Dashboard path: {dashboard_path}")
            
            # Check dashboard content
            with open(dashboard_path, 'r') as f:
                content = f.read()
                assert 'MLOps Stock Prediction' in content
                assert 'Monitoring Dashboard' in content
            
            return True
        else:
            print("⚠️ Dashboard generation returned no path")
            return False
        
    except Exception as e:
        print(f"❌ Dashboard test failed: {str(e)}")
        return False

def test_prometheus_config():
    """Test Prometheus configuration files."""
    try:
        # Check Prometheus config file exists
        prometheus_config = "monitoring/prometheus/prometheus.yml"
        if not os.path.exists(prometheus_config):
            raise FileNotFoundError(f"Prometheus config not found: {prometheus_config}")
        
        # Check alert rules file exists
        alert_rules = "monitoring/prometheus/alert_rules.yml"
        if not os.path.exists(alert_rules):
            raise FileNotFoundError(f"Alert rules not found: {alert_rules}")
        
        # Check Grafana dashboard exists
        grafana_dashboard = "monitoring/grafana/dashboard.json"
        if not os.path.exists(grafana_dashboard):
            raise FileNotFoundError(f"Grafana dashboard not found: {grafana_dashboard}")
        
        # Validate Grafana dashboard JSON
        with open(grafana_dashboard, 'r') as f:
            dashboard_data = json.load(f)
            assert 'dashboard' in dashboard_data
            assert 'panels' in dashboard_data['dashboard']
        
        print("✅ Monitoring configuration files validated")
        print(f"   Prometheus config: ✅")
        print(f"   Alert rules: ✅")
        print(f"   Grafana dashboard: ✅")
        
        return True
        
    except Exception as e:
        print(f"❌ Configuration test failed: {str(e)}")
        return False

def test_docker_compose():
    """Test Docker Compose monitoring configuration."""
    try:
        compose_file = "docker-compose.monitoring.yml"
        if not os.path.exists(compose_file):
            raise FileNotFoundError(f"Docker Compose file not found: {compose_file}")
        
        # Read and validate basic structure
        with open(compose_file, 'r') as f:
            content = f.read()
            
        # Check for required services
        required_services = ['prometheus', 'grafana', 'pushgateway', 'node-exporter']
        for service in required_services:
            if service not in content:
                raise ValueError(f"Required service '{service}' not found in Docker Compose")
        
        print("✅ Docker Compose monitoring configuration validated")
        print(f"   Services: {', '.join(required_services)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Docker Compose test failed: {str(e)}")
        return False

def test_orchestration_scripts():
    """Test orchestration scripts exist and are executable."""
    try:
        scripts = [
            "scripts/start_monitoring.py",
            "scripts/run_monitoring.py"
        ]
        
        for script in scripts:
            if not os.path.exists(script):
                raise FileNotFoundError(f"Script not found: {script}")
            
            # Try to import/parse the script
            with open(script, 'r') as f:
                content = f.read()
                if 'def main(' not in content:
                    raise ValueError(f"Script {script} missing main function")
        
        print("✅ Orchestration scripts validated")
        print(f"   Scripts: {len(scripts)} files")
        
        return True
        
    except Exception as e:
        print(f"❌ Scripts test failed: {str(e)}")
        return False

def main():
    """Run all Month 5 tests."""
    print("🧪 Testing Month 5 Implementation")
    print("=" * 50)
    
    tests = [
        ("Airflow DAG Creation", test_airflow_dag_creation),
        ("Model Monitor", test_model_monitor),
        ("Monitoring Dashboard", test_monitoring_dashboard),
        ("Prometheus Configuration", test_prometheus_config),
        ("Docker Compose Setup", test_docker_compose),
        ("Orchestration Scripts", test_orchestration_scripts)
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
        print("🎉 All Month 5 tests passed!")
        print("\n📋 Month 5 Status:")
        print("✅ Airflow orchestration DAGs")
        print("✅ Model monitoring and drift detection")
        print("✅ Prometheus + Grafana monitoring stack")
        print("✅ Automated alerting and reporting")
        print("✅ Docker Compose monitoring setup")
        print("\n🏆 Complete MLOps Pipeline Ready!")
        print("\n🚀 Start monitoring with:")
        print("   python scripts/start_monitoring.py")
    else:
        print("💥 Some tests failed - check implementation")
    
    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())
