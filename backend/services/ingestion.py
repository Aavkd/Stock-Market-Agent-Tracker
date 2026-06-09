import yfinance as yf
import requests
import feedparser
import sqlite3
import pandas as pd
from datetime import datetime
from services.indicators import compute_rsi, compute_sma, compute_volatility_30d
from services.sentiment import score_text

def fetch_stock_data(ticker: str, conn: sqlite3.Connection) -> dict:
    """
    Fetches stock data and calculates indicators, upserts to DB.
    """
    ticker_obj = yf.Ticker(ticker)
    info = ticker_obj.info
    
    name = info.get("longName") or info.get("shortName") or ticker
    current_price = info.get("currentPrice") or info.get("regularMarketPrice") or 0.0
    
    # Calculate change_percent using currentPrice and previousClose if regularMarketChangePercent is not available or wrong
    change_percent = info.get("regularMarketChangePercent") or 0.0
    if change_percent == 0 and info.get("previousClose") and current_price:
        change_percent = ((current_price - info.get("previousClose")) / info.get("previousClose")) * 100
        
    volume = info.get("regularMarketVolume", 0)
    beta = info.get("beta")
    sector = info.get("sector")
    
    hist = ticker_obj.history(period="1y")
    close_series = hist["Close"] if not hist.empty and "Close" in hist else pd.Series(dtype=float)
    
    rsi_14 = compute_rsi(close_series, 14)
    sma_50 = compute_sma(close_series, 50)
    sma_200 = compute_sma(close_series, 200)
    volatility_30d = compute_volatility_30d(close_series)
    
    data = {
        "ticker": ticker,
        "name": name,
        "current_price": float(current_price) if current_price else 0.0,
        "change_percent": float(change_percent) if change_percent else 0.0,
        "volume": int(volume) if volume else 0,
        "rsi_14": rsi_14,
        "sma_50": sma_50,
        "sma_200": sma_200,
        "volatility_30d": volatility_30d,
        "beta": beta,
        "sector": sector,
        "is_followed": 0 # Default to 0, will be overwritten if already followed and using INSERT OR REPLACE
    }
    
    # Get is_followed from db first to preserve it
    cur = conn.cursor()
    cur.execute("SELECT is_followed FROM stocks WHERE ticker = ?", (ticker,))
    row = cur.fetchone()
    if row:
        # Assuming row returns dict-like due to row_factory
        data["is_followed"] = row[0] if type(row) is tuple else row["is_followed"]
        
    cur.execute('''
        INSERT OR REPLACE INTO stocks 
        (ticker, name, current_price, change_percent, volume, rsi_14, sma_50, sma_200, volatility_30d, beta, sector, is_followed, last_updated)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    ''', (
        data["ticker"], data["name"], data["current_price"], data["change_percent"], data["volume"],
        data["rsi_14"], data["sma_50"], data["sma_200"], data["volatility_30d"], data["beta"],
        data["sector"], data["is_followed"]
    ))
    conn.commit()
    
    return data

def fetch_news_for_ticker(ticker: str, conn: sqlite3.Connection) -> int:
    """Returns the count of new articles inserted."""
    cur = conn.cursor()
    
    # Get settings
    cur.execute("SELECT key, value FROM settings")
    settings_rows = cur.fetchall()
    # Handle both tuple and sqlite3.Row returns gracefully
    settings = { (row[0] if type(row) is tuple else row["key"]) : (row[1] if type(row) is tuple else row["value"]) for row in settings_rows}
    
    rss_yfinance_enabled = str(settings.get("rss_yfinance_enabled", "0")) == "1"
    newsapi_enabled = str(settings.get("newsapi_enabled", "0")) == "1"
    rss_feeds_enabled = str(settings.get("rss_feeds_enabled", "0")) == "1"
    newsapi_key = settings.get("newsapi_key", "")
    
    articles = []
    
    if rss_yfinance_enabled:
        try:
            yf_news = yf.Ticker(ticker).news
            for item in yf_news:
                pub_time = item.get("providerPublishTime")
                dt = datetime.fromtimestamp(pub_time).strftime('%Y-%m-%d %H:%M:%S') if pub_time else None
                articles.append({
                    "title": item.get("title", ""),
                    "url": item.get("link", ""),
                    "source": item.get("publisher", ""),
                    "published_at": dt
                })
        except Exception:
            pass

    if newsapi_enabled and newsapi_key:
        try:
            url = f"https://newsapi.org/v2/everything?q={ticker}&apiKey={newsapi_key}&sortBy=publishedAt&pageSize=10&language=en"
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("articles", []):
                    pub_str = item.get("publishedAt", "")
                    if pub_str:
                        dt = pub_str.replace("T", " ").replace("Z", "")
                    else:
                        dt = None
                        
                    articles.append({
                        "title": item.get("title", ""),
                        "url": item.get("url", ""),
                        "source": item.get("source", {}).get("name", ""),
                        "published_at": dt
                    })
        except Exception:
            pass

    if rss_feeds_enabled:
        feeds = [
            "https://feeds.reuters.com/reuters/businessNews",
            f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US",
            "https://www.lesechos.fr/rss/rss_finance.xml",
        ]
        for f in feeds:
            try:
                parsed = feedparser.parse(f)
                for entry in parsed.entries:
                    title = entry.get("title", "")
                    if ticker.lower() in title.lower():
                        dt = None
                        if "published" in entry:
                            dt = entry.published
                        articles.append({
                            "title": title,
                            "url": entry.get("link", ""),
                            "source": parsed.feed.get("title", ""),
                            "published_at": dt
                        })
            except Exception:
                pass

    new_articles_count = 0
    for art in articles:
        url = art["url"]
        if not url: continue
        
        cur.execute("SELECT id FROM news WHERE url = ?", (url,))
        if cur.fetchone() is None:
            score, label = score_text(art["title"])
            
            cur.execute('''
                INSERT INTO news (ticker, title, url, source, published_at, sentiment_score, sentiment_label)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (ticker, art["title"], url, art["source"], art["published_at"], score, label))
            new_articles_count += 1
            
    conn.commit()
    return new_articles_count
