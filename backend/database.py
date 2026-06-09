import sqlite3
import os

DATABASE_PATH = os.environ.get("DATABASE_PATH", "database.db")

def init_db():
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS stocks (
        ticker TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        current_price REAL NOT NULL,
        change_percent REAL NOT NULL,
        volume INTEGER NOT NULL,
        rsi_14 REAL,
        sma_50 REAL,
        sma_200 REAL,
        volatility_30d REAL,
        beta REAL,
        sector TEXT,
        is_followed INTEGER DEFAULT 0,
        last_updated DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS news (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticker TEXT NOT NULL,
        title TEXT NOT NULL,
        url TEXT,
        source TEXT,
        published_at DATETIME,
        sentiment_score REAL,
        sentiment_label TEXT,
        FOREIGN KEY(ticker) REFERENCES stocks(ticker)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ai_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticker TEXT,
        report_type TEXT NOT NULL,
        quantitative_score INTEGER,
        recommendation TEXT,
        content TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS portfolio (
        ticker TEXT PRIMARY KEY,
        shares REAL NOT NULL,
        average_purchase_price REAL NOT NULL,
        last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(ticker) REFERENCES stocks(ticker)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chat_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("SELECT COUNT(*) FROM settings")
    if cursor.fetchone()[0] == 0:
        defaults = [
            ('initial_balance', '10000'),
            ('cash_balance', '10000'),
            ('scheduler_daily_time', '07:00'),
            ('scheduler_weekly_day', 'monday'),
            ('llm_provider', 'gemini'),
            ('newsapi_key', ''),
            ('rss_yfinance_enabled', '1'),
            ('rss_feeds_enabled', '1'),
            ('newsapi_enabled', '0'),
            ('default_horizon_months', '6'),
        ]
        cursor.executemany("INSERT INTO settings (key, value) VALUES (?, ?)", defaults)

    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn
