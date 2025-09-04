"""
Tests for data loading and processing functionality.
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock

from src.data.stock_data import StockDataLoader, get_feature_columns, get_target_columns


class TestStockDataLoader:
    """Test the StockDataLoader class."""
    
    def test_init(self):
        """Test StockDataLoader initialization."""
        loader = StockDataLoader()
        assert hasattr(loader, 'sp500_tickers')
        assert len(loader.sp500_tickers) > 0
        assert 'AAPL' in loader.sp500_tickers
    
    def test_get_feature_columns(self):
        """Test feature columns function."""
        features = get_feature_columns()
        assert isinstance(features, list)
        assert len(features) > 0
        assert 'Close' in features
        assert 'Volume' in features
        assert 'RSI' in features
    
    def test_get_target_columns(self):
        """Test target columns function."""
        targets = get_target_columns()
        assert isinstance(targets, list)
        assert len(targets) > 0
        assert 'Next_Day_Return' in targets
        assert 'Next_Day_Direction' in targets
    
    @patch('yfinance.Ticker')
    def test_fetch_stock_data_success(self, mock_ticker):
        """Test successful stock data fetching."""
        # Mock yfinance response
        mock_hist = pd.DataFrame({
            'Open': [100, 101, 102],
            'High': [105, 106, 107],
            'Low': [95, 96, 97],
            'Close': [103, 104, 105],
            'Volume': [1000000, 1100000, 1200000]
        }, index=pd.date_range('2024-01-01', periods=3))
        
        mock_ticker.return_value.history.return_value = mock_hist
        
        loader = StockDataLoader()
        result = loader.fetch_stock_data(['TEST'], period="1d")
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 3
        assert 'Ticker' in result.columns
        assert result['Ticker'].iloc[0] == 'TEST'
    
    @patch('yfinance.Ticker')
    def test_fetch_stock_data_empty_response(self, mock_ticker):
        """Test handling of empty yfinance response."""
        mock_ticker.return_value.history.return_value = pd.DataFrame()
        
        loader = StockDataLoader()
        
        with pytest.raises(ValueError, match="No data was successfully fetched"):
            loader.fetch_stock_data(['INVALID'], period="1d")
    
    def test_add_technical_indicators(self, sample_stock_data):
        """Test technical indicators calculation."""
        loader = StockDataLoader()
        result = loader.add_technical_indicators(sample_stock_data)
        
        # Check that indicators were added
        expected_indicators = ['Price_Change', 'MA_5', 'MA_20', 'Volatility_5d', 'RSI', 'BB_Position']
        for indicator in expected_indicators:
            assert indicator in result.columns
        
        # Check that values are reasonable
        assert not result['Price_Change'].isna().all()
        assert result['RSI'].between(0, 100).all()
        assert result['BB_Position'].between(0, 1, inclusive='both').all()
    
    def test_create_target_variable(self, sample_stock_data):
        """Test target variable creation."""
        loader = StockDataLoader()
        # First add technical indicators
        data_with_indicators = loader.add_technical_indicators(sample_stock_data)
        result = loader.create_target_variable(data_with_indicators)
        
        # Check target columns exist
        assert 'Next_Day_Return' in result.columns
        assert 'Next_Day_Direction' in result.columns
        
        # Check that direction is binary
        assert result['Next_Day_Direction'].isin([0, 1]).all()
        
        # Check that some rows were removed (no future data)
        assert len(result) < len(data_with_indicators)
    
    def test_data_validation(self):
        """Test data validation with invalid data."""
        from src.utils.helpers import validate_data
        
        # Test missing columns
        df = pd.DataFrame({'A': [1, 2, 3]})
        with pytest.raises(ValueError, match="Missing required columns"):
            validate_data(df, ['A', 'B'])
        
        # Test all-NaN columns
        df = pd.DataFrame({'A': [1, 2, 3], 'B': [np.nan, np.nan, np.nan]})
        with pytest.raises(ValueError, match="Columns with all NaN values"):
            validate_data(df, ['A', 'B'])


class TestDataProcessing:
    """Test data processing utilities."""
    
    def test_calculate_returns(self):
        """Test return calculation."""
        from src.utils.helpers import calculate_returns
        
        prices = pd.Series([100, 102, 101, 103])
        returns = calculate_returns(prices)
        
        expected = pd.Series([np.nan, 0.02, -0.0098, 0.0198], name=prices.name)
        pd.testing.assert_series_equal(returns, expected, check_exact=False, atol=0.001)
    
    def test_calculate_sharpe_ratio(self):
        """Test Sharpe ratio calculation."""
        from src.utils.helpers import calculate_sharpe_ratio
        
        # Test with positive returns
        returns = pd.Series([0.01, 0.02, -0.01, 0.015, 0.005])
        sharpe = calculate_sharpe_ratio(returns)
        assert isinstance(sharpe, float)
        assert not np.isnan(sharpe)
        
        # Test with empty series
        empty_returns = pd.Series([])
        sharpe_empty = calculate_sharpe_ratio(empty_returns)
        assert sharpe_empty == 0.0
    
    def test_calculate_max_drawdown(self):
        """Test maximum drawdown calculation."""
        from src.utils.helpers import calculate_max_drawdown
        
        # Simulate declining returns
        returns = pd.Series([0.05, -0.02, -0.03, -0.01, 0.02])
        max_dd = calculate_max_drawdown(returns)
        
        assert isinstance(max_dd, float)
        assert max_dd <= 0  # Drawdown should be negative or zero
    
    def test_split_by_date(self, sample_stock_data):
        """Test date-based data splitting."""
        from src.utils.helpers import split_by_date
        
        train_df, test_df = split_by_date(sample_stock_data, 'Date', train_ratio=0.8)
        
        assert len(train_df) + len(test_df) == len(sample_stock_data)
        assert len(train_df) == int(len(sample_stock_data) * 0.8)
        assert train_df['Date'].max() <= test_df['Date'].min()
