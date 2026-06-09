def add_to_watchlist(ticker: str, conn) -> str:
    cursor = conn.cursor()
    cursor.execute("UPDATE stocks SET is_followed=1 WHERE ticker=?", (ticker,))
    conn.commit()
    return f"Ticker {ticker} was added to your watchlist."

def remove_from_watchlist(ticker: str, conn) -> str:
    cursor = conn.cursor()
    cursor.execute("UPDATE stocks SET is_followed=0 WHERE ticker=?", (ticker,))
    conn.commit()
    return f"Ticker {ticker} was removed from your watchlist."

def execute_portfolio_transaction(ticker: str, action: str, shares: float, price: float, conn) -> str:
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key='cash_balance'")
    row = cursor.fetchone()
    if not row:
        return "Error: cash_balance not found in settings."
    cash_balance = float(row[0])
    
    if action == "BUY":
        cost = shares * price
        if cash_balance < cost:
            return f"Error: Insufficient funds. Need {cost}, have {cash_balance}."
        
        cursor.execute("SELECT shares, average_purchase_price FROM portfolio WHERE ticker=?", (ticker,))
        pos = cursor.fetchone()
        if pos:
            old_shares = float(pos[0])
            old_avg = float(pos[1])
            new_avg = (old_shares * old_avg + shares * price) / (old_shares + shares)
            cursor.execute("UPDATE portfolio SET shares=?, average_purchase_price=? WHERE ticker=?", 
                           (old_shares + shares, new_avg, ticker))
        else:
            cursor.execute("INSERT INTO portfolio (ticker, shares, average_purchase_price) VALUES (?, ?, ?)", 
                           (ticker, shares, price))
            
        cursor.execute("UPDATE settings SET value=? WHERE key='cash_balance'", (str(cash_balance - cost),))
        
    elif action == "SELL":
        cursor.execute("SELECT shares FROM portfolio WHERE ticker=?", (ticker,))
        pos = cursor.fetchone()
        if not pos or float(pos[0]) < shares:
            return f"Error: Insufficient shares. Need {shares}."
            
        remaining = float(pos[0]) - shares
        if remaining == 0:
            cursor.execute("DELETE FROM portfolio WHERE ticker=?", (ticker,))
        else:
            cursor.execute("UPDATE portfolio SET shares=? WHERE ticker=?", (remaining, ticker))
            
        cursor.execute("UPDATE settings SET value=? WHERE key='cash_balance'", (str(cash_balance + shares * price),))
    else:
        return "Error: Invalid action."
        
    conn.commit()
    return f"Executed: {action} {shares} shares of {ticker} at {price}."
