#!/usr/bin/env python3
"""
Launch MLflow UI for experiment tracking.
"""

import subprocess
import sys
import os
import webbrowser
import time

def launch_mlflow_ui(host="127.0.0.1", port=5000):
    """Launch MLflow UI server."""
    print("🚀 Starting MLflow UI...")
    print(f"🔗 URL: http://{host}:{port}")
    
    # Ensure mlruns directory exists
    os.makedirs("mlruns", exist_ok=True)
    
    try:
        # Start MLflow UI
        cmd = ["mlflow", "ui", "--host", host, "--port", str(port)]
        print(f"Running: {' '.join(cmd)}")
        
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        
        # Wait a moment for server to start
        time.sleep(3)
        
        # Open browser
        url = f"http://{host}:{port}"
        print(f"🌐 Opening browser: {url}")
        webbrowser.open(url)
        
        print("✅ MLflow UI started successfully!")
        print("Press Ctrl+C to stop the server")
        
        # Wait for process
        process.wait()
        
    except KeyboardInterrupt:
        print("\n🛑 Shutting down MLflow UI...")
        process.terminate()
        process.wait()
        print("✅ MLflow UI stopped")
    except Exception as e:
        print(f"❌ Failed to start MLflow UI: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Launch MLflow UI")
    parser.add_argument("--host", default="127.0.0.1", help="Host address")
    parser.add_argument("--port", type=int, default=5000, help="Port number")
    
    args = parser.parse_args()
    
    launch_mlflow_ui(args.host, args.port)
