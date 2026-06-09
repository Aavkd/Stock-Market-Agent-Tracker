import pandas as pd
import numpy as np
from typing import Optional

def compute_rsi(close: pd.Series, period: int = 14) -> Optional[float]:
    """
    Wilder RSI. Returns the most recent value rounded to 2 decimals.
    Returns None if len(close) < period + 1.
    Algorithm:
      1. Compute daily differences: delta = close.diff()
      2. Separate gains (delta.clip(lower=0)) and losses (-delta.clip(upper=0))
      3. Use exponential weighted mean with alpha=1/period (min_periods=period)
      4. RS = avg_gain / avg_loss; RSI = 100 - (100 / (1 + RS))
    """
    if len(close) < period + 1:
        return None
        
    delta = close.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    
    # Wilder's smoothing method uses alpha=1/period and adjust=False
    avg_gain = gains.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    
    last_gain = avg_gain.iloc[-1]
    last_loss = avg_loss.iloc[-1]
    
    if last_loss == 0:
        rsi = 100.0
    else:
        rs = last_gain / last_loss
        rsi = 100 - (100 / (1 + rs))
        
    return round(float(rsi), 2)

def compute_sma(close: pd.Series, period: int) -> Optional[float]:
    """Returns the most recent SMA or None if insufficient data."""
    if len(close) < period:
        return None
    sma = close.rolling(window=period).mean().iloc[-1]
    return round(float(sma), 2)

def compute_volatility_30d(close: pd.Series) -> Optional[float]:
    """
    Annualized historical volatility.
    1. Take last 31 closes (to get 30 log-return values)
    2. log_returns = np.log(close / close.shift(1)).dropna()
    3. Return log_returns.std() * sqrt(252), rounded to 4 decimals
    """
    if len(close) < 31:
        return None
    last_31 = close.tail(31)
    log_returns = np.log(last_31 / last_31.shift(1)).dropna()
    
    # Sample standard deviation
    volatility = log_returns.std() * np.sqrt(252)
    return round(float(volatility), 4)
