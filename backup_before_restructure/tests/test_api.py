"""
Tests for the FastAPI application.
"""

import pytest
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from src.api.main import app


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


class TestAPIEndpoints:
    """Test API endpoints."""
    
    def test_root_endpoint(self, client):
        """Test the root endpoint."""
        response = client.get("/")
        assert response.status_code == 200
        
        data = response.json()
        assert "message" in data
        assert "version" in data
        assert "docs" in data
    
    def test_health_endpoint(self, client):
        """Test the health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert "status" in data
        assert "timestamp" in data
        assert "models_loaded" in data
        assert "data_loader_ready" in data
    
    def test_supported_tickers_endpoint(self, client):
        """Test the supported tickers endpoint."""
        response = client.get("/tickers/supported")
        assert response.status_code == 200
        
        data = response.json()
        assert "tickers" in data
        assert "count" in data
        assert isinstance(data["tickers"], list)
        assert data["count"] >= 0
    
    @patch('src.api.main.regression_model')
    @patch('src.api.main.classification_model')
    @patch('src.api.main.data_loader')
    def test_predict_endpoint_success(self, mock_data_loader, mock_clf_model, mock_reg_model, client):
        """Test successful prediction endpoint."""
        # Mock data loader
        mock_data = MagicMock()
        mock_data.empty = False
        mock_data.tail.return_value.iloc = [MagicMock()]
        mock_data.tail.return_value.__getitem__ = MagicMock(return_value=MagicMock(iloc=[100.0]))
        mock_data.tail.return_value['Close'] = MagicMock(iloc=[100.0])
        mock_data.tail.return_value['Date'] = MagicMock(iloc=[MagicMock(isoformat=lambda: "2024-01-01T00:00:00")])
        
        mock_data_loader.prepare_ml_dataset.return_value = mock_data
        
        # Mock models
        mock_reg_model.predict.return_value = [0.01]
        mock_clf_model.predict.return_value = ([1], [0.65])
        mock_reg_model.model_name = "test_regression"
        mock_clf_model.model_name = "test_classification"
        
        # Make request
        response = client.post("/predict", json={"ticker": "AAPL", "days_ahead": 1})
        
        assert response.status_code == 200
        data = response.json()
        
        assert "ticker" in data
        assert "predicted_return" in data
        assert "predicted_direction" in data
        assert "direction_probability" in data
        assert "confidence" in data
        assert data["ticker"] == "AAPL"
    
    def test_predict_endpoint_invalid_ticker(self, client):
        """Test prediction endpoint with invalid ticker."""
        response = client.post("/predict", json={"ticker": "INVALID", "days_ahead": 1})
        # This might return 500 or 404 depending on the error handling
        assert response.status_code in [404, 500]
    
    def test_predict_endpoint_invalid_request(self, client):
        """Test prediction endpoint with invalid request data."""
        # Missing required field
        response = client.post("/predict", json={"days_ahead": 1})
        assert response.status_code == 422  # Validation error
        
        # Invalid days_ahead value
        response = client.post("/predict", json={"ticker": "AAPL", "days_ahead": 0})
        assert response.status_code == 422
    
    @patch('src.api.main.regression_model')
    @patch('src.api.main.classification_model')
    @patch('src.api.main.data_loader')
    def test_bulk_predict_endpoint(self, mock_data_loader, mock_clf_model, mock_reg_model, client):
        """Test bulk prediction endpoint."""
        # Mock data loader
        mock_data = MagicMock()
        mock_data.empty = False
        mock_data.tail.return_value.iloc = [MagicMock()]
        mock_data.tail.return_value.__getitem__ = MagicMock(return_value=MagicMock(iloc=[100.0]))
        mock_data.tail.return_value['Close'] = MagicMock(iloc=[100.0])
        mock_data.tail.return_value['Date'] = MagicMock(iloc=[MagicMock(isoformat=lambda: "2024-01-01T00:00:00")])
        
        mock_data_loader.prepare_ml_dataset.return_value = mock_data
        
        # Mock models
        mock_reg_model.predict.return_value = [0.01]
        mock_clf_model.predict.return_value = ([1], [0.65])
        mock_reg_model.model_name = "test_regression"
        mock_clf_model.model_name = "test_classification"
        
        # Make request
        response = client.post("/predict/bulk", json={
            "tickers": ["AAPL", "MSFT"], 
            "days_ahead": 1
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert isinstance(data, list)
        assert len(data) <= 2  # May be less if some tickers fail
    
    def test_bulk_predict_too_many_tickers(self, client):
        """Test bulk prediction with too many tickers."""
        tickers = [f"TICK{i}" for i in range(25)]  # More than 20 limit
        
        response = client.post("/predict/bulk", json={
            "tickers": tickers,
            "days_ahead": 1
        })
        
        assert response.status_code == 400
        assert "Maximum 20 tickers" in response.json()["detail"]
    
    def test_retrain_endpoint(self, client):
        """Test model retraining endpoint."""
        response = client.post("/models/retrain")
        assert response.status_code == 200
        
        data = response.json()
        assert "message" in data
        assert "retraining" in data["message"].lower()


class TestAPIValidation:
    """Test API request validation."""
    
    def test_stock_request_validation(self):
        """Test StockRequest model validation."""
        from src.api.main import StockRequest
        
        # Valid request
        request = StockRequest(ticker="AAPL", days_ahead=1)
        assert request.ticker == "AAPL"
        assert request.days_ahead == 1
        
        # Invalid days_ahead (too low)
        with pytest.raises(ValueError):
            StockRequest(ticker="AAPL", days_ahead=0)
        
        # Invalid days_ahead (too high)
        with pytest.raises(ValueError):
            StockRequest(ticker="AAPL", days_ahead=10)
    
    def test_bulk_stock_request_validation(self):
        """Test BulkStockRequest model validation."""
        from src.api.main import BulkStockRequest
        
        # Valid request
        request = BulkStockRequest(tickers=["AAPL", "MSFT"], days_ahead=1)
        assert request.tickers == ["AAPL", "MSFT"]
        assert request.days_ahead == 1
        
        # Empty tickers list should be invalid
        with pytest.raises(ValueError):
            BulkStockRequest(tickers=[], days_ahead=1)


class TestAPIUtilities:
    """Test API utility functions."""
    
    def test_get_confidence_level(self):
        """Test confidence level calculation."""
        from src.api.main import get_confidence_level
        
        assert get_confidence_level(0.8) == "high"
        assert get_confidence_level(0.2) == "high"
        assert get_confidence_level(0.65) == "medium"
        assert get_confidence_level(0.35) == "medium"
        assert get_confidence_level(0.5) == "low"


class TestAPIIntegration:
    """Integration tests for the API."""
    
    def test_api_startup(self):
        """Test that the API starts up correctly."""
        # This test ensures the app can be imported and initialized
        from src.api.main import app
        assert app is not None
        assert hasattr(app, 'routes')
    
    def test_openapi_schema(self, client):
        """Test that OpenAPI schema is generated."""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        assert "openapi" in schema
        assert "info" in schema
        assert "paths" in schema
    
    def test_docs_endpoint(self, client):
        """Test that documentation endpoint works."""
        response = client.get("/docs")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
