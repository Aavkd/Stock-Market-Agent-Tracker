import json
from typing import Callable
from backend.services.ingestion import fetch_stock_data, fetch_news_for_ticker
from backend.agents.analyst import AnalystAgent
from backend.agents.predictor import PredictorAgent
from backend.agents.critic import CriticAgent
from backend.agents.base import call_llm

class OrchestratorAgent:
    def run(self, ticker: str, job_id: str, progress_callback: Callable, conn) -> int:
        progress_callback(1, "Analyst Agent: Fetching historical quotes from yfinance & news RSS...", 20)
        fetch_stock_data(ticker, conn)
        fetch_news_for_ticker(ticker, conn)
        
        progress_callback(2, "Predictor Agent: Generating fundamental & technical analysis parameters...", 45)
        analyst = AnalystAgent()
        analyst_data = analyst.run(ticker, conn)
        
        progress_callback(3, "Critic Agent: Auditing hypothesis & testing risk vectors...", 60)
        predictor = PredictorAgent()
        predictor_data = predictor.run(analyst_data, conn)
        
        progress_callback(3, "Critic Agent: Auditing hypothesis & testing risk vectors...", 75)
        critic = CriticAgent()
        critic_data = critic.run(predictor_data, analyst_data, conn)
        
        progress_callback(4, "Orchestrator: Consolidating final report and computing risk score...", 90)
        
        prompt_5 = f"""Role: Investment Committee Chair
Task: Synthesize fundamental, technical, and risk reports for {ticker} to produce a final recommendation.
Data:
- Fundamental Summary: {predictor_data.get('fundamental_analysis', '')}
- Technical Summary: {predictor_data.get('technical_analysis', '')}
- Risk Summary: {critic_data.get('risk_analysis', '')}
- Quantitative Score: {critic_data.get('revised_confidence', 50)}/100
Instructions: 
Synthesize these parameters. Output a JSON object containing:
1. Recommendation: BUY, HOLD, SELL, or AVOID.
2. AI Score (0-100).
3. Target holding period.
4. Top 3 pillars of the investment thesis.
5. Top 2 risks to monitor.

Use EXACTLY this structure for your JSON output:
{{
  "fundamental_analysis": "string (markdown)",
  "technical_analysis": "string (markdown)",
  "risk_analysis": "string (markdown)",
  "thesis": "string (markdown)",
  "critique": "string (markdown)",
  "recommendation": "BUY|HOLD|SELL|AVOID",
  "score": 0,
  "horizon": "string (e.g. '6 Months')",
  "pillars": ["string", "string", "string"],
  "risks": ["string", "string"],
  "news_summary": "string"
}}
"""
        final_str = call_llm(prompt_5, conn, expect_json=True)
        final_report = {}
        try:
            final_report = json.loads(final_str)
        except json.JSONDecodeError:
            pass
            
        for key in ["fundamental_analysis", "technical_analysis", "risk_analysis", "thesis", "critique", "news_summary"]:
            if not final_report.get(key):
                if key == "fundamental_analysis": final_report[key] = predictor_data.get("fundamental_analysis", "")
                if key == "technical_analysis": final_report[key] = predictor_data.get("technical_analysis", "")
                if key == "risk_analysis": final_report[key] = critic_data.get("risk_analysis", "")
                if key == "thesis": final_report[key] = predictor_data.get("thesis", "")
                if key == "critique": final_report[key] = critic_data.get("critique", "")
                if key == "news_summary": final_report[key] = analyst_data.get("news_summary", "")
        
        if not final_report.get("recommendation"):
            final_report["recommendation"] = predictor_data.get("recommendation", "HOLD")
            
        if "score" not in final_report:
            final_report["score"] = critic_data.get("revised_confidence", 50)
            
        if "horizon" not in final_report:
            final_report["horizon"] = "6 Months"
            
        if "pillars" not in final_report:
            final_report["pillars"] = []
            
        if "risks" not in final_report:
            final_report["risks"] = critic_data.get("risks", [])

        cur = conn.cursor()
        cur.execute('''
            INSERT INTO ai_reports (ticker, report_type, quantitative_score, recommendation, content)
            VALUES (?, ?, ?, ?, ?)
        ''', (ticker, "STOCK_SPECIFIC", final_report["score"], final_report["recommendation"], json.dumps(final_report)))
        report_id = cur.lastrowid
        conn.commit()
        
        progress_callback(5, "Analysis complete.", 100, report_id=report_id)
        return report_id
