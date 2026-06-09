from apscheduler.schedulers.background import BackgroundScheduler
from database import get_db
from services.ingestion import fetch_stock_data, fetch_news_for_ticker
import logging

logger = logging.getLogger(__name__)

_scheduler = BackgroundScheduler(timezone="Europe/Paris")

def start_scheduler():
    _scheduler.add_job(daily_refresh, "cron", hour=7, minute=0, id="daily_refresh", replace_existing=True)
    _scheduler.add_job(weekly_macro, "cron", day_of_week="mon", hour=8, minute=0, id="weekly_macro", replace_existing=True)
    _scheduler.start()
    logger.info("Scheduler started.")

def daily_refresh():
    """Query all is_followed=1 stocks. For each: fetch_stock_data + fetch_news_for_ticker."""
    logger.info("Running daily_refresh job...")
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT ticker FROM stocks WHERE is_followed = 1")
        rows = cur.fetchall()
        for row in rows:
            ticker = row["ticker"]
            logger.info(f"Fetching data and news for {ticker}...")
            try:
                fetch_stock_data(ticker, conn)
                fetch_news_for_ticker(ticker, conn)
            except Exception as e:
                logger.error(f"Error updating {ticker}: {e}")
    finally:
        conn.close()
    logger.info("Finished daily_refresh job.")

def weekly_macro():
    """Trigger orchestrator with ticker=None, report_type=WEEKLY_MACRO."""
    logger.info("Running weekly_macro job...")
    # This will be fully implemented in Phase 4.
    # Currently just a stub.
    pass
