# Agent Build Roadmap — BOURSE & IA
## Companion to TECHNICAL_SPECIFICATION.md

Both documents together are sufficient to build the full application. This roadmap provides implementation-level detail: file structure, exact API contracts, data flow, component specs, and build order.

---

## Resolved Decisions (supplement to spec)

| Topic | Decision |
|-------|----------|
| News sources | yfinance RSS + NewsAPI.org + feedparser RSS — all 3 toggleable in Settings. Web scraping = V2. |
| Sentiment analysis | FinBERT via HuggingFace (`ProsusAI/finbert`), local inference, no API cost |
| Real-time queue | SSE via `sse-starlette` on FastAPI |
| Frontend state | Zustand |
| i18n | UI labels only (EN/FR); AI-generated content stays in LLM response language |

---

## Directory Structure

```
BOURSE/
├── docker-compose.yml
├── .env
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── routers/
│   │   ├── stocks.py
│   │   ├── analysis.py
│   │   ├── portfolio.py
│   │   ├── news.py
│   │   ├── chat.py
│   │   ├── discover.py
│   │   └── settings.py
│   ├── agents/
│   │   ├── base.py
│   │   ├── orchestrator.py
│   │   ├── analyst.py
│   │   ├── predictor.py
│   │   ├── critic.py
│   │   └── backtester.py
│   ├── services/
│   │   ├── ingestion.py
│   │   ├── sentiment.py
│   │   ├── indicators.py
│   │   └── scheduler.py
│   └── tools/
│       └── chat_tools.py
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── vite.config.js
    ├── index.html
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── index.css
        ├── i18n.js
        ├── store/
        │   └── index.js
        ├── api/
        │   └── client.js
        ├── components/
        │   ├── NavRail.jsx
        │   ├── Wave.jsx
        │   ├── StockCard.jsx
        │   ├── ConfidenceBadge.jsx
        │   ├── RadialGauge.jsx
        │   ├── SentimentBadge.jsx
        │   └── Toast.jsx
        └── pages/
            ├── Home.jsx
            ├── Discover.jsx
            ├── Portfolio.jsx
            ├── Analysis.jsx
            ├── Chat.jsx
            └── Settings.jsx
```

---

## ~~Phase 0 — Project Scaffolding~~ (Completed)

### 0.1 Root `.env`
```
GEMINI_API_KEY=
OPENAI_API_KEY=
NEWSAPI_KEY=
DATABASE_PATH=/app/database.db
```

### 0.2 `docker-compose.yml`
Use the file specified verbatim in §7 of TECHNICAL_SPECIFICATION.md.

### 0.3 `backend/requirements.txt`
```
fastapi==0.111.0
uvicorn[standard]==0.29.0
apscheduler==3.10.4
yfinance==0.2.40
pandas==2.2.2
numpy==1.26.4
requests==2.31.0
feedparser==6.0.11
transformers==4.40.0
torch==2.3.0
scipy==1.13.0
httpx==0.27.0
python-dotenv==1.0.1
openai==1.30.0
google-generativeai==0.7.0
sse-starlette==2.1.0
```

### 0.4 `frontend/package.json` dependencies
```json
{
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.23.1",
    "zustand": "^4.5.2",
    "axios": "^1.7.2"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^4.3.0",
    "vite": "^5.2.12"
  }
}
```

### 0.5 `frontend/vite.config.js`
```js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
export default defineConfig({
  plugins: [react()],
  server: { host: true, port: 5173 }
})
```

### 0.6 `frontend/index.html`
Standard Vite HTML. Add in `<head>`:
```html
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
<title>Bourse IA</title>
```

---

## ~~Phase 1 — Backend Foundation~~ (Completed)

### 1.1 `backend/database.py`

Implement:
- `init_db()` — creates all 6 tables from §2 of the spec if they do not exist. On first run, seeds the `settings` table with these defaults:

| key | value |
|-----|-------|
| `initial_balance` | `10000` |
| `cash_balance` | `10000` |
| `scheduler_daily_time` | `07:00` |
| `scheduler_weekly_day` | `monday` |
| `llm_provider` | `gemini` |
| `newsapi_key` | `` |
| `rss_yfinance_enabled` | `1` |
| `rss_feeds_enabled` | `1` |
| `newsapi_enabled` | `0` |
| `default_horizon_months` | `6` |

- `get_db()` — returns `sqlite3.Connection` with `row_factory = sqlite3.Row` and `check_same_thread=False`.

### 1.2 `backend/models.py`

Define these Pydantic v2 models:

```python
class StockBase(BaseModel):
    ticker: str
    name: str
    current_price: float
    change_percent: float
    volume: int
    rsi_14: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    volatility_30d: Optional[float] = None
    beta: Optional[float] = None
    sector: Optional[str] = None
    is_followed: int = 0

class NewsItem(BaseModel):
    id: int
    ticker: Optional[str]
    title: str
    url: Optional[str] = None
    source: Optional[str] = None
    published_at: Optional[str] = None
    sentiment_score: Optional[float] = None
    sentiment_label: Optional[str] = None

class AIReport(BaseModel):
    id: int
    ticker: Optional[str]
    report_type: str
    quantitative_score: Optional[int] = None
    recommendation: Optional[str] = None
    content: str   # JSON string — see §4 for structure
    created_at: str

class PortfolioPosition(BaseModel):
    ticker: str
    shares: float
    average_purchase_price: float
    last_updated: str

class PortfolioSummary(BaseModel):
    cash: float
    total_value: float
    pnl_percent: float
    positions: List[dict]   # PortfolioPosition + current_price, total_position_value

class ChatMessage(BaseModel):
    id: Optional[int] = None
    session_id: str
    role: str   # 'user' or 'assistant'
    content: str
    timestamp: Optional[str] = None

class AnalysisRequest(BaseModel):
    ticker: str

class TransactionRequest(BaseModel):
    ticker: str
    action: str   # 'BUY' or 'SELL'
    shares: float
    price: float

class SettingsUpdate(BaseModel):
    key: str
    value: str
```

### 1.3 `backend/main.py`

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import init_db
from routers import stocks, analysis, portfolio, news, chat, discover, settings as settings_router
from services.scheduler import start_scheduler

app = FastAPI(title="Bourse IA API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    init_db()
    start_scheduler()

app.include_router(stocks.router, prefix="/stocks", tags=["stocks"])
app.include_router(analysis.router, prefix="/analysis", tags=["analysis"])
app.include_router(portfolio.router, prefix="/portfolio", tags=["portfolio"])
app.include_router(news.router, prefix="/news", tags=["news"])
app.include_router(chat.router, prefix="/chat", tags=["chat"])
app.include_router(discover.router, prefix="/discover", tags=["discover"])
app.include_router(settings_router.router, prefix="/settings", tags=["settings"])

@app.get("/health")
def health():
    return {"status": "ok"}
```

---

## ~~Phase 2 — REST API Endpoints~~ (Completed)

All endpoints return JSON. On error return `{"detail": "<message>"}` with the appropriate HTTP status code.

### 2.1 `/stocks` — `routers/stocks.py`

| Method | Path | Body | Response |
|--------|------|------|----------|
| GET | `/stocks` | — | `StockBase[]` |
| GET | `/stocks/followed` | — | `StockBase[]` (is_followed=1) |
| GET | `/stocks/{ticker}` | — | `StockBase` or 404 |
| POST | `/stocks` | `{"ticker": str}` | `StockBase` — triggers `fetch_stock_data` |
| DELETE | `/stocks/{ticker}` | — | `{"ok": true}` |
| PATCH | `/stocks/{ticker}/follow` | — | `{"ok": true}` — sets is_followed=1 |
| PATCH | `/stocks/{ticker}/unfollow` | — | `{"ok": true}` — sets is_followed=0 |

### 2.2 `/analysis` — `routers/analysis.py`

| Method | Path | Body | Response |
|--------|------|------|----------|
| POST | `/analysis/run` | `AnalysisRequest` | `{"job_id": "<uuid>"}` |
| GET | `/analysis/stream/{job_id}` | — | SSE stream (see event format below) |
| GET | `/analysis/{ticker}/latest` | — | `AIReport` or 404 |
| GET | `/analysis/{ticker}/history` | — | `AIReport[]` |
| POST | `/analysis/backtest` | `{"ticker": str, "baseline_date": "YYYY-MM-DD"}` | Backtest result JSON |

**SSE Event Format** for `/analysis/stream/{job_id}`:

Each event is sent as `data: <json>\n\n`. The JSON payload:
```json
{
  "job_id": "string",
  "stage": 1,
  "label": "Analyst Agent: Fetching historical quotes from yfinance & news RSS...",
  "progress": 20,
  "status": "running"
}
```

Five events are emitted per job in sequence:

| stage | progress | label | status |
|-------|----------|-------|--------|
| 1 | 20 | "Analyst Agent: Fetching historical quotes from yfinance & news RSS..." | running |
| 2 | 45 | "Predictor Agent: Generating fundamental & technical analysis parameters..." | running |
| 3 | 70 | "Critic Agent: Auditing hypothesis & testing risk vectors..." | running |
| 4 | 90 | "Orchestrator: Consolidating final report and computing risk score..." | running |
| 5 | 100 | "Analysis complete." | complete |

The final event adds `"report_id": <int>` to the payload.

**Job state storage** — define module-level in `routers/analysis.py`:
```python
JOBS: dict[str, dict] = {}
# structure: { job_id: { "status": str, "stage": int, "progress": int, "label": str, "report_id": int|None } }
```

On `POST /analysis/run`:
1. Generate `job_id = str(uuid.uuid4())`.
2. Insert initial state into `JOBS`.
3. Launch `OrchestratorAgent.run(ticker, job_id, progress_callback)` in a `threading.Thread(daemon=True)`.
4. Return `{"job_id": job_id}` immediately.

The `progress_callback(stage, label, progress)` updates `JOBS[job_id]`.

The SSE endpoint polls `JOBS[job_id]` every 500ms, yielding the current state until `status == "complete"` or `"error"`.

### 2.3 `/portfolio` — `routers/portfolio.py`

| Method | Path | Body | Response |
|--------|------|------|----------|
| GET | `/portfolio` | — | `PortfolioPosition[]` |
| GET | `/portfolio/summary` | — | `PortfolioSummary` |
| POST | `/portfolio/transaction` | `TransactionRequest` | `{"ok": true, "message": str}` or 400 |

For `GET /portfolio/summary`:
- `total_value` = `cash_balance` + Σ(shares × current_price) for each position
- `pnl_percent` = ((total_value − initial_balance) / initial_balance) × 100
- `positions` array includes each position enriched with `current_price` (from stocks table) and `total_position_value`.

### 2.4 `/news` — `routers/news.py`

| Method | Path | Response |
|--------|------|----------|
| GET | `/news` | Latest 50 news items across all tickers, sorted by published_at DESC |
| GET | `/news/{ticker}` | News items for that ticker |

### 2.5 `/discover` — `routers/discover.py`

| Method | Path | Response |
|--------|------|----------|
| GET | `/discover/gainers` | Top 10 by change_percent DESC |
| GET | `/discover/losers` | Top 10 by change_percent ASC |
| GET | `/discover/recommendations` | Stocks with latest report recommendation=BUY, joined with report, sorted by quantitative_score DESC |
| GET | `/discover/macro-news` | News rows where ticker IS NULL, sorted DESC |

### 2.6 `/chat` — `routers/chat.py`

| Method | Path | Body | Response |
|--------|------|------|----------|
| POST | `/chat` | `{"session_id": str, "content": str}` | `{"role": "assistant", "content": str, "tool_called": str\|null}` |
| GET | `/chat/{session_id}` | — | `ChatMessage[]` |
| DELETE | `/chat/{session_id}` | — | `{"ok": true}` |

### 2.7 `/settings` — `routers/settings.py`

| Method | Path | Body | Response |
|--------|------|------|----------|
| GET | `/settings` | — | `{key: value, ...}` flat dict |
| PUT | `/settings` | `SettingsUpdate` | `{"ok": true}` |
| PUT | `/settings/bulk` | `{key: value, ...}` | `{"ok": true}` |

---

## ~~Phase 3 — Data Ingestion Services~~ (Completed)

### 3.1 `backend/services/indicators.py`

All functions take a `pandas.Series` of daily closing prices (float, chronological order).

```python
def compute_rsi(close: pd.Series, period: int = 14) -> float | None:
    """
    Wilder RSI. Returns the most recent value rounded to 2 decimals.
    Returns None if len(close) < period + 1.
    Algorithm:
      1. Compute daily differences: delta = close.diff()
      2. Separate gains (delta.clip(lower=0)) and losses (-delta.clip(upper=0))
      3. Use exponential weighted mean with alpha=1/period (min_periods=period)
      4. RS = avg_gain / avg_loss; RSI = 100 - (100 / (1 + RS))
    """

def compute_sma(close: pd.Series, period: int) -> float | None:
    """Returns the most recent SMA or None if insufficient data."""

def compute_volatility_30d(close: pd.Series) -> float | None:
    """
    Annualized historical volatility.
    1. Take last 31 closes (to get 30 log-return values)
    2. log_returns = np.log(close / close.shift(1)).dropna()
    3. Return log_returns.std() * sqrt(252), rounded to 4 decimals
    """
```

### 3.2 `backend/services/sentiment.py`

```python
from transformers import pipeline
from typing import Tuple

_finbert = None

def _get_finbert():
    global _finbert
    if _finbert is None:
        _finbert = pipeline(
            "sentiment-analysis",
            model="ProsusAI/finbert",
            truncation=True,
            max_length=512,
        )
    return _finbert

def score_text(text: str) -> Tuple[float, str]:
    """
    Returns (score, label).
    FinBERT outputs: {'label': 'positive'|'negative'|'neutral', 'score': float (0-1 confidence)}
    Mapping:
      positive -> label=BULLISH,  score=+confidence
      negative -> label=BEARISH,  score=-confidence
      neutral  -> label=NEUTRAL,  score=0.0
    """
    result = _get_finbert()(text[:512])[0]
    label_map = {"positive": ("BULLISH", 1), "negative": ("BEARISH", -1), "neutral": ("NEUTRAL", 0)}
    label, direction = label_map[result["label"]]
    score = round(result["score"] * direction, 4)
    return score, label
```

### 3.3 `backend/services/ingestion.py`

#### `fetch_stock_data(ticker: str, conn) -> dict`

1. Call `yf.Ticker(ticker)`.
2. Get `info = ticker_obj.info`. Extract:
   - `name` = `info.get("longName", ticker)`
   - `current_price` = `info.get("currentPrice") or info.get("regularMarketPrice", 0)`
   - `change_percent` = `info.get("regularMarketChangePercent", 0)`
   - `volume` = `info.get("regularMarketVolume", 0)`
   - `beta` = `info.get("beta")`
   - `sector` = `info.get("sector")`
3. Get `hist = ticker_obj.history(period="1y")`. Use `hist["Close"]` series.
4. Compute `rsi_14`, `sma_50`, `sma_200`, `volatility_30d` using `indicators.py` functions.
5. Upsert into `stocks` table (INSERT OR REPLACE).
6. Return the data dict.

#### `fetch_news_for_ticker(ticker: str, conn) -> int`

Returns the count of new articles inserted.

Collect articles from enabled sources (check `settings` table for toggle values):

**Source 1 — yfinance RSS** (if `rss_yfinance_enabled=1`):
```python
articles = yf.Ticker(ticker).news   # list of dicts
# keys: title, link, publisher, providerPublishTime (unix timestamp)
```

**Source 2 — NewsAPI** (if `newsapi_enabled=1` and `newsapi_key` is not empty):
```
GET https://newsapi.org/v2/everything
  ?q={ticker}
  &apiKey={newsapi_key}
  &sortBy=publishedAt
  &pageSize=10
  &language=en
```
Parse `response["articles"]`. Keys: `title`, `url`, `source.name`, `publishedAt`.

**Source 3 — RSS feeds** (if `rss_feeds_enabled=1`):
```python
FEEDS = [
    "https://feeds.reuters.com/reuters/businessNews",
    f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US",
    "https://www.lesechos.fr/rss/rss_finance.xml",
]
# Use feedparser.parse(url). Filter entries where ticker appears in entry.title.
# Keys: entry.title, entry.link, entry.published, feed.feed.title (source name)
```

For each collected article:
- Skip if the URL already exists in the `news` table.
- Call `score_text(title)` → `sentiment_score`, `sentiment_label`.
- Insert into `news` table.

### 3.4 `backend/services/scheduler.py`

```python
from apscheduler.schedulers.background import BackgroundScheduler

_scheduler = BackgroundScheduler(timezone="Europe/Paris")

def start_scheduler():
    _scheduler.add_job(daily_refresh, "cron", hour=7, minute=0, id="daily_refresh", replace_existing=True)
    _scheduler.add_job(weekly_macro, "cron", day_of_week="mon", hour=8, minute=0, id="weekly_macro", replace_existing=True)
    _scheduler.start()

def daily_refresh():
    """Query all is_followed=1 stocks. For each: fetch_stock_data + fetch_news_for_ticker."""

def weekly_macro():
    """Trigger orchestrator with ticker=None, report_type=WEEKLY_MACRO."""
```

---

## ~~Phase 4 — Multi-Agent Pipeline~~ (Completed)

### 4.1 `backend/agents/base.py`

```python
def get_settings(conn) -> dict:
    """Returns all settings as a flat dict."""

def call_llm(prompt: str, conn, expect_json: bool = False) -> str:
    """
    Reads llm_provider from settings.
    If 'gemini': use google.generativeai.GenerativeModel("gemini-1.5-flash").generate_content(prompt)
    If 'openai': use openai.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}])
    If expect_json=True: prepend "Return ONLY valid JSON, no markdown fences.\n" to prompt.
      After receiving response, strip any ```json / ``` wrappers before returning.
    """
```

### 4.2 `backend/agents/analyst.py`

```python
class AnalystAgent:
    def run(self, ticker: str, conn) -> dict:
        """
        1. Reads latest stock data from stocks table for ticker.
        2. Reads latest 10 news items for ticker from news table.
        3. Fetches pe (trailingPE), de (debtToEquity), pm (profitMargins) from yf.Ticker(ticker).info
        4. Formats news into a clean summary string.
        5. Calls call_llm with the Analyst Agent prompt from §3 of spec, injected with data.
        6. Returns dict:
           { ticker, rsi, volatility, price_rel_sma (price vs sma50 and sma200),
             pe, de, pm, news_summary, fundamental_raw, technical_raw }
        """
```

The Analyst Agent prompt (from §3 of spec) is called with `expect_json=True`. The returned JSON must be validated and returned as a dict. If LLM returns malformed JSON, fall back to the raw data dict without LLM formatting.

### 4.3 `backend/agents/predictor.py`

```python
class PredictorAgent:
    def run(self, analyst_data: dict, conn) -> dict:
        """
        1. Calls Prompt 1 (Fundamental Analysis) from §4 of spec — inject analyst_data values.
        2. Calls Prompt 2 (Technical Analysis) from §4 of spec — inject analyst_data values.
        3. Calls the Predictor Agent prompt from §3 of spec — inject analyst_data + outputs of steps 1 and 2.
        4. Returns dict:
           { fundamental_analysis: str, technical_analysis: str, thesis: str, recommendation: str }
        """
```

### 4.4 `backend/agents/critic.py`

```python
class CriticAgent:
    def run(self, predictor_data: dict, analyst_data: dict, conn) -> dict:
        """
        1. Calls Prompt 4 (Risk Analysis) from §4 of spec — inject analyst_data.
        2. Calls the Critic Agent prompt from §3 of spec — inject predictor_data.thesis.
        3. Returns dict:
           { risk_analysis: str, critique: str, revised_confidence: int, risks: [str] }
        """
```

### 4.5 `backend/agents/orchestrator.py`

```python
from typing import Callable

class OrchestratorAgent:
    def run(self, ticker: str, job_id: str, progress_callback: Callable, conn) -> int:
        """
        Full pipeline. Returns the inserted ai_reports.id.

        Step 1 (progress 20): fetch_stock_data + fetch_news_for_ticker
        Step 2 (progress 45): AnalystAgent.run(ticker, conn)
        Step 3a (progress 60): PredictorAgent.run(analyst_data, conn)
        Step 3b (progress 75): CriticAgent.run(predictor_data, analyst_data, conn)
        Step 4 (progress 90): Prompt 3 (Asset comparison) is optional — skip if no comparison ticker.
                              Call Prompt 5 (Final Decision Synthesis) from §4 of spec.
                              Parse JSON response into final_report dict.
        Step 5 (progress 100): Insert into ai_reports table. Return report id.
        """
```

**Prompt 5 injection** (Final Decision Synthesis):
```python
prompt = PROMPT_5_TEMPLATE.format(
    ticker=ticker,
    fundamental_analysis=predictor_data["fundamental_analysis"],
    technical_analysis=predictor_data["technical_analysis"],
    risk_analysis=critic_data["risk_analysis"],
    quant_score=critic_data["revised_confidence"],
)
```

**`content` JSON stored in `ai_reports.content`** must have this structure:
```json
{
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
}
```

### 4.6 `backend/agents/backtester.py`

```python
class BacktesterAgent:
    def run(self, ticker: str, baseline_date: str, conn) -> dict:
        """
        baseline_date format: "YYYY-MM-DD"

        1. Fetch history up to (baseline_date - 1 day) via yf.Ticker(ticker).history(end=baseline_date)
        2. Compute indicators from that masked history.
        3. Run OrchestratorAgent with a no-op progress_callback. Use masked data only.
        4. Fetch real price 30 days after baseline_date via yfinance.
        5. Compute:
           - predicted_action: recommendation from generated report
           - actual_30d_change_pct: ((price_30d_later - price_at_baseline) / price_at_baseline) * 100
           - accuracy_note: qualitative match (e.g. BUY + positive return = "Correct")
        6. Return dict:
           { ticker, baseline_date, predicted_action, actual_30d_change_pct,
             accuracy_note, report_content }
        """
```

---

## ~~Phase 5 — Chat Module~~ (Completed)

### 5.1 `backend/tools/chat_tools.py`

Implement exactly as specified in §5 of the spec:

```python
def add_to_watchlist(ticker: str, conn) -> str:
    # UPDATE stocks SET is_followed=1 WHERE ticker=?
    # Return: "Ticker {ticker} was added to your watchlist."

def remove_from_watchlist(ticker: str, conn) -> str:
    # UPDATE stocks SET is_followed=0 WHERE ticker=?
    # Return: "Ticker {ticker} was removed from your watchlist."

def execute_portfolio_transaction(ticker: str, action: str, shares: float, price: float, conn) -> str:
    """
    BUY:
      - Check cash_balance >= shares * price. If not: return error string.
      - If ticker in portfolio: new_avg = (old_shares * old_avg + shares * price) / (old_shares + shares)
        UPDATE portfolio SET shares=old+new, average_purchase_price=new_avg
      - Else: INSERT INTO portfolio
      - UPDATE settings SET value=str(cash_balance - shares*price) WHERE key='cash_balance'

    SELL:
      - Check owned shares >= shares. If not: return error string.
      - If remaining = 0: DELETE FROM portfolio WHERE ticker=?
      - Else: UPDATE portfolio SET shares=remaining
      - UPDATE settings SET value=str(cash_balance + shares*price) WHERE key='cash_balance'

    Return: "Executed: {action} {shares} shares of {ticker} at {price}."
    """
```

### 5.2 Chat Endpoint Logic — `routers/chat.py`

`POST /chat` execution flow:

1. Save user message to `chat_messages`.
2. Fetch last 20 messages for `session_id` from `chat_messages`.
3. Fetch portfolio summary + watchlist from DB for context injection.
4. Build system prompt (from §5 of spec), append current portfolio context as a JSON block.
5. Call LLM with function-calling tool definitions (see below).
6. If LLM response contains a tool call:
   a. Execute the corresponding function from `chat_tools.py`.
   b. Append tool result to messages.
   c. Re-call LLM to get the final natural language response.
7. Save assistant response to `chat_messages`.
8. Return `{"role": "assistant", "content": final_text, "tool_called": tool_name_or_null}`.

**Tool definitions** (OpenAI function-calling format; adapt for Gemini as needed):
```python
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "add_to_watchlist",
            "description": "Add a stock ticker to the user's watchlist",
            "parameters": {
                "type": "object",
                "properties": {"ticker": {"type": "string", "description": "Stock ticker symbol, e.g. AAPL"}},
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remove_from_watchlist",
            "description": "Remove a stock ticker from the user's watchlist",
            "parameters": {
                "type": "object",
                "properties": {"ticker": {"type": "string"}},
                "required": ["ticker"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "execute_portfolio_transaction",
            "description": "Execute a BUY or SELL transaction on the user's fictive portfolio",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "action": {"type": "string", "enum": ["BUY", "SELL"]},
                    "shares": {"type": "number"},
                    "price": {"type": "number"},
                },
                "required": ["ticker", "action", "shares", "price"],
            },
        },
    },
]
```

---

## Phase 6 — Frontend Foundation

### 6.1 `frontend/src/index.css`

```css
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

body {
  background: #07060e;
  color: rgba(255,255,255,0.94);
  font-family: 'Space Grotesk', sans-serif;
  min-height: 100vh;
}

.kf {
  --kf-ink:      rgba(255, 255, 255, 0.94);
  --kf-ink-2:    rgba(232, 234, 248, 0.62);
  --kf-ink-3:    rgba(220, 224, 245, 0.40);
  --kf-line:     rgba(255, 255, 255, 0.10);
  --kf-line-2:   rgba(255, 255, 255, 0.16);
  --kf-glass:    rgba(255, 255, 255, 0.055);
  --kf-glass-2:  rgba(255, 255, 255, 0.085);
  --kf-glass-hi: rgba(255, 255, 255, 0.14);
  --kf-base:     #07060e;
  --kf-mono:     'JetBrains Mono', ui-monospace, monospace;
}

.glass-card {
  background: var(--kf-glass);
  border: 1px solid var(--kf-line);
  border-radius: 16px;
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

.mono { font-family: var(--kf-mono); }

/* Aurora blobs — 5 elements with class .aurora-blob */
.aurora-blob {
  position: fixed;
  border-radius: 50%;
  filter: blur(120px);
  opacity: 0.15;
  pointer-events: none;
  z-index: 0;
  animation: drift linear infinite;
}

@keyframes drift {
  0%   { transform: translate(0, 0) scale(1); }
  33%  { transform: translate(40px, -30px) scale(1.05); }
  66%  { transform: translate(-20px, 20px) scale(0.95); }
  100% { transform: translate(0, 0) scale(1); }
}
```

Aurora blob colors respond to `marketMood`:
- `bullish`: `hsl(150, 80%, 55%)`
- `flat`: `hsl(45, 95%, 60%)`
- `bearish`: `hsl(8, 88%, 62%)`

### 6.2 `frontend/src/i18n.js`

```js
export const translations = {
  EN: {
    nav_home: "Home",
    nav_discover: "Discover",
    nav_portfolio: "Portfolio",
    nav_chat: "Chat",
    nav_settings: "Settings",
    home_hero: "Enter ticker. We'll find the signal.",
    home_placeholder: "AAPL, MC.PA, NVDA...",
    home_analyze: "Analyze",
    home_queue_title: "Active Analysis Queue",
    discover_tab_leaders: "Daily Market Leaders",
    discover_tab_reco: "AI Recommended Opportunities",
    discover_preview: "Preview",
    discover_full_report: "Full Report",
    portfolio_wallet: "Investment Wallet",
    portfolio_total: "Total Value",
    portfolio_cash: "Cash Balance",
    portfolio_pnl: "Unrealized P&L",
    analysis_tab_fundamental: "Fundamental Analysis",
    analysis_tab_technical: "Technical Trends",
    analysis_tab_risk: "Risk Audit",
    analysis_tab_thesis: "Investment Thesis",
    analysis_tab_backtest: "Simulator Feedback",
    chat_placeholder: "Ask about your portfolio...",
    chat_confirm: "Confirm",
    chat_cancel: "Cancel",
    settings_save: "Save Changes",
    settings_saved: "Settings saved.",
    settings_sources: "News Sources",
    settings_ai: "AI Provider",
    settings_portfolio: "Portfolio",
    settings_watchlist: "Quick Add to Watchlist",
    badge_high: "High Confidence",
    badge_medium: "Medium Confidence",
    badge_low: "Low Confidence",
    reco_buy: "BUY",
    reco_hold: "HOLD",
    reco_sell: "SELL",
    reco_avoid: "AVOID",
  },
  FR: {
    nav_home: "Accueil",
    nav_discover: "Découvrir",
    nav_portfolio: "Portefeuille",
    nav_chat: "Chat",
    nav_settings: "Paramètres",
    home_hero: "Entrez un ticker. On trouve le signal.",
    home_placeholder: "AAPL, MC.PA, NVDA...",
    home_analyze: "Analyser",
    home_queue_title: "File d'analyse active",
    discover_tab_leaders: "Meilleurs du jour",
    discover_tab_reco: "Opportunités IA",
    discover_preview: "Aperçu",
    discover_full_report: "Rapport complet",
    portfolio_wallet: "Portefeuille fictif",
    portfolio_total: "Valeur totale",
    portfolio_cash: "Liquidités",
    portfolio_pnl: "P&L non réalisé",
    analysis_tab_fundamental: "Analyse fondamentale",
    analysis_tab_technical: "Tendances techniques",
    analysis_tab_risk: "Audit des risques",
    analysis_tab_thesis: "Thèse d'investissement",
    analysis_tab_backtest: "Simulation historique",
    chat_placeholder: "Interrogez votre portefeuille...",
    chat_confirm: "Confirmer",
    chat_cancel: "Annuler",
    settings_save: "Sauvegarder",
    settings_saved: "Paramètres enregistrés.",
    settings_sources: "Sources d'actualités",
    settings_ai: "Fournisseur IA",
    settings_portfolio: "Portefeuille",
    settings_watchlist: "Ajouter à la liste de suivi",
    badge_high: "Haute confiance",
    badge_medium: "Confiance modérée",
    badge_low: "Faible confiance",
    reco_buy: "ACHETER",
    reco_hold: "CONSERVER",
    reco_sell: "VENDRE",
    reco_avoid: "ÉVITER",
  },
}

export const t = (lang, key) => translations[lang]?.[key] ?? translations["EN"][key] ?? key
```

### 6.3 `frontend/src/store/index.js`

```js
import { create } from "zustand"

export const useStore = create((set, get) => ({
  language: "EN",
  theme: "dark",
  settings: {},

  stocks: [],
  followedStocks: [],
  marketMood: "flat",

  portfolio: { positions: [], cash: 10000, total_value: 10000, pnl_percent: 0 },

  jobs: {},
  // { job_id: { ticker, stage, progress, label, status: "pending"|"running"|"complete"|"error", report_id } }

  chatSessionId: null,
  chatMessages: [],

  setLanguage: (lang) => set({ language: lang }),
  setSettings: (settings) => set({ settings }),
  setStocks: (stocks) => set({ stocks }),
  setFollowedStocks: (followedStocks) => set({ followedStocks }),
  setMarketMood: (marketMood) => set({ marketMood }),
  setPortfolio: (portfolio) => set({ portfolio }),
  setChatSessionId: (id) => set({ chatSessionId: id }),
  setChatMessages: (msgs) => set({ chatMessages: msgs }),
  appendChatMessage: (msg) => set((s) => ({ chatMessages: [...s.chatMessages, msg] })),

  addJob: (job_id, ticker) =>
    set((s) => ({
      jobs: { ...s.jobs, [job_id]: { ticker, stage: 0, progress: 0, label: "Starting...", status: "pending", report_id: null } },
    })),
  updateJob: (job_id, update) =>
    set((s) => ({ jobs: { ...s.jobs, [job_id]: { ...s.jobs[job_id], ...update } } })),
}))
```

### 6.4 `frontend/src/api/client.js`

```js
import axios from "axios"

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000" })

export const stocksApi = {
  getAll: () => api.get("/stocks"),
  getFollowed: () => api.get("/stocks/followed"),
  get: (ticker) => api.get(`/stocks/${ticker}`),
  add: (ticker) => api.post("/stocks", { ticker }),
  remove: (ticker) => api.delete(`/stocks/${ticker}`),
  follow: (ticker) => api.patch(`/stocks/${ticker}/follow`),
  unfollow: (ticker) => api.patch(`/stocks/${ticker}/unfollow`),
}

export const analysisApi = {
  run: (ticker) => api.post("/analysis/run", { ticker }),
  getLatest: (ticker) => api.get(`/analysis/${ticker}/latest`),
  getHistory: (ticker) => api.get(`/analysis/${ticker}/history`),
  backtest: (ticker, baseline_date) => api.post("/analysis/backtest", { ticker, baseline_date }),
  streamUrl: (job_id) => `${api.defaults.baseURL}/analysis/stream/${job_id}`,
}

export const portfolioApi = {
  getAll: () => api.get("/portfolio"),
  getSummary: () => api.get("/portfolio/summary"),
  transaction: (data) => api.post("/portfolio/transaction", data),
}

export const newsApi = {
  getAll: () => api.get("/news"),
  getByTicker: (ticker) => api.get(`/news/${ticker}`),
}

export const discoverApi = {
  getGainers: () => api.get("/discover/gainers"),
  getLosers: () => api.get("/discover/losers"),
  getRecommendations: () => api.get("/discover/recommendations"),
  getMacroNews: () => api.get("/discover/macro-news"),
}

export const chatApi = {
  send: (session_id, content) => api.post("/chat", { session_id, content }),
  getHistory: (session_id) => api.get(`/chat/${session_id}`),
  clear: (session_id) => api.delete(`/chat/${session_id}`),
}

export const settingsApi = {
  getAll: () => api.get("/settings"),
  update: (key, value) => api.put("/settings", { key, value }),
  bulkUpdate: (data) => api.put("/settings/bulk", data),
}
```

### 6.5 `frontend/src/App.jsx`

```jsx
import { BrowserRouter, Routes, Route } from "react-router-dom"
import NavRail from "./components/NavRail"
import Home from "./pages/Home"
import Discover from "./pages/Discover"
import Portfolio from "./pages/Portfolio"
import Analysis from "./pages/Analysis"
import Chat from "./pages/Chat"
import Settings from "./pages/Settings"
import Toast from "./components/Toast"

export default function App() {
  return (
    <BrowserRouter>
      <div className="kf" style={{ display: "flex", minHeight: "100vh" }}>
        <NavRail />
        <main style={{ flex: 1, position: "relative", overflow: "auto" }}>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/discover" element={<Discover />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/analysis/:ticker" element={<Analysis />} />
            <Route path="/chat" element={<Chat />} />
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </main>
        <Toast />
      </div>
    </BrowserRouter>
  )
}
```

---

## Phase 7 — Frontend Components

### 7.1 `NavRail.jsx`

Fixed left sidebar. Width: 72px collapsed, expands to 220px on hover via CSS transition.

Structure:
- Logo at top (glowing SVG icon — a stylized financial spark or shield)
- Nav links using React Router `<NavLink>`. Active state: `background: var(--kf-glass-hi)`, rounded pill.
- Icons: use inline SVG or a minimal icon set (no icon library dependency unless already installed).
- Bottom section: language toggle (EN/FR text button) and theme toggle (sun/moon icon).

Nav items and target routes:
| Icon | Label key | Route |
|------|-----------|-------|
| Home icon | `nav_home` | `/` |
| Compass icon | `nav_discover` | `/discover` |
| Briefcase icon | `nav_portfolio` | `/portfolio` |
| Chat bubble icon | `nav_chat` | `/chat` |
| Gear icon | `nav_settings` | `/settings` |

Language toggle calls `store.setLanguage(lang === "EN" ? "FR" : "EN")`.

### 7.2 `Wave.jsx`

```jsx
// Props: data (number[]), width (number), height (number), color (string)
// Renders an SVG sparkline with a gradient fill.
export default function Wave({ data, width = 120, height = 40, color = "#4ade80" }) {
  if (!data || data.length < 2) return null
  const min = Math.min(...data)
  const max = Math.max(...data)
  const range = max - min || 1
  const pts = data.map((v, i) => {
    const x = (i / (data.length - 1)) * width
    const y = height - ((v - min) / range) * height
    return `${x},${y}`
  }).join(" ")
  const gradientId = `wave-grad-${color.replace("#","")}`
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} fill="none">
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.3" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <polyline points={pts} stroke={color} strokeWidth="1.5" fill="none" />
    </svg>
  )
}
```

### 7.3 `StockCard.jsx`

Props: `stock` (StockBase), `report` (AIReport, optional), `sparkData` (number[], optional), `onFollow`, `onPreview`, `onFullReport`

Layout:
```
┌─────────────────────────────────┐
│ CompanyName         [ticker]    │
│ ─────── sparkline ───────────── │
│ $124.50       +1.23%   [BULL]  │
│ Score: 78/100          [Prev] [Report] │
└─────────────────────────────────┘
```

- Hover: `transform: scale(1.02)`, `box-shadow: 0 0 20px <sentiment-color>40`
- Sentiment color: green (`#4ade80`) if `change_percent >= 0`, red (`#f87171`) if negative.
- `[ticker]` chip: glass background, JetBrains Mono font.
- Score uses `<ConfidenceBadge score={report?.quantitative_score} />`.

### 7.4 `ConfidenceBadge.jsx`

```jsx
export default function ConfidenceBadge({ score, lang = "EN" }) {
  if (score == null) return null
  const config = score >= 75
    ? { bg: "hsla(150,70%,55%,0.16)", color: "#4ade80", pulse: true, key: "badge_high" }
    : score >= 50
    ? { bg: "hsla(45,95%,60%,0.16)", color: "#fbbf24", pulse: false, key: "badge_medium" }
    : { bg: "hsla(8,90%,62%,0.16)", color: "#f87171", pulse: true, key: "badge_low" }
  return (
    <span style={{ background: config.bg, color: config.color, borderRadius: 999, padding: "2px 10px", fontSize: 12, display: "inline-flex", alignItems: "center", gap: 6 }}>
      <span style={{ width: 6, height: 6, borderRadius: "50%", background: config.color, animation: config.pulse ? "pulse 1.5s ease-in-out infinite" : "none" }} />
      {t(lang, config.key)} · {score}
    </span>
  )
}
```

Add `@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.3} }` to `index.css`.

### 7.5 `RadialGauge.jsx`

```jsx
// Props: score (0–100), label (string), size (number, default 200)
export default function RadialGauge({ score, label, size = 200 }) {
  const r = (size / 2) * 0.75
  const circumference = 2 * Math.PI * r
  const offset = circumference - (score / 100) * circumference
  const color = score >= 75 ? "#4ade80" : score >= 50 ? "#fbbf24" : "#f87171"
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <circle cx={size/2} cy={size/2} r={r} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="8" />
        <circle
          cx={size/2} cy={size/2} r={r} fill="none"
          stroke={color} strokeWidth="8"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          strokeLinecap="round"
          transform={`rotate(-90 ${size/2} ${size/2})`}
          style={{ transition: "stroke-dashoffset 1s ease" }}
        />
        <text x={size/2} y={size/2} textAnchor="middle" dominantBaseline="central"
          fill="white" fontSize={size * 0.18} fontFamily="'JetBrains Mono', monospace" fontWeight="700">
          {score}
        </text>
        <text x={size/2} y={size/2 + size*0.14} textAnchor="middle"
          fill="rgba(255,255,255,0.5)" fontSize={size * 0.07} fontFamily="'JetBrains Mono', monospace">
          /100
        </text>
      </svg>
      <span style={{ color: "var(--kf-ink-2)", fontSize: 14, textAlign: "center" }}>{label}</span>
    </div>
  )
}
```

### 7.6 `SentimentBadge.jsx`

```jsx
const MAP = {
  BULLISH: { label: "Bullish", color: "#4ade80", bg: "hsla(150,70%,55%,0.14)" },
  BEARISH: { label: "Bearish", color: "#f87171", bg: "hsla(8,88%,62%,0.14)" },
  NEUTRAL: { label: "Neutral", color: "#94a3b8", bg: "hsla(220,20%,60%,0.14)" },
}
export default function SentimentBadge({ label }) {
  const cfg = MAP[label] || MAP.NEUTRAL
  return (
    <span style={{ background: cfg.bg, color: cfg.color, borderRadius: 999, padding: "2px 10px", fontSize: 12 }}>
      {cfg.label}
    </span>
  )
}
```

### 7.7 `Toast.jsx`

```jsx
import { useState, useEffect, useCallback } from "react"

let _push = null
export const useToast = () => ({ push: (msg, type = "success") => _push?.(msg, type) })

export default function Toast() {
  const [toasts, setToasts] = useState([])
  const push = useCallback((msg, type) => {
    const id = Date.now()
    setToasts(t => [...t, { id, msg, type }])
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 3000)
  }, [])
  useEffect(() => { _push = push }, [push])
  return (
    <div style={{ position: "fixed", bottom: 24, right: 24, display: "flex", flexDirection: "column", gap: 8, zIndex: 1000 }}>
      {toasts.map(({ id, msg, type }) => (
        <div key={id} className="glass-card" style={{
          padding: "12px 20px", color: type === "success" ? "#4ade80" : "#f87171",
          borderColor: type === "success" ? "rgba(74,222,128,0.3)" : "rgba(248,113,113,0.3)",
          animation: "fadeIn 0.2s ease",
        }}>{msg}</div>
      ))}
    </div>
  )
}
```

Add `@keyframes fadeIn { from{opacity:0;transform:translateY(8px)} to{opacity:1;transform:none} }` to `index.css`.

---

## Phase 8 — Frontend Pages

### 8.1 `Home.jsx`

On mount: no data fetch needed initially.

**Aurora**: render 5 `<div className="aurora-blob">` elements with inline styles for position (spread across viewport), size (~300-600px), and color from `store.marketMood`.

**Hero section** (centered, vertically centered in viewport):
- `<h1>` with `t(lang, "home_hero")` — Space Grotesk, 48px, weight 600
- Search pill input — `border-radius: 999px`, `background: var(--kf-glass)`, `box-shadow: 0 1px 0 rgba(255,255,255,0.16) inset`, padding 16px 24px, width 480px max
- "Analyze" button — glowing, `background: rgba(255,255,255,0.12)`, hover brightens

On submit:
```js
const { data } = await analysisApi.run(ticker)
const { job_id } = data
store.addJob(job_id, ticker)
const es = new EventSource(analysisApi.streamUrl(job_id))
es.onmessage = (e) => {
  const event = JSON.parse(e.data)
  store.updateJob(job_id, { stage: event.stage, progress: event.progress, label: event.label, status: event.status, report_id: event.report_id })
  if (event.status === "complete" || event.status === "error") es.close()
}
```

**Queue card** (below search, `className="glass-card"`, padding 20px):
- Title: `t(lang, "home_queue_title")`
- One row per job in `store.jobs`. For each:
  - Spinner SVG (animate rotate if `status === "running"`) or green checkmark if complete
  - Ticker text (JetBrains Mono, bold)
  - Stage label (var(--kf-ink-2), small)
  - Linear progress bar (`<div>` with inner div width = `${progress}%`, `transition: width 0.4s ease`, green/amber color)
  - Clickable (navigate to `/analysis/{ticker}`) if complete

### 8.2 `Discover.jsx`

On mount:
```js
const [gainers, losers, recommendations] = await Promise.all([
  discoverApi.getGainers(),
  discoverApi.getLosers(),
  discoverApi.getRecommendations(),
])
```

**Tabs**: `activeTab` state. Toggle between "Daily Market Leaders" and "AI Recommended Opportunities".

**Index performance chips** (static fetch or hardcode Nasdaq/CAC symbols):
- Display 2 chips: Nasdaq-100, CAC 40. Each shows `change_percent` with colored pulsing dot.
- Fetch via `stocksApi.get("^IXIC")` and `stocksApi.get("^FCHI")` on mount.

**Stock grid**: CSS grid, 3 columns on desktop, 2 on tablet, 1 on mobile. Render `<StockCard>` for each stock.

**Preview drawer**: right-side `<aside>` with fixed width 400px, slides in via `transform: translateX(0)` CSS transition (hidden by default: `translateX(100%)`). Displays `<RadialGauge>`, recommendation chip, thesis pillars.

### 8.3 `Portfolio.jsx`

On mount:
```js
const [summary, followed] = await Promise.all([
  portfolioApi.getSummary(),
  stocksApi.getFollowed(),
])
store.setPortfolio(summary.data)
store.setFollowedStocks(followed.data)
```

**Left sidebar** (280px fixed):
- Wallet card (glass-card):
  - Total Value: JetBrains Mono, 32px
  - P&L %: colored badge
  - Cash Balance: JetBrains Mono, 20px
- Watchlist folder list: group followed stocks by `sector`. Each folder is collapsible. "+" button to rename.

**Main area**:
- Table/grid with columns: Ticker, Company, Avg Price, Current Price, Shares, Position Value, Score, Confidence
- Each row clickable → navigates to `/analysis/{ticker}`
- Unfollow button (×) per row

### 8.4 `Analysis.jsx`

Route: `/analysis/:ticker`

On mount: `analysisApi.getLatest(ticker)`. Parse `content = JSON.parse(report.content)`.

`moodLabel` derived from score:
- ≥ 75 → "Strong Bullish — High Conviction"
- 50–74 → "Moderate Bullish — Watch Closely"
- 25–49 → "Cautious — High Uncertainty"
- < 25 → "High Risk — Avoid or Exit"

**Layout**: 40/60 split (flex row).

**Left panel**:
- `<RadialGauge score={report.quantitative_score} label={moodLabel} size={240} />`
- Follow/Unfollow toggle button (calls `stocksApi.follow` or `stocksApi.unfollow`)
- Recommendation chip — `BUY` (green), `HOLD` (amber), `SELL` (red), `AVOID` (purple)

**Right panel**:
- Two stat boxes (side by side, glass-card): Technical Score + Fundamental Score (derived from content or quantitative_score breakdown)
- 5 tabs via `activeTab` state:
  - Tab 1 — Fundamental: render `content.fundamental_analysis` as preformatted text or markdown
  - Tab 2 — Technical: render `content.technical_analysis`
  - Tab 3 — Risk: render `content.risk_analysis`
  - Tab 4 — Thesis: recommendation chip + `content.horizon` + 3 pillars as `<ul>` + 2 risks as `<ul>`
  - Tab 5 — Backtest: render backtest result if available; else show "No backtest data" + "Run Backtest" button (calls `analysisApi.backtest(ticker, date)`)

### 8.5 `Chat.jsx`

On mount:
```js
let id = localStorage.getItem("chat_session_id")
if (!id) { id = crypto.randomUUID(); localStorage.setItem("chat_session_id", id) }
store.setChatSessionId(id)
const history = await chatApi.getHistory(id)
store.setChatMessages(history.data)
```

**Layout**: flex row.

**Left sidebar** (240px):
- Portfolio balance card (cash + total value)
- Followed stocks list

**Right (chat thread)**: flex column, overflow-y scroll, padding bottom 80px.

Message rendering:
- User messages: right-aligned, `background: var(--kf-glass-hi)`, `border-radius: 16px 16px 4px 16px`
- Assistant messages: left-aligned, `background: var(--kf-glass)`, `border-radius: 16px 16px 16px 4px`
- Numbers in messages: wrap in `<span className="mono">` — detect via regex `/[\d.,]+/g` on assistant messages

**Confirmation detection**: if assistant `content` includes the substring "Confirm transaction?", render Confirm/Cancel buttons below the message bubble. On Confirm: `chatApi.send(session_id, "CONFIRM")`.

**Quick prompt chips** (above input bar):
```js
const QUICK_PROMPTS = {
  EN: [
    "What are the risks of holding Apple?",
    "Which followed stock is most volatile?",
    "Summarize my portfolio performance",
    "Give me a BUY recommendation",
  ],
  FR: [
    "Quels sont les risques de détenir Apple ?",
    "Quel titre suivi est le plus volatil ?",
    "Résume la performance de mon portefeuille",
    "Donne-moi une recommandation d'achat",
  ],
}
```

**Send handler**:
```js
async function sendMessage(content) {
  store.appendChatMessage({ role: "user", content })
  const res = await chatApi.send(store.chatSessionId, content)
  store.appendChatMessage(res.data)
}
```

### 8.6 `Settings.jsx`

On mount: `settingsApi.getAll()` → `store.setSettings(data)`.

Local form state mirrors store settings. On "Save Changes": `settingsApi.bulkUpdate(localState)` → `useToast().push(t(lang, "settings_saved"))`.

**Section 1 — News Sources** (toggle switches):
- yfinance RSS: `rss_yfinance_enabled`
- NewsAPI: `newsapi_enabled` — shows API key input when enabled
- RSS Feeds: `rss_feeds_enabled`

**Section 2 — AI Provider**:
- Radio group: Gemini / OpenAI
- Conditional key inputs: Gemini API Key / OpenAI API Key (type="password")

**Section 3 — Portfolio**:
- Number input: initial balance (€10,000 default), step 1000
- Range slider: default horizon 1–36 months, displays `{value} months`

**Section 4 — Watchlist Quick-Add**:

Hardcoded ticker lists:
```js
const NASDAQ_TICKERS = ["AAPL","MSFT","GOOGL","AMZN","NVDA","META","TSLA","AVGO","COST","NFLX","AMD","ADBE","INTC","QCOM","TXN","INTU","AMAT","MU","LRCX","KLAC"]
const CAC40_TICKERS = ["MC.PA","TTE.PA","SAN.PA","AIR.PA","BNP.PA","OR.PA","SU.PA","DG.PA","CS.PA","ACA.PA","RI.PA","CAP.PA","VIE.PA","BN.PA","AI.PA","EL.PA","SGO.PA","SW.PA","RMS.PA","KER.PA"]
```

Two columns, each with labeled checkboxes. Check = call `stocksApi.add(ticker)` then `stocksApi.follow(ticker)`. Uncheck = `stocksApi.unfollow(ticker)`.

Custom ticker input: validates non-empty on Enter → calls same `add + follow` flow.

---

## Phase 9 — Integration & Finalization

### 9.1 Smoke Test Checklist

Run `docker compose up --build` and verify:

- [ ] `http://localhost:8000/health` returns `{"status":"ok"}`
- [ ] `http://localhost:8000/docs` shows all routes
- [ ] `http://localhost:5173` loads the app
- [ ] Settings page: toggle NewsAPI, enter key, save → key persists on reload
- [ ] Add a ticker (e.g. AAPL) via Settings watchlist → appears on Portfolio page
- [ ] Home page: type `AAPL`, click Analyze → queue card appears, SSE events stream in, progress bar fills, checkmark appears
- [ ] Navigate to `/analysis/AAPL` → all 5 tabs render with content
- [ ] Discover page: gainers and losers load; clicking "Full Report" navigates to Analysis page
- [ ] Portfolio page: followed stocks shown, wallet values correct
- [ ] Chat page: type "What is my cash balance?" → receives correct answer
- [ ] Chat page: type "Add MSFT to my watchlist" → tool executes, Portfolio page reflects change
- [ ] Language toggle EN→FR → all nav labels and UI text change
- [ ] FinBERT: sentiment scores appear on news items after first ingestion

### 9.2 FinBERT First-Run Note

On first backend startup, `transformers` will download the `ProsusAI/finbert` model (~438MB). This is expected. The model is cached in the container's `~/.cache/huggingface/`. To persist the cache across restarts, add a volume to the backend service in `docker-compose.yml`:

```yaml
volumes:
  - ./backend:/app
  - hf_cache:/root/.cache/huggingface

volumes:
  hf_cache:
```

### 9.3 Implementation Order

| Phase | Complexity | Depends On |
|-------|-----------|------------|
| 0. Scaffolding | Low | — |
| 1. Database + Models + main.py | Low | 0 |
| 2. REST API stubs (all routes return empty/mock data) | Medium | 1 |
| 3. Ingestion services (yfinance + FinBERT + news) | High | 1 |
| 4. Multi-agent pipeline + SSE | High | 2, 3 |
| 5. Chat tools + endpoint | Medium | 2, 4 |
| 6. Frontend foundation (CSS + store + routing + API client) | Low | 0 |
| 7. Frontend components (Wave, Cards, Gauge, Badges) | Medium | 6 |
| 8. Frontend pages (all 6 pages) | High | 6, 7 |
| 9. Docker integration + smoke test | Low | All |

Build Phase 2 stubs first (returning hardcoded mock data) so frontend development (Phases 6–8) can proceed in parallel with backend logic (Phases 3–5).
