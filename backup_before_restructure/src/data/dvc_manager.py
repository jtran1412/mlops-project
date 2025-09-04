"""
DVC (Data Version Control) manager for stock prediction pipeline.
Handles data versioning, pipeline management, and reproducibility.
"""

import os
import subprocess
import json
import yaml
from datetime import datetime
from typing import Dict, List, Any, Optional
import pandas as pd
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DVCManager:
    """Manage DVC operations for data versioning and pipeline management."""
    
    def __init__(self, project_root: str = "."):
        """
        Initialize DVC manager.
        
        Args:
            project_root: Path to project root directory
        """
        self.project_root = os.path.abspath(project_root)
        self.data_dir = os.path.join(self.project_root, "data")
        self.models_dir = os.path.join(self.project_root, "models")
        
        # Ensure directories exist
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.models_dir, exist_ok=True)
        os.makedirs(os.path.join(self.data_dir, "raw"), exist_ok=True)
        os.makedirs(os.path.join(self.data_dir, "processed"), exist_ok=True)
    
    def run_command(self, command: List[str], cwd: str = None) -> subprocess.CompletedProcess:
        """Run a command and return the result."""
        if cwd is None:
            cwd = self.project_root
        
        logger.info(f"Running: {' '.join(command)}")
        
        try:
            result = subprocess.run(
                command, 
                cwd=cwd, 
                capture_output=True, 
                text=True, 
                check=True
            )
            return result
        except subprocess.CalledProcessError as e:
            logger.error(f"Command failed: {e}")
            logger.error(f"STDOUT: {e.stdout}")
            logger.error(f"STDERR: {e.stderr}")
            raise
    
    def init_dvc(self, remote_url: str = None) -> bool:
        """
        Initialize DVC repository.
        
        Args:
            remote_url: Optional remote storage URL (S3, GCS, etc.)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if DVC is already initialized
            if os.path.exists(os.path.join(self.project_root, ".dvc")):
                logger.info("DVC already initialized")
                return True
            
            # Initialize DVC
            self.run_command(["dvc", "init"])
            logger.info("✅ DVC initialized successfully")
            
            # Add remote storage if provided
            if remote_url:
                self.add_remote("origin", remote_url, default=True)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize DVC: {str(e)}")
            return False
    
    def add_remote(self, name: str, url: str, default: bool = False) -> bool:
        """
        Add DVC remote storage.
        
        Args:
            name: Remote name
            url: Remote URL (s3://bucket, gs://bucket, etc.)
            default: Set as default remote
            
        Returns:
            True if successful
        """
        try:
            # Add remote
            self.run_command(["dvc", "remote", "add", name, url])
            
            # Set as default if requested
            if default:
                self.run_command(["dvc", "remote", "default", name])
            
            logger.info(f"✅ Added DVC remote '{name}': {url}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to add remote: {str(e)}")
            return False
    
    def add_data(self, file_path: str, commit_message: str = None) -> bool:
        """
        Add data file to DVC tracking.
        
        Args:
            file_path: Path to data file
            commit_message: Git commit message
            
        Returns:
            True if successful
        """
        try:
            # Add to DVC
            self.run_command(["dvc", "add", file_path])
            
            # Add .dvc file to git
            dvc_file = file_path + ".dvc"
            if os.path.exists(dvc_file):
                self.run_command(["git", "add", dvc_file])
                self.run_command(["git", "add", ".gitignore"])
                
                # Commit if message provided
                if commit_message:
                    self.run_command(["git", "commit", "-m", commit_message])
            
            logger.info(f"✅ Added {file_path} to DVC tracking")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to add data to DVC: {str(e)}")
            return False
    
    def create_pipeline_stage(self, name: str, command: List[str], 
                            deps: List[str] = None, outs: List[str] = None,
                            params: List[str] = None, metrics: List[str] = None) -> bool:
        """
        Create a DVC pipeline stage.
        
        Args:
            name: Stage name
            command: Command to run
            deps: Dependencies (input files)
            outs: Outputs (output files)
            params: Parameter files
            metrics: Metrics files
            
        Returns:
            True if successful
        """
        try:
            cmd = ["dvc", "stage", "add", "-n", name]
            
            # Add dependencies
            if deps:
                for dep in deps:
                    cmd.extend(["-d", dep])
            
            # Add outputs
            if outs:
                for out in outs:
                    cmd.extend(["-o", out])
            
            # Add parameters
            if params:
                for param in params:
                    cmd.extend(["-p", param])
            
            # Add metrics
            if metrics:
                for metric in metrics:
                    cmd.extend(["-M", metric])
            
            # Add command
            cmd.extend(command)
            
            self.run_command(cmd)
            logger.info(f"✅ Created pipeline stage '{name}'")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to create pipeline stage: {str(e)}")
            return False
    
    def create_stock_pipeline(self) -> bool:
        """Create complete stock prediction pipeline."""
        try:
            logger.info("🔧 Creating stock prediction DVC pipeline...")
            
            # Stage 1: Data ingestion
            self.create_pipeline_stage(
                name="data_ingestion",
                command=["python", "src/data/stock_data.py", "--output", "data/raw/stock_data.csv"],
                outs=["data/raw/stock_data.csv"],
                params=["params.yaml:data_ingestion"]
            )
            
            # Stage 2: Data preprocessing
            self.create_pipeline_stage(
                name="preprocessing",
                command=["python", "scripts/preprocess_data.py"],
                deps=["data/raw/stock_data.csv", "src/data/stock_data.py"],
                outs=["data/processed/features.csv", "data/processed/targets.csv"],
                params=["params.yaml:preprocessing"]
            )
            
            # Stage 3: Model training
            self.create_pipeline_stage(
                name="train_models",
                command=["python", "scripts/train_models.py"],
                deps=["data/processed/features.csv", "data/processed/targets.csv"],
                outs=["models/best_model.joblib"],
                metrics=["metrics/train_metrics.json"],
                params=["params.yaml:training"]
            )
            
            # Stage 4: Model evaluation
            self.create_pipeline_stage(
                name="evaluate",
                command=["python", "scripts/evaluate_models.py"],
                deps=["models/best_model.joblib", "data/processed/features.csv"],
                metrics=["metrics/eval_metrics.json"],
                params=["params.yaml:evaluation"]
            )
            
            logger.info("✅ Stock prediction pipeline created")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to create pipeline: {str(e)}")
            return False
    
    def run_pipeline(self, stage: str = None) -> bool:
        """
        Run DVC pipeline.
        
        Args:
            stage: Specific stage to run (None for full pipeline)
            
        Returns:
            True if successful
        """
        try:
            cmd = ["dvc", "repro"]
            if stage:
                cmd.append(stage)
            
            self.run_command(cmd)
            logger.info(f"✅ Pipeline {'stage ' + stage if stage else ''} executed successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Pipeline execution failed: {str(e)}")
            return False
    
    def push_data(self, remote: str = None) -> bool:
        """
        Push data to remote storage.
        
        Args:
            remote: Remote name (None for default)
            
        Returns:
            True if successful
        """
        try:
            cmd = ["dvc", "push"]
            if remote:
                cmd.extend(["-r", remote])
            
            self.run_command(cmd)
            logger.info("✅ Data pushed to remote storage")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to push data: {str(e)}")
            return False
    
    def pull_data(self, remote: str = None) -> bool:
        """
        Pull data from remote storage.
        
        Args:
            remote: Remote name (None for default)
            
        Returns:
            True if successful
        """
        try:
            cmd = ["dvc", "pull"]
            if remote:
                cmd.extend(["-r", remote])
            
            self.run_command(cmd)
            logger.info("✅ Data pulled from remote storage")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to pull data: {str(e)}")
            return False
    
    def get_pipeline_status(self) -> Dict[str, Any]:
        """Get pipeline status and metrics."""
        try:
            # Get pipeline status
            result = self.run_command(["dvc", "status"])
            status = result.stdout
            
            # Get metrics
            metrics = {}
            metrics_files = ["metrics/train_metrics.json", "metrics/eval_metrics.json"]
            
            for metrics_file in metrics_files:
                metrics_path = os.path.join(self.project_root, metrics_file)
                if os.path.exists(metrics_path):
                    with open(metrics_path, 'r') as f:
                        file_metrics = json.load(f)
                        metrics[metrics_file] = file_metrics
            
            return {
                "status": status,
                "metrics": metrics,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get pipeline status: {str(e)}")
            return {}
    
    def create_params_file(self) -> bool:
        """Create parameters file for DVC pipeline."""
        params = {
            "data_ingestion": {
                "tickers": ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"],
                "period": "2y",
                "interval": "1d"
            },
            "preprocessing": {
                "test_size": 0.2,
                "random_state": 42,
                "scale_features": True
            },
            "training": {
                "models": ["random_forest", "xgboost", "lstm"],
                "cross_validation": {
                    "cv_folds": 5,
                    "scoring": "r2"
                },
                "hyperparameters": {
                    "random_forest": {
                        "n_estimators": [100, 200, 300],
                        "max_depth": [5, 10, 15]
                    },
                    "xgboost": {
                        "n_estimators": [100, 200],
                        "max_depth": [4, 6, 8],
                        "learning_rate": [0.05, 0.1, 0.2]
                    },
                    "lstm": {
                        "units": [50, 100],
                        "epochs": [50, 100],
                        "batch_size": [32, 64]
                    }
                }
            },
            "evaluation": {
                "metrics": ["r2", "mse", "mae", "accuracy"],
                "test_size": 0.2
            }
        }
        
        params_file = os.path.join(self.project_root, "params.yaml")
        
        try:
            with open(params_file, 'w') as f:
                yaml.dump(params, f, default_flow_style=False)
            
            logger.info(f"✅ Created params file: {params_file}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to create params file: {str(e)}")
            return False
    
    def version_dataset(self, dataset_path: str, version_tag: str, 
                       description: str = None) -> bool:
        """
        Create a version tag for a dataset.
        
        Args:
            dataset_path: Path to dataset
            version_tag: Version tag (e.g., 'v1.0', 'baseline')
            description: Version description
            
        Returns:
            True if successful
        """
        try:
            # Add dataset to DVC if not already tracked
            if not os.path.exists(dataset_path + ".dvc"):
                self.add_data(dataset_path)
            
            # Create git tag
            commit_msg = f"Data version {version_tag}"
            if description:
                commit_msg += f": {description}"
            
            # Commit current state
            self.run_command(["git", "add", "."])
            self.run_command(["git", "commit", "-m", commit_msg])
            
            # Create tag
            tag_msg = f"Dataset version {version_tag}"
            if description:
                tag_msg += f"\n\n{description}"
            
            self.run_command(["git", "tag", "-a", version_tag, "-m", tag_msg])
            
            logger.info(f"✅ Created dataset version {version_tag}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to version dataset: {str(e)}")
            return False
    
    def checkout_version(self, version_tag: str) -> bool:
        """
        Checkout a specific data version.
        
        Args:
            version_tag: Version tag to checkout
            
        Returns:
            True if successful
        """
        try:
            # Checkout git tag
            self.run_command(["git", "checkout", version_tag])
            
            # Checkout DVC data
            self.run_command(["dvc", "checkout"])
            
            logger.info(f"✅ Checked out version {version_tag}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to checkout version: {str(e)}")
            return False


def setup_dvc_project(project_root: str = ".") -> bool:
    """Set up complete DVC project structure."""
    logger.info("🚀 Setting up DVC project...")
    
    dvc_manager = DVCManager(project_root)
    
    # Initialize DVC
    if not dvc_manager.init_dvc():
        return False
    
    # Create parameters file
    if not dvc_manager.create_params_file():
        return False
    
    # Create pipeline
    if not dvc_manager.create_stock_pipeline():
        return False
    
    logger.info("✅ DVC project setup complete")
    return True


if __name__ == "__main__":
    # Demo usage
    setup_dvc_project()
