"""
Stock data ingestion and preprocessing module.
Fetches S&P 500 data using Yahoo Finance API.
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Tuple, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class StockDataLoader:
    """Handles stock data fetching and preprocessing for ML models."""
    
    def __init__(self):
        # S&P 500 tickers (top 20 for demo - you can expand this)
        self.sp500_tickers = [
            'AAPL', 'MSFT', 'AMZN', 'NVDA', 'GOOGL', 'TSLA', 'META', 'GOOG',
            'BRK-B', 'UNH', 'XOM', 'JNJ', 'JPM', 'V', 'PG', 'MA', 'HD', 'CVX', 'LLY', 'ABBV'
        ]
    
    def fetch_stock_data(self, 
                        tickers: Optional[List[str]] = None, 
                        period: str = "2y", 
                        interval: str = "1d") -> pd.DataFrame:
        """
        Fetch stock data for given tickers.
        
        Args:
            tickers: List of stock tickers. If None, uses S&P 500 subset
            period: Data period (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max)
            interval: Data interval (1m, 2m, 5m, 15m, 30m, 60m, 90m, 1h, 1d, 5d, 1wk, 1mo, 3mo)
        
        Returns:
            DataFrame with stock data
        """
        if tickers is None:
            tickers = self.sp500_tickers
            
        logger.info(f"Fetching data for {len(tickers)} tickers over {period} period")
        
        all_data = []
        
        for ticker in tickers:
            try:
                stock = yf.Ticker(ticker)
                hist = stock.history(period=period, interval=interval)
                
                if not hist.empty:
                    hist['Ticker'] = ticker
                    hist.reset_index(inplace=True)
                    all_data.append(hist)
                    logger.info(f"✓ Fetched {len(hist)} records for {ticker}")
                else:
                    logger.warning(f"✗ No data found for {ticker}")
                    
            except Exception as e:
                logger.error(f"✗ Error fetching {ticker}: {str(e)}")
                continue
        
        if all_data:
            combined_df = pd.concat(all_data, ignore_index=True)
            logger.info(f"Combined dataset: {len(combined_df)} total records")
            return combined_df
        else:
            raise ValueError("No data was successfully fetched")
    
    def add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add technical indicators for ML features.
        
        Args:
            df: Stock data DataFrame
            
        Returns:
            DataFrame with technical indicators added
        """
        df = df.copy()
        
        # Sort by ticker and date for proper calculation
        df = df.sort_values(['Ticker', 'Date']).reset_index(drop=True)
        
        # Group by ticker to calculate indicators per stock
        def calculate_indicators(group):
            # Price-based features
            group['Price_Change'] = group['Close'].pct_change()
            group['Price_Change_2d'] = group['Close'].pct_change(periods=2)
            group['Price_Change_5d'] = group['Close'].pct_change(periods=5)
            
            # Moving averages
            group['MA_5'] = group['Close'].rolling(window=5).mean()
            group['MA_20'] = group['Close'].rolling(window=20).mean()
            group['MA_50'] = group['Close'].rolling(window=50).mean()
            
            # Volatility
            group['Volatility_5d'] = group['Price_Change'].rolling(window=5).std()
            group['Volatility_20d'] = group['Price_Change'].rolling(window=20).std()
            
            # Volume indicators
            group['Volume_MA_20'] = group['Volume'].rolling(window=20).mean()
            group['Volume_Ratio'] = group['Volume'] / group['Volume_MA_20']
            
            # RSI (Relative Strength Index)
            delta = group['Close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            group['RSI'] = 100 - (100 / (1 + rs))
            
            # Bollinger Bands
            group['BB_Upper'] = group['MA_20'] + (group['Close'].rolling(window=20).std() * 2)
            group['BB_Lower'] = group['MA_20'] - (group['Close'].rolling(window=20).std() * 2)
            group['BB_Position'] = (group['Close'] - group['BB_Lower']) / (group['BB_Upper'] - group['BB_Lower'])
            
            return group
        
        df = df.groupby('Ticker').apply(calculate_indicators).reset_index(drop=True)
        
        logger.info("✓ Technical indicators added")
        return df
    
    def create_target_variable(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Create target variables for ML models.
        
        Args:
            df: Stock data DataFrame with indicators
            
        Returns:
            DataFrame with target variables
        """
        df = df.copy()
        df = df.sort_values(['Ticker', 'Date']).reset_index(drop=True)
        
        def add_targets(group):
            # Next day price change (regression target)
            group['Next_Day_Return'] = group['Close'].shift(-1) / group['Close'] - 1
            
            # Next day direction (classification target)
            group['Next_Day_Direction'] = (group['Next_Day_Return'] > 0).astype(int)
            
            # Multi-day targets
            group['Next_5Day_Return'] = group['Close'].shift(-5) / group['Close'] - 1
            group['Next_5Day_Direction'] = (group['Next_5Day_Return'] > 0).astype(int)
            
            return group
        
        df = df.groupby('Ticker').apply(add_targets).reset_index(drop=True)
        
        # Remove last few rows per ticker (no future data available)
        df = df.groupby('Ticker').apply(lambda x: x.iloc[:-5]).reset_index(drop=True)
        
        logger.info("✓ Target variables created")
        return df
    
    def prepare_ml_dataset(self, 
                          tickers: Optional[List[str]] = None, 
                          period: str = "2y") -> pd.DataFrame:
        """
        Complete pipeline to prepare ML-ready dataset.
        
        Args:
            tickers: Stock tickers to include
            period: Data period to fetch
            
        Returns:
            ML-ready DataFrame
        """
        logger.info("🚀 Starting ML dataset preparation...")
        
        # Fetch raw data
        df = self.fetch_stock_data(tickers=tickers, period=period)
        
        # Add technical indicators
        df = self.add_technical_indicators(df)
        
        # Create target variables
        df = self.create_target_variable(df)
        
        # Remove rows with NaN values
        initial_rows = len(df)
        df = df.dropna()
        final_rows = len(df)
        
        logger.info(f"✓ Dataset prepared: {final_rows} rows ({initial_rows - final_rows} removed due to NaN)")
        logger.info(f"✓ Date range: {df['Date'].min()} to {df['Date'].max()}")
        logger.info(f"✓ Tickers: {sorted(df['Ticker'].unique())}")
        
        return df


def get_feature_columns() -> List[str]:
    """Get list of feature columns for ML models."""
    return [
        'Open', 'High', 'Low', 'Close', 'Volume',
        'Price_Change', 'Price_Change_2d', 'Price_Change_5d',
        'MA_5', 'MA_20', 'MA_50',
        'Volatility_5d', 'Volatility_20d',
        'Volume_Ratio', 'RSI', 'BB_Position'
    ]


def get_target_columns() -> List[str]:
    """Get list of target columns."""
    return ['Next_Day_Return', 'Next_Day_Direction', 'Next_5Day_Return', 'Next_5Day_Direction']


if __name__ == "__main__":
    # Demo usage
    loader = StockDataLoader()
    data = loader.prepare_ml_dataset(period="1y")
    print(f"Dataset shape: {data.shape}")
    print(f"Columns: {list(data.columns)}")
    print(data.head())
