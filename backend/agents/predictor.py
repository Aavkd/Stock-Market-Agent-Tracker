from backend.agents.base import call_llm

class PredictorAgent:
    def run(self, analyst_data: dict, conn) -> dict:
        ticker = analyst_data.get("ticker")
        
        # 1. Calls Prompt 1 (Fundamental Analysis)
        prompt_1 = f"""Role: Senior Equity Research Analyst
Task: Perform a fundamental analysis for the company: {ticker} (Ticker: {ticker}).
Data: Market Cap: N/A, P/E: {analyst_data.get('pe')}, Debt/Equity: {analyst_data.get('de')}, Operating Margin: {analyst_data.get('pm')}, FCF: N/A.
Instructions: Evaluate financial health, balance sheet strength, valuation relative to historical averages, and sector trends. Detail key strengths and vulnerabilities in markdown."""
        fundamental_analysis = call_llm(prompt_1, conn)
        
        # 2. Calls Prompt 2 (Technical Analysis)
        prompt_2 = f"""Role: Quantitative Market Strategist
Task: Analyze technical indicators for {ticker}.
Data: Price: N/A, 50 SMA: N/A, 200 SMA: N/A, RSI: {analyst_data.get('rsi')}, Volatility: {analyst_data.get('volatility')}.
Note: Price vs SMAs -> {analyst_data.get('price_rel_sma')}
Instructions: Identify trend strength (bullish/bearish crossover), key support and resistance zones, and short-term price momentum. State if the asset is overbought or oversold."""
        technical_analysis = call_llm(prompt_2, conn)
        
        # 3. Calls the Predictor Agent prompt
        prompt_3 = f"""You are a Bullish/Bearish Predictor Agent. 
Data Provided:
- Ticker: {ticker}
- Technicals: RSI={analyst_data.get('rsi')}, Volatility={analyst_data.get('volatility')}, Price relative to SMA50/SMA200={analyst_data.get('price_rel_sma')}
- Fundamentals: P/E={analyst_data.get('pe')}, Debt/Equity={analyst_data.get('de')}, Profit Margin={analyst_data.get('pm')}
- Recent News Sentiment: {analyst_data.get('news_summary')}

Task:
Formulate an investment thesis. Argue for a recommendation (BUY, HOLD, SELL, AVOID) and set a target horizon (e.g., 3 months, 1 year). Detail 3 strong pillars supporting your hypothesis."""
        thesis = call_llm(prompt_3, conn)
        
        recommendation = "HOLD"
        for rec in ["BUY", "HOLD", "SELL", "AVOID"]:
            if rec in thesis.upper():
                recommendation = rec
                break
                
        return {
            "fundamental_analysis": fundamental_analysis,
            "technical_analysis": technical_analysis,
            "thesis": thesis,
            "recommendation": recommendation
        }
