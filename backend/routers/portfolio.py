from fastapi import APIRouter, HTTPException, Depends
from typing import List
from database import get_db
from models import PortfolioPosition, PortfolioSummary, TransactionRequest
from tools.chat_tools import execute_portfolio_transaction

router = APIRouter()

@router.get("/", response_model=List[PortfolioPosition])
def get_portfolio(db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM portfolio")
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.get("/summary", response_model=PortfolioSummary)
def get_portfolio_summary(db=Depends(get_db)):
    cursor = db.cursor()
    
    # Get cash balance and initial balance
    cursor.execute("SELECT value FROM settings WHERE key='cash_balance'")
    cash_row = cursor.fetchone()
    cash_balance = float(cash_row[0]) if cash_row else 0.0
    
    cursor.execute("SELECT value FROM settings WHERE key='initial_balance'")
    initial_row = cursor.fetchone()
    initial_balance = float(initial_row[0]) if initial_row else 10000.0

    # Get positions with current price
    cursor.execute("""
        SELECT p.ticker, p.shares, p.average_purchase_price, p.last_updated, s.current_price
        FROM portfolio p
        LEFT JOIN stocks s ON p.ticker = s.ticker
    """)
    rows = cursor.fetchall()
    
    positions = []
    total_positions_value = 0.0
    
    for row in rows:
        pos = dict(row)
        current_price = pos.get("current_price") or 0.0
        total_position_value = pos["shares"] * current_price
        total_positions_value += total_position_value
        
        pos["total_position_value"] = total_position_value
        positions.append(pos)
        
    total_value = cash_balance + total_positions_value
    pnl_percent = ((total_value - initial_balance) / initial_balance) * 100 if initial_balance > 0 else 0.0
    
    return {
        "cash": cash_balance,
        "total_value": total_value,
        "pnl_percent": pnl_percent,
        "positions": positions
    }

@router.post("/transaction")
def execute_transaction(req: TransactionRequest, db=Depends(get_db)):
    result = execute_portfolio_transaction(req.ticker, req.action, req.shares, req.price, db)
    if result.startswith("Error"):
        raise HTTPException(status_code=400, detail=result)
    return {"ok": True, "message": result}
