#!/usr/bin/env python3
"""
Run comprehensive monitoring checks for the MLOps pipeline.
"""

import sys
import os
import json
from datetime import datetime

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from src.monitoring.model_monitor import run_comprehensive_monitoring

def main():
    """Run monitoring checks and display results."""
    print("🔍 MLOps Stock Prediction - Monitoring Check")
    print("=" * 50)
    print(f"🕒 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # Run comprehensive monitoring
        results, dashboard_path = run_comprehensive_monitoring()
        
        # Display results
        print("\n📊 Monitoring Results:")
        print("-" * 30)
        
        # API Health
        api_health = results.get('api_health', {})
        status = "🟢 Healthy" if api_health.get('healthy') else "🔴 Unhealthy"
        print(f"API Status: {status}")
        
        if api_health.get('response_time'):
            print(f"Response Time: {api_health['response_time']:.3f}s")
        
        if api_health.get('error'):
            print(f"Error: {api_health['error']}")
        
        # Prediction Testing
        pred_test = results.get('prediction_test', {})
        total_tests = pred_test.get('successful_predictions', 0) + pred_test.get('failed_predictions', 0)
        success_rate = pred_test.get('successful_predictions', 0) / total_tests if total_tests > 0 else 0
        
        print(f"\nPrediction Testing:")
        print(f"Success Rate: {success_rate:.1%} ({pred_test.get('successful_predictions', 0)}/{total_tests})")
        print(f"Avg Response Time: {pred_test.get('average_response_time', 0):.3f}s")
        
        if pred_test.get('errors'):
            print(f"Errors: {len(pred_test['errors'])}")
            for error in pred_test['errors'][:3]:  # Show first 3 errors
                print(f"  • {error}")
        
        # Drift Detection
        drift_check = results.get('drift_check', {})
        drift_status = "⚠️ Drift Detected" if drift_check.get('drift_detected') else "✅ No Drift"
        print(f"\nDrift Detection: {drift_status}")
        
        if drift_check.get('drift_reason'):
            print(f"Reason: {drift_check['drift_reason']}")
        
        # Dashboard
        if dashboard_path:
            print(f"\n📊 Monitoring Dashboard: {dashboard_path}")
        
        # Overall Status
        print("\n" + "=" * 50)
        overall_healthy = (
            api_health.get('healthy', False) and
            success_rate >= 0.8 and
            not drift_check.get('drift_detected', False)
        )
        
        if overall_healthy:
            print("🎉 Overall System Status: HEALTHY")
        else:
            print("⚠️ Overall System Status: NEEDS ATTENTION")
            
            # Recommendations
            print("\n💡 Recommendations:")
            if not api_health.get('healthy'):
                print("  • Check API service and restart if necessary")
            if success_rate < 0.8:
                print("  • Investigate prediction failures")
            if drift_check.get('drift_detected'):
                print("  • Consider model retraining due to drift")
        
        # Save results
        os.makedirs("monitoring/results", exist_ok=True)
        results_file = f"monitoring/results/monitoring_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(results_file, 'w') as f:
            json.dump({
                'timestamp': datetime.now().isoformat(),
                'results': results,
                'overall_healthy': overall_healthy,
                'dashboard_path': dashboard_path
            }, f, indent=2)
        
        print(f"\n💾 Results saved: {results_file}")
        
        return 0 if overall_healthy else 1
        
    except Exception as e:
        print(f"❌ Monitoring check failed: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
