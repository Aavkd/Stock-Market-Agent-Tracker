import json
from backend.agents.base import call_llm

class CriticAgent:
    def run(self, predictor_data: dict, analyst_data: dict, conn) -> dict:
        ticker = analyst_data.get("ticker")
        
        # 1. Calls Prompt 4 (Risk Analysis)
        prompt_4 = f"""Role: Chief Risk Officer
Task: Conduct a risk assessment for {ticker}.
Data: Volatility: {analyst_data.get('volatility')}, Beta: N/A, Recent News Sentiment: {analyst_data.get('news_summary')}.
Instructions: Assess downside potential, structural sector changes, regulatory headwinds, and macro exposure. Provide a clear list of potential downside triggers."""
        risk_analysis = call_llm(prompt_4, conn)
        
        # 2. Calls the Critic Agent prompt
        prompt_critic = f"""You are a Critic Agent (Devil's Advocate).
You are presented with a proposed investment thesis:
{predictor_data.get('thesis')}

Your task:
Systematically challenge this thesis. 
- Highlight sector headwinds, liquidity constraints, macro vulnerabilities, and valuation risks.
- Look at the volatility ({analyst_data.get('volatility')}) and news sentiment to find flaws in the predictor's arguments.
- Provide a revised confidence score and risk warning.
Be critical, precise, and objective.
Return JSON with keys: "critique" (string), "revised_confidence" (int), "risks" (list of strings)."""
        response_str = call_llm(prompt_critic, conn, expect_json=True)
        
        critique = ""
        revised_confidence = 50
        risks = []
        try:
            data = json.loads(response_str)
            critique = data.get("critique", response_str)
            revised_confidence = data.get("revised_confidence", 50)
            risks = data.get("risks", [])
        except json.JSONDecodeError:
            critique = response_str
            
        return {
            "risk_analysis": risk_analysis,
            "critique": critique,
            "revised_confidence": revised_confidence,
            "risks": risks
        }
