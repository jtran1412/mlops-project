"""
FastAPI application for Stock Prediction API - Month 2.
Serves ML models for real-time stock prediction.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import os
import sys

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), "../.."))

from src.data.ingestion.yahoo_finance import StockDataLoader, get_feature_columns
from src.models.traditional.predictors import RegressionPredictor, ClassificationPredictor
from src.utils.common.helpers import setup_logging, ModelRegistry
from src.utils.config.settings import config

# Setup logging
logger = setup_logging()

# Initialize FastAPI app
app = FastAPI(
    title=config.api.TITLE,
    version=config.api.VERSION,
    description=config.api.DESCRIPTION,
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables for models and data loader
regression_model = None
classification_model = None
data_loader = None
model_registry = None

# Pydantic models for API
class StockRequest(BaseModel):
    ticker: str = Field(..., description="Stock ticker symbol (e.g., AAPL)", example="AAPL")
    days_ahead: int = Field(1, description="Number of days ahead to predict", ge=1, le=5)

class BulkStockRequest(BaseModel):
    tickers: List[str] = Field(..., description="List of stock ticker symbols", example=["AAPL", "MSFT", "GOOGL"])
    days_ahead: int = Field(1, description="Number of days ahead to predict", ge=1, le=5)

class PredictionResponse(BaseModel):
    ticker: str
    current_price: float
    predicted_return: float
    predicted_direction: int  # 0 = down, 1 = up
    direction_probability: float
    confidence: str  # "low", "medium", "high"
    prediction_date: str
    model_info: Dict[str, Any]

class HealthResponse(BaseModel):
    status: str
    timestamp: str
    models_loaded: bool
    data_loader_ready: bool

class ModelInfoResponse(BaseModel):
    regression_model: Dict[str, Any]
    classification_model: Dict[str, Any]
    last_trained: str
    feature_count: int

@app.on_event("startup")
async def startup_event():
    """Initialize models and data loader on startup."""
    global regression_model, classification_model, data_loader, model_registry
    
    logger.info("🚀 Starting Stock Prediction API...")
    
    try:
        # Initialize data loader
        data_loader = StockDataLoader()
        logger.info("✅ Data loader initialized")
        
        # Initialize model registry
        model_registry = ModelRegistry()
        logger.info("✅ Model registry initialized")
        
        # Load trained models if they exist
        reg_model_path = "models/best_regression_model.joblib"
        clf_model_path = "models/best_classification_model.joblib"
        
        if os.path.exists(reg_model_path) and os.path.exists(clf_model_path):
            regression_model = RegressionPredictor()
            regression_model.load_model(reg_model_path)
            
            classification_model = ClassificationPredictor()
            classification_model.load_model(clf_model_path)
            
            logger.info("✅ Pre-trained models loaded successfully")
        else:
            logger.warning("⚠️ No pre-trained models found. Training new models...")
            await train_models_background()
            
    except Exception as e:
        logger.error(f"❌ Startup failed: {str(e)}")
        raise

async def train_models_background():
    """Train models in the background."""
    global regression_model, classification_model
    
    try:
        logger.info("🏋️ Training models in background...")
        
        # Load recent data for training
        data = data_loader.prepare_ml_dataset(period="1y")
        feature_cols = get_feature_columns()
        
        # Train models
        regression_model = RegressionPredictor("random_forest")
        reg_metrics = regression_model.train(data, feature_cols)
        
        classification_model = ClassificationPredictor("random_forest")
        clf_metrics = classification_model.train(data, feature_cols)
        
        # Save models
        os.makedirs("models", exist_ok=True)
        regression_model.save_model("models/best_regression_model.joblib")
        classification_model.save_model("models/best_classification_model.joblib")
        
        # Register models
        model_registry.register_model(
            "regression_api", 
            "models/best_regression_model.joblib",
            reg_metrics,
            {"trained_at": datetime.now().isoformat(), "data_period": "1y"}
        )
        
        model_registry.register_model(
            "classification_api",
            "models/best_classification_model.joblib", 
            clf_metrics,
            {"trained_at": datetime.now().isoformat(), "data_period": "1y"}
        )
        
        logger.info("✅ Background model training completed")
        
    except Exception as e:
        logger.error(f"❌ Background training failed: {str(e)}")

def get_confidence_level(probability: float) -> str:
    """Determine confidence level based on probability."""
    if probability > 0.7 or probability < 0.3:
        return "high"
    elif probability > 0.6 or probability < 0.4:
        return "medium"
    else:
        return "low"

@app.get("/", response_model=Dict[str, str])
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Stock Prediction API - MLOps Pipeline",
        "version": config.api.VERSION,
        "docs": "/docs",
        "health": "/health"
    }

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy" if regression_model and classification_model else "degraded",
        timestamp=datetime.now().isoformat(),
        models_loaded=bool(regression_model and classification_model),
        data_loader_ready=bool(data_loader)
    )

@app.get("/models/info", response_model=ModelInfoResponse)
async def get_model_info():
    """Get information about loaded models."""
    if not regression_model or not classification_model:
        raise HTTPException(status_code=503, detail="Models not loaded")
    
    reg_info = model_registry.get_model_info("regression_api") or {}
    clf_info = model_registry.get_model_info("classification_api") or {}
    
    return ModelInfoResponse(
        regression_model={
            "type": regression_model.model_name if hasattr(regression_model, 'model_name') else "unknown",
            "features": len(regression_model.feature_columns),
            "metrics": reg_info.get("metrics", {})
        },
        classification_model={
            "type": classification_model.model_name if hasattr(classification_model, 'model_name') else "unknown", 
            "features": len(classification_model.feature_columns),
            "metrics": clf_info.get("metrics", {})
        },
        last_trained=reg_info.get("registered_at", "unknown"),
        feature_count=len(get_feature_columns())
    )

@app.post("/predict", response_model=PredictionResponse)
async def predict_stock(request: StockRequest):
    """Predict stock movement for a single ticker."""
    if not regression_model or not classification_model:
        raise HTTPException(status_code=503, detail="Models not loaded")
    
    try:
        # Fetch recent data for the ticker
        ticker_data = data_loader.prepare_ml_dataset(
            tickers=[request.ticker], 
            period="3mo"
        )
        
        if ticker_data.empty:
            raise HTTPException(status_code=404, detail=f"No data found for ticker {request.ticker}")
        
        # Get the most recent data point
        latest_data = ticker_data.tail(1)
        
        # Make predictions
        predicted_return = regression_model.predict(latest_data)[0]
        predicted_direction, direction_probability = classification_model.predict(latest_data)
        
        return PredictionResponse(
            ticker=request.ticker,
            current_price=float(latest_data['Close'].iloc[0]),
            predicted_return=float(predicted_return),
            predicted_direction=int(predicted_direction[0]),
            direction_probability=float(direction_probability[0]),
            confidence=get_confidence_level(direction_probability[0]),
            prediction_date=datetime.now().isoformat(),
            model_info={
                "regression_model": regression_model.model_name if hasattr(regression_model, 'model_name') else "unknown",
                "classification_model": classification_model.model_name if hasattr(classification_model, 'model_name') else "unknown",
                "data_date": latest_data['Date'].iloc[0].isoformat()
            }
        )
        
    except Exception as e:
        logger.error(f"Prediction error for {request.ticker}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")

@app.post("/predict/bulk", response_model=List[PredictionResponse])
async def predict_stocks_bulk(request: BulkStockRequest):
    """Predict stock movements for multiple tickers."""
    if not regression_model or not classification_model:
        raise HTTPException(status_code=503, detail="Models not loaded")
    
    if len(request.tickers) > 20:  # Limit for API performance
        raise HTTPException(status_code=400, detail="Maximum 20 tickers allowed per request")
    
    results = []
    
    for ticker in request.tickers:
        try:
            # Create individual request
            individual_request = StockRequest(ticker=ticker, days_ahead=request.days_ahead)
            prediction = await predict_stock(individual_request)
            results.append(prediction)
            
        except HTTPException as e:
            # Skip tickers that fail but continue with others
            logger.warning(f"Skipping {ticker}: {e.detail}")
            continue
    
    if not results:
        raise HTTPException(status_code=404, detail="No valid predictions generated")
    
    return results

@app.post("/models/retrain")
async def retrain_models(background_tasks: BackgroundTasks):
    """Trigger model retraining."""
    background_tasks.add_task(train_models_background)
    return {"message": "Model retraining started in background"}

@app.get("/tickers/supported")
async def get_supported_tickers():
    """Get list of supported stock tickers."""
    return {
        "tickers": data_loader.sp500_tickers if data_loader else [],
        "count": len(data_loader.sp500_tickers) if data_loader else 0,
        "note": "API supports any valid Yahoo Finance ticker symbol"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app", 
        host=config.api.HOST,
        port=config.api.PORT,
        reload=config.api.DEBUG,
        log_level="info"
    )
