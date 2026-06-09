from fastapi import APIRouter, Depends
from typing import List
from database import get_db
from models import NewsItem

router = APIRouter()

@router.get("/", response_model=List[NewsItem])
def get_recent_news(db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM news ORDER BY published_at DESC LIMIT 50")
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.get("/{ticker}", response_model=List[NewsItem])
def get_news_for_ticker(ticker: str, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM news WHERE ticker=? ORDER BY published_at DESC", (ticker,))
    rows = cursor.fetchall()
    return [dict(row) for row in rows]
