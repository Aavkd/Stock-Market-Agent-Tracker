import json
import yfinance as yf
from backend.agents.base import call_llm

class AnalystAgent:
    def run(self, ticker: str, conn) -> dict:
        cur = conn.cursor()
        
        # 1. Reads latest stock data from stocks table for ticker.
        cur.execute("SELECT * FROM stocks WHERE ticker = ?", (ticker,))
        row = cur.fetchone()
        stock_data = dict(row) if row else {}
        
        # 2. Reads latest 10 news items for ticker from news table.
        cur.execute("SELECT * FROM news WHERE ticker = ? ORDER BY published_at DESC LIMIT 10", (ticker,))
        news_rows = cur.fetchall()
        news_items = [{"title": r["title"], "sentiment": r["sentiment_label"]} for r in news_rows]
        news_summary = json.dumps(news_items)
        
        # 3. Fetches pe, de, pm from yf.Ticker(ticker).info
        info = {}
        try:
            info = yf.Ticker(ticker).info
        except Exception:
            pass
            
        pe = info.get("trailingPE")
        de = info.get("debtToEquity")
        pm = info.get("profitMargins")
        
        # 4 & 5. Calls call_llm with the Analyst Agent prompt
        prompt = f"""You are a Financial Data Analyst Agent. Your job is to calculate core market metrics.
Input: Raw stock values (Close prices, volume) and recent news headlines.
Tasks:
- Compute 14-day RSI, 50-day and 200-day Simple Moving Averages.
- Calculate annualized historical volatility (30-day standard deviation of log returns).
- Summarize news headlines into a clean JSON array format.
Return ONLY a valid JSON object matching the requested schema.

Data Provided:
Ticker: {ticker}
RSI: {stock_data.get('rsi_14')}
Volatility: {stock_data.get('volatility_30d')}
Price: {stock_data.get('current_price')}
SMA50: {stock_data.get('sma_50')}
SMA200: {stock_data.get('sma_200')}
PE: {pe}, DE: {de}, PM: {pm}
News: {news_summary}"""
        
        llm_response = call_llm(prompt, conn, expect_json=True)
        
        price_rel_sma = f"Price: {stock_data.get('current_price')} vs SMA50: {stock_data.get('sma_50')} / SMA200: {stock_data.get('sma_200')}"
        
        result = {
            "ticker": ticker,
            "rsi": stock_data.get("rsi_14"),
            "volatility": stock_data.get("volatility_30d"),
            "price_rel_sma": price_rel_sma,
            "pe": pe,
            "de": de,
            "pm": pm,
            "news_summary": news_summary,
            "fundamental_raw": "",
            "technical_raw": ""
        }
        
        try:
            data = json.loads(llm_response)
            result["fundamental_raw"] = data.get("fundamental_raw", "")
            result["technical_raw"] = data.get("technical_raw", "")
        except json.JSONDecodeError:
            pass
            
        return result
