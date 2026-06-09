from fastapi import APIRouter, HTTPException, Depends
from typing import List
from pydantic import BaseModel
from database import get_db
from models import StockBase
from services.ingestion import fetch_stock_data

router = APIRouter()

class StockCreateRequest(BaseModel):
    ticker: str

@router.get("/", response_model=List[StockBase])
def get_stocks(db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM stocks")
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.get("/followed", response_model=List[StockBase])
def get_followed_stocks(db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM stocks WHERE is_followed=1")
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.get("/{ticker}", response_model=StockBase)
def get_stock(ticker: str, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM stocks WHERE ticker=?", (ticker,))
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Stock not found")
    return dict(row)

@router.post("/", response_model=StockBase)
def create_stock(req: StockCreateRequest, db=Depends(get_db)):
    data = fetch_stock_data(req.ticker, db)
    # The stub doesn't actually insert, so we do it here for now to make it testable
    cursor = db.cursor()
    cursor.execute(
        """INSERT OR REPLACE INTO stocks 
        (ticker, name, current_price, change_percent, volume, rsi_14, sma_50, sma_200, volatility_30d, beta, sector, is_followed)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (data["ticker"], data["name"], data["current_price"], data["change_percent"], data["volume"],
         data.get("rsi_14"), data.get("sma_50"), data.get("sma_200"), data.get("volatility_30d"), data.get("beta"),
         data.get("sector"), data.get("is_followed", 0))
    )
    db.commit()
    return data

@router.delete("/{ticker}")
def delete_stock(ticker: str, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("DELETE FROM stocks WHERE ticker=?", (ticker,))
    db.commit()
    return {"ok": True}

@router.patch("/{ticker}/follow")
def follow_stock(ticker: str, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("UPDATE stocks SET is_followed=1 WHERE ticker=?", (ticker,))
    db.commit()
    return {"ok": True}

@router.patch("/{ticker}/unfollow")
def unfollow_stock(ticker: str, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("UPDATE stocks SET is_followed=0 WHERE ticker=?", (ticker,))
    db.commit()
    return {"ok": True}
