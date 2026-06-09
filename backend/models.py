from pydantic import BaseModel
from typing import Optional, List

class StockBase(BaseModel):
    ticker: str
    name: str
    current_price: float
    change_percent: float
    volume: int
    rsi_14: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    volatility_30d: Optional[float] = None
    beta: Optional[float] = None
    sector: Optional[str] = None
    is_followed: int = 0

class NewsItem(BaseModel):
    id: int
    ticker: Optional[str]
    title: str
    url: Optional[str] = None
    source: Optional[str] = None
    published_at: Optional[str] = None
    sentiment_score: Optional[float] = None
    sentiment_label: Optional[str] = None

class AIReport(BaseModel):
    id: int
    ticker: Optional[str]
    report_type: str
    quantitative_score: Optional[int] = None
    recommendation: Optional[str] = None
    content: str   # JSON string
    created_at: str

class PortfolioPosition(BaseModel):
    ticker: str
    shares: float
    average_purchase_price: float
    last_updated: str

class PortfolioSummary(BaseModel):
    cash: float
    total_value: float
    pnl_percent: float
    positions: List[dict]   # PortfolioPosition + current_price, total_position_value

class ChatMessage(BaseModel):
    id: Optional[int] = None
    session_id: str
    role: str   # 'user' or 'assistant'
    content: str
    timestamp: Optional[str] = None

class AnalysisRequest(BaseModel):
    ticker: str

class TransactionRequest(BaseModel):
    ticker: str
    action: str   # 'BUY' or 'SELL'
    shares: float
    price: float

class SettingsUpdate(BaseModel):
    key: str
    value: str
