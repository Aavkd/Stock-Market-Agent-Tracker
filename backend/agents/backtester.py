import yfinance as yf
from backend.agents.orchestrator import OrchestratorAgent
import datetime

class BacktesterAgent:
    def run(self, ticker: str, baseline_date: str, conn) -> dict:
        ticker_obj = yf.Ticker(ticker)
        
        # 1. Fetch history up to (baseline_date - 1 day) via yfinance.
        hist = ticker_obj.history(end=baseline_date)
        price_at_baseline = hist['Close'].iloc[-1] if not hist.empty else 0.0
        
        def noop(stage, label, progress, report_id=None):
            pass
            
        orch = OrchestratorAgent()
        report_id = orch.run(ticker, "backtester", noop, conn)
        
        baseline_dt = datetime.datetime.strptime(baseline_date, "%Y-%m-%d")
        future_dt = baseline_dt + datetime.timedelta(days=30)
        future_date = future_dt.strftime("%Y-%m-%d")
        
        future_hist = ticker_obj.history(start=baseline_date, end=future_date)
        price_30d_later = future_hist['Close'].iloc[-1] if not future_hist.empty else price_at_baseline
        
        actual_30d_change_pct = 0.0
        if price_at_baseline > 0:
            actual_30d_change_pct = ((price_30d_later - price_at_baseline) / price_at_baseline) * 100
            
        cur = conn.cursor()
        cur.execute("SELECT recommendation, content FROM ai_reports WHERE id = ?", (report_id,))
        row = cur.fetchone()
        
        predicted_action = "HOLD"
        report_content = "{}"
        if row:
            predicted_action = row[0] if type(row) is tuple else row["recommendation"]
            report_content = row[1] if type(row) is tuple else row["content"]
            
        if (predicted_action == "BUY" and actual_30d_change_pct > 0) or (predicted_action in ["SELL", "AVOID"] and actual_30d_change_pct < 0):
            accuracy_note = "Correct"
        else:
            accuracy_note = "Incorrect"
            
        return {
            "ticker": ticker,
            "baseline_date": baseline_date,
            "predicted_action": predicted_action,
            "actual_30d_change_pct": actual_30d_change_pct,
            "accuracy_note": accuracy_note,
            "report_content": report_content
        }
