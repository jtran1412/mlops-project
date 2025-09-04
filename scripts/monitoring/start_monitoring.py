#!/usr/bin/env python3
"""
Start complete monitoring stack for MLOps Stock Prediction Pipeline.
"""

import subprocess
import time
import requests
import webbrowser
import os
import sys

def run_command(command, description, background=False):
    """Run a command with description."""
    print(f"🔄 {description}...")
    
    try:
        if background:
            process = subprocess.Popen(command, shell=True)
            print(f"✅ {description} started (PID: {process.pid})")
            return process
        else:
            result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
            print(f"✅ {description} completed")
            return result
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed: {e}")
        if e.stdout:
            print(f"STDOUT: {e.stdout}")
        if e.stderr:
            print(f"STDERR: {e.stderr}")
        return None

def wait_for_service(url, service_name, timeout=60):
    """Wait for a service to become available."""
    print(f"⏳ Waiting for {service_name} to start...")
    
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                print(f"✅ {service_name} is ready!")
                return True
        except:
            pass
        time.sleep(2)
    
    print(f"❌ {service_name} failed to start within {timeout} seconds")
    return False

def main():
    """Start the complete monitoring stack."""
    print("🚀 Starting MLOps Stock Prediction Monitoring Stack")
    print("=" * 60)
    
    # Check if Docker is available
    docker_check = run_command("docker --version", "Checking Docker")
    if not docker_check:
        print("❌ Docker is required but not available")
        sys.exit(1)
    
    # Start monitoring stack with Docker Compose
    print("\n📊 Starting Prometheus + Grafana monitoring stack...")
    
    # Stop any existing containers
    run_command("docker-compose -f docker-compose.monitoring.yml down", "Stopping existing monitoring containers")
    
    # Start monitoring stack
    monitoring_process = run_command(
        "docker-compose -f docker-compose.monitoring.yml up -d",
        "Starting monitoring containers"
    )
    
    if not monitoring_process:
        print("❌ Failed to start monitoring stack")
        sys.exit(1)
    
    # Wait for services to be ready
    services = [
        ("http://localhost:9090", "Prometheus"),
        ("http://localhost:3000", "Grafana"),
        ("http://localhost:9091", "Pushgateway")
    ]
    
    print("\n⏳ Waiting for services to start...")
    all_ready = True
    
    for url, service_name in services:
        if not wait_for_service(url, service_name, timeout=30):
            all_ready = False
    
    if not all_ready:
        print("⚠️ Some services failed to start properly")
    
    # Test our API is running
    api_ready = wait_for_service("http://localhost:8000/health", "Stock Prediction API", timeout=10)
    
    # Run initial monitoring check
    print("\n🔍 Running initial monitoring check...")
    try:
        sys.path.append('.')
        from src.monitoring.model_monitor import run_comprehensive_monitoring
        
        results, dashboard_path = run_comprehensive_monitoring()
        print(f"✅ Monitoring check completed")
        
        if dashboard_path:
            print(f"📊 Monitoring dashboard created: {dashboard_path}")
    
    except Exception as e:
        print(f"⚠️ Initial monitoring check failed: {str(e)}")
    
    # Display service URLs
    print("\n" + "=" * 60)
    print("🌐 Monitoring Services Ready:")
    print("=" * 60)
    print("📊 Grafana Dashboard:    http://localhost:3000")
    print("   Username: admin")
    print("   Password: admin")
    print()
    print("📈 Prometheus:           http://localhost:9090")
    print("📤 Pushgateway:          http://localhost:9091")
    print("🏥 Node Exporter:        http://localhost:9100")
    
    if api_ready:
        print("🚀 Stock Prediction API: http://localhost:8000")
        print("📚 API Documentation:    http://localhost:8000/docs")
    else:
        print("⚠️  Stock Prediction API: Not running (start with: uvicorn src.api.main:app --reload)")
    
    print("\n📋 Quick Commands:")
    print("  docker-compose -f docker-compose.monitoring.yml logs    # View logs")
    print("  docker-compose -f docker-compose.monitoring.yml down    # Stop monitoring")
    print("  python scripts/run_monitoring.py                       # Run monitoring check")
    
    # Open Grafana in browser
    try:
        print("\n🌐 Opening Grafana dashboard...")
        time.sleep(3)  # Wait a moment for Grafana to fully start
        webbrowser.open("http://localhost:3000")
    except:
        print("⚠️ Could not open browser automatically")
    
    print("\n✅ Monitoring stack started successfully!")
    print("📊 Monitor your MLOps pipeline at: http://localhost:3000")

if __name__ == "__main__":
    main()
