#!/usr/bin/env python3
"""
Script to restructure the MLOps project to the improved professional structure.
This script will safely move and reorganize files without losing any work.
"""

import os
import shutil
import json
from pathlib import Path
from typing import Dict, List, Tuple

class ProjectRestructurer:
    """Handles safe project restructuring."""
    
    def __init__(self, project_root: str = "."):
        self.project_root = Path(project_root)
        self.backup_dir = self.project_root / "backup_before_restructure"
        self.moves_log = []
    
    def create_backup(self):
        """Create a backup of the current structure."""
        print("🔄 Creating backup of current structure...")
        
        if self.backup_dir.exists():
            shutil.rmtree(self.backup_dir)
        
        # Copy current structure to backup
        ignore_patterns = shutil.ignore_patterns(
            '.git', '__pycache__', '*.pyc', '.pytest_cache', 
            'node_modules', '.env', 'backup_*'
        )
        
        shutil.copytree(
            self.project_root, 
            self.backup_dir, 
            ignore=ignore_patterns
        )
        
        print(f"✅ Backup created at: {self.backup_dir}")
    
    def create_directory_structure(self):
        """Create the new directory structure."""
        print("🏗️ Creating new directory structure...")
        
        directories = [
            # API structure
            "src/api/routers",
            "src/api/middleware", 
            "src/api/dependencies",
            "src/api/schemas",
            
            # Data structure
            "src/data/ingestion",
            "src/data/processing", 
            "src/data/storage",
            "src/data/versioning",
            
            # Models structure
            "src/models/traditional",
            "src/models/advanced",
            "src/models/ensemble", 
            "src/models/base",
            "src/models/evaluation",
            
            # Experiments structure
            "src/experiments/tracking",
            "src/experiments/optimization",
            "src/experiments/comparison",
            
            # Monitoring structure
            "src/monitoring/drift_detection",
            "src/monitoring/performance",
            "src/monitoring/alerting",
            "src/monitoring/dashboards",
            
            # Orchestration structure
            "src/orchestration/airflow/dags",
            "src/orchestration/airflow/operators",
            "src/orchestration/airflow/sensors",
            "src/orchestration/prefect/flows",
            "src/orchestration/kubernetes/jobs",
            
            # Utils structure
            "src/utils/config",
            "src/utils/database",
            "src/utils/security",
            "src/utils/logging",
            "src/utils/common",
            
            # Test structure
            "tests/unit/test_api",
            "tests/unit/test_data", 
            "tests/unit/test_models",
            "tests/unit/test_utils",
            "tests/integration",
            "tests/e2e",
            "tests/performance",
            "tests/fixtures",
            
            # Scripts structure
            "scripts/setup",
            "scripts/deployment",
            "scripts/maintenance", 
            "scripts/data",
            "scripts/training",
            "scripts/monitoring",
            
            # Infrastructure structure
            "infrastructure/monitoring/prometheus",
            "infrastructure/monitoring/grafana/dashboards",
            "infrastructure/monitoring/grafana/provisioning",
            "infrastructure/monitoring/alertmanager",
            "infrastructure/airflow/dags",
            "infrastructure/airflow/plugins",
            "infrastructure/logging",
            
            # Deployment structure
            "deployment/docker",
            "deployment/kubernetes", 
            "deployment/terraform",
            "deployment/render",
            
            # Config structure
            "config/environments",
            "config/models",
            "config/api",
            
            # Notebooks structure
            "notebooks/exploration",
            "notebooks/modeling",
            "notebooks/experiments", 
            "notebooks/analysis",
            
            # Documentation structure
            "docs/api",
            "docs/architecture",
            "docs/guides",
            "docs/tutorials",
            "docs/reference",
            
            # Environment structure
            "environments",
            
            # Data structure (will be gitignored)
            "data/raw",
            "data/processed",
            "data/features",
            "data/models",
            "data/predictions"
        ]
        
        for directory in directories:
            dir_path = self.project_root / directory
            dir_path.mkdir(parents=True, exist_ok=True)
            
            # Create __init__.py for Python packages
            if directory.startswith("src/") and not directory.endswith(('.yml', '.yaml', '.json')):
                init_file = dir_path / "__init__.py"
                if not init_file.exists():
                    init_file.write_text("# Package initialization\n")
        
        print("✅ Directory structure created")
    
    def define_file_moves(self) -> List[Tuple[str, str]]:
        """Define how files should be moved."""
        moves = [
            # API files
            ("src/api/main.py", "src/api/main.py"),  # Keep main.py in place
            
            # Data files  
            ("src/data/stock_data.py", "src/data/ingestion/yahoo_finance.py"),
            ("src/data/dvc_manager.py", "src/data/versioning/dvc_manager.py"),
            
            # Model files
            ("src/models/predictors.py", "src/models/traditional/predictors.py"),
            
            # Experiment files
            ("src/experiments/mlflow_tracker.py", "src/experiments/tracking/mlflow_tracker.py"),
            ("src/experiments/advanced_models.py", "src/models/advanced/xgboost_models.py"),
            
            # Monitoring files
            ("src/monitoring/model_monitor.py", "src/monitoring/performance/model_performance.py"),
            
            # Orchestration files
            ("src/orchestration/airflow_dags.py", "src/orchestration/airflow/dags/daily_training.py"),
            
            # Utils files
            ("src/utils/helpers.py", "src/utils/common/helpers.py"),
            ("config/config.py", "src/utils/config/settings.py"),
            
            # Test files
            ("tests/test_data.py", "tests/unit/test_data/test_ingestion.py"),
            ("tests/test_models.py", "tests/unit/test_models/test_predictors.py"),
            ("tests/test_api.py", "tests/unit/test_api/test_endpoints.py"),
            ("tests/test_utils.py", "tests/unit/test_utils/test_helpers.py"),
            ("tests/conftest.py", "tests/conftest.py"),  # Keep in place
            
            # Script files
            ("scripts/run_experiments.py", "scripts/training/run_experiments.py"),
            ("scripts/mlflow_ui.py", "scripts/training/mlflow_ui.py"),
            ("scripts/start_monitoring.py", "scripts/monitoring/start_monitoring.py"),
            ("scripts/run_monitoring.py", "scripts/monitoring/run_monitoring.py"),
            
            # Infrastructure files
            ("monitoring/prometheus/prometheus.yml", "infrastructure/monitoring/prometheus/prometheus.yml"),
            ("monitoring/prometheus/alert_rules.yml", "infrastructure/monitoring/prometheus/alert_rules.yml"),
            ("monitoring/grafana/dashboard.json", "infrastructure/monitoring/grafana/dashboards/ml_dashboard.json"),
            ("docker-compose.monitoring.yml", "infrastructure/monitoring/docker-compose.yml"),
            
            # Deployment files
            ("Dockerfile", "deployment/docker/Dockerfile.api"),
            ("docker-compose.yml", "deployment/docker/docker-compose.yml"),
            ("render.yaml", "deployment/render/render.yaml"),
            
            # Config files
            ("requirements.txt", "requirements.txt"),  # Keep in root
            ("setup.py", "setup.py"),  # Keep in root
            ("pytest.ini", "pytest.ini"),  # Keep in root
            
            # Notebook files
            ("notebooks/stock_prediction.ipynb", "notebooks/modeling/stock_prediction.ipynb"),
            
            # GitHub files
            (".github/workflows/ci-cd.yml", ".github/workflows/ci-cd.yml"),  # Keep in place
            
            # Test files for months
            ("test_month1.py", "scripts/testing/test_month1.py"),
            ("test_month4.py", "scripts/testing/test_month4.py"), 
            ("test_month5.py", "scripts/testing/test_month5.py"),
            ("run_tests.py", "scripts/testing/run_tests.py"),
        ]
        
        return moves
    
    def move_files(self):
        """Safely move files to new locations."""
        print("📁 Moving files to new structure...")
        
        moves = self.define_file_moves()
        successful_moves = 0
        
        for old_path, new_path in moves:
            old_file = self.project_root / old_path
            new_file = self.project_root / new_path
            
            if old_file.exists():
                try:
                    # Ensure target directory exists
                    new_file.parent.mkdir(parents=True, exist_ok=True)
                    
                    # Move the file
                    shutil.move(str(old_file), str(new_file))
                    self.moves_log.append(f"✅ {old_path} → {new_path}")
                    successful_moves += 1
                    
                except Exception as e:
                    self.moves_log.append(f"❌ Failed to move {old_path}: {str(e)}")
            else:
                self.moves_log.append(f"⚠️ File not found: {old_path}")
        
        print(f"✅ Moved {successful_moves} files successfully")
    
    def create_new_files(self):
        """Create new configuration and documentation files."""
        print("📝 Creating new configuration files...")
        
        # Create environment-specific configs
        env_configs = {
            "development.yml": {
                "environment": "development",
                "debug": True,
                "api_host": "localhost",
                "api_port": 8000,
                "database_url": "sqlite:///dev.db",
                "log_level": "DEBUG"
            },
            "staging.yml": {
                "environment": "staging", 
                "debug": False,
                "api_host": "0.0.0.0",
                "api_port": 8000,
                "database_url": "postgresql://staging_db",
                "log_level": "INFO"
            },
            "production.yml": {
                "environment": "production",
                "debug": False,
                "api_host": "0.0.0.0", 
                "api_port": 8000,
                "database_url": "postgresql://prod_db",
                "log_level": "WARNING"
            }
        }
        
        for filename, config in env_configs.items():
            config_file = self.project_root / "config" / "environments" / filename
            with open(config_file, 'w') as f:
                import yaml
                yaml.dump(config, f, default_flow_style=False)
        
        # Create .env.example
        env_example = self.project_root / ".env.example"
        env_example.write_text("""# Environment Configuration
ENVIRONMENT=development
DEBUG=true
API_HOST=localhost
API_PORT=8000
DATABASE_URL=sqlite:///app.db
LOG_LEVEL=INFO

# External APIs
YAHOO_FINANCE_API_KEY=your_api_key_here
ALPHA_VANTAGE_API_KEY=your_api_key_here

# MLflow
MLFLOW_TRACKING_URI=sqlite:///mlruns/mlflow.db

# Monitoring
PROMETHEUS_URL=http://localhost:9090
GRAFANA_URL=http://localhost:3000

# Cloud Storage (optional)
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
S3_BUCKET_NAME=your_bucket_name
""")
        
        # Create Makefile
        makefile = self.project_root / "Makefile"
        makefile.write_text(""".PHONY: help install test lint format clean docker-build docker-run

help: ## Show this help message
\t@echo 'Usage: make [target]'
\t@echo ''
\t@echo 'Targets:'
\t@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "\\033[36m%-30s\\033[0m %s\\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dependencies
\tpip install -r requirements.txt
\tpip install -r requirements-dev.txt

test: ## Run tests
\tpytest tests/ -v --cov=src

lint: ## Run linting
\tflake8 src/ tests/
\tmypy src/

format: ## Format code
\tblack src/ tests/
\tisort src/ tests/

clean: ## Clean cache files
\tfind . -type f -name "*.pyc" -delete
\tfind . -type d -name "__pycache__" -delete
\tfind . -type d -name "*.egg-info" -exec rm -rf {} +

docker-build: ## Build Docker image
\tdocker build -f deployment/docker/Dockerfile.api -t mlops-stock-api .

docker-run: ## Run Docker container
\tdocker-compose -f deployment/docker/docker-compose.yml up

monitoring: ## Start monitoring stack
\tpython scripts/monitoring/start_monitoring.py

api: ## Start API server
\tuvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

experiments: ## Run ML experiments
\tpython scripts/training/run_experiments.py --run-all
""")
        
        print("✅ New configuration files created")
    
    def update_imports(self):
        """Update import statements in moved files."""
        print("🔄 Updating import statements...")
        
        # This is a simplified version - in practice, you'd want more sophisticated import updating
        import_updates = {
            "src.data.stock_data": "src.data.ingestion.yahoo_finance",
            "src.models.predictors": "src.models.traditional.predictors",
            "src.experiments.mlflow_tracker": "src.experiments.tracking.mlflow_tracker",
            "src.utils.helpers": "src.utils.common.helpers",
            "config.config": "src.utils.config.settings"
        }
        
        # Update import statements in Python files
        for root, dirs, files in os.walk(self.project_root / "src"):
            for file in files:
                if file.endswith(".py"):
                    file_path = Path(root) / file
                    try:
                        content = file_path.read_text()
                        
                        for old_import, new_import in import_updates.items():
                            content = content.replace(f"from {old_import}", f"from {new_import}")
                            content = content.replace(f"import {old_import}", f"import {new_import}")
                        
                        file_path.write_text(content)
                        
                    except Exception as e:
                        print(f"⚠️ Could not update imports in {file_path}: {str(e)}")
        
        print("✅ Import statements updated")
    
    def create_restructure_log(self):
        """Create a log of all changes made."""
        log_file = self.project_root / "RESTRUCTURE_LOG.md"
        
        log_content = f"""# Project Restructuring Log
        
## Date: {os.popen('date').read().strip()}

## Changes Made:

### File Moves:
"""
        
        for move in self.moves_log:
            log_content += f"- {move}\n"
        
        log_content += f"""
### New Directory Structure Created:
- Organized by domain (api, data, models, experiments, monitoring, orchestration)
- Separated configuration files by environment
- Added comprehensive test structure
- Created infrastructure as code organization

### New Files Created:
- Environment-specific configuration files
- .env.example for environment variables
- Makefile for common tasks
- Professional project structure

### Backup Location:
- Original structure backed up to: {self.backup_dir}

## Next Steps:
1. Review moved files and update any remaining import statements
2. Test the restructured project: `make test`
3. Update documentation with new structure
4. Commit changes to version control
"""
        
        log_file.write_text(log_content)
        print(f"✅ Restructuring log created: {log_file}")
    
    def run_restructure(self):
        """Run the complete restructuring process."""
        print("🚀 Starting Project Restructuring")
        print("=" * 50)
        
        # Create backup first
        self.create_backup()
        
        # Create new directory structure
        self.create_directory_structure()
        
        # Move files to new locations
        self.move_files()
        
        # Create new configuration files
        self.create_new_files()
        
        # Update import statements
        self.update_imports()
        
        # Create log of changes
        self.create_restructure_log()
        
        print("\n" + "=" * 50)
        print("🎉 Project Restructuring Complete!")
        print("=" * 50)
        print(f"📁 Backup created at: {self.backup_dir}")
        print("📝 Review RESTRUCTURE_LOG.md for detailed changes")
        print("\n🔄 Next steps:")
        print("1. Test the restructured project: make test")
        print("2. Update any remaining import statements")
        print("3. Review and update documentation")
        print("4. Commit changes to version control")
        print("\n✅ Your MLOps project now follows professional structure!")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Restructure MLOps project")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without making changes")
    parser.add_argument("--project-root", default=".", help="Project root directory")
    
    args = parser.parse_args()
    
    restructurer = ProjectRestructurer(args.project_root)
    
    if args.dry_run:
        print("🔍 DRY RUN - Showing what would be done:")
        moves = restructurer.define_file_moves()
        for old_path, new_path in moves:
            print(f"  {old_path} → {new_path}")
    else:
        restructurer.run_restructure()
