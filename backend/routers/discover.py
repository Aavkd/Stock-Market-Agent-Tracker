from fastapi import APIRouter, Depends
from typing import List
from database import get_db
from models import StockBase, NewsItem, AIReport

router = APIRouter()

@router.get("/gainers", response_model=List[StockBase])
def get_gainers(db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM stocks ORDER BY change_percent DESC LIMIT 10")
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.get("/losers", response_model=List[StockBase])
def get_losers(db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM stocks ORDER BY change_percent ASC LIMIT 10")
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.get("/recommendations")
def get_recommendations(db=Depends(get_db)):
    cursor = db.cursor()
    # We want stocks with latest report recommendation=BUY, sorted by quantitative_score DESC
    query = """
        SELECT s.*, r.quantitative_score, r.recommendation, r.content as report_content
        FROM stocks s
        JOIN (
            SELECT ticker, recommendation, quantitative_score, content
            FROM ai_reports r1
            WHERE created_at = (
                SELECT MAX(created_at) FROM ai_reports r2 WHERE r1.ticker = r2.ticker
            )
        ) r ON s.ticker = r.ticker
        WHERE r.recommendation = 'BUY'
        ORDER BY r.quantitative_score DESC
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.get("/macro-news", response_model=List[NewsItem])
def get_macro_news(db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM news WHERE ticker IS NULL ORDER BY published_at DESC LIMIT 50")
    rows = cursor.fetchall()
    return [dict(row) for row in rows]
