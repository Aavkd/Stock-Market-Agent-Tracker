# Technical Specification & Development Blueprint
## Project: BOURSE & IA - Investment Decision Platform (PROJET ATELIER)

This document serves as the technical specification and development guide for building the containerized Bourse & IA platform. It details the system architecture, database schemas, agentic workflows, prompts, the visual design language mapping, and the AI Chat integration.

---

## 1. System Architecture

The application is structured as a monorepo with containerized front-end and back-end services using `docker-compose`.

```
                  +----------------------------------------+
                  |               Web Browser              |
                  |  (React + Vite + Space Grotesk / CSS)  |
                  +-------------------+--------------------+
                                      |
                                      | HTTP REST / SSE (Server-Sent Events)
                                      v
                  +-------------------+--------------------+
                  |         FastAPI Web Server (Python)    |
                  +---------+--------------------+---------+
                            |                    |
         Reads/Writes Data  |                    | Invokes LLM
                            v                    v
                  +---------+----------+   +-----+-----------------+
                  |   SQLite Database  |   |   Gemini / OpenAI API |
                  |    (database.db)   |   +-----------------------+
                  +--------------------+
                            ^
                            | Executes Tasks
                  +---------+----------+
                  | APScheduler Daemon |
                  | (Daily/Weekly Jobs)|
                  +--------------------+
```

### Stack Details
- **Frontend**: React (Vite), Styled using vanilla CSS replicating the glassmorphism and aurora drift styles from the Key Finder project. Font families: `Space Grotesk` (headings/body) and `JetBrains Mono` (numbers/data).
- **Backend**: Python (FastAPI or Flask) serving REST endpoints for portfolio management, ticker tracking, generated reports, and chat interactions.
- **Background Tasks**: Python `APScheduler` executing stock data ingestion (`yfinance`) and agentic report updates.
- **Database**: SQLite (`database.db`) for lightweight local state.
- **Deployment**: Multi-container Docker setup.

---

## 2. Database Schema

The SQLite database (`database.db`) consists of six core tables:

### `stocks`
Stores stock metadata, pricing, and calculated technical indicators.
```sql
CREATE TABLE stocks (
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
    is_followed INTEGER DEFAULT 0, -- Boolean (0 or 1)
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### `news`
Stores recent headlines, publication data, and sentiment analysis scores.
```sql
CREATE TABLE news (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT,
    source TEXT,
    published_at DATETIME,
    sentiment_score REAL,          -- Range: [-1.0 (Bearish), 1.0 (Bullish)]
    sentiment_label TEXT,          -- BULLISH, BEARISH, NEUTRAL
    FOREIGN KEY(ticker) REFERENCES stocks(ticker)
);
```

### `ai_reports`
Stores reports compiled by the multi-agent system.
```sql
CREATE TABLE ai_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT,                   -- Nullable for global macro reports
    report_type TEXT NOT NULL,     -- 'DAILY_MARKET', 'WEEKLY_MACRO', 'STOCK_SPECIFIC'
    quantitative_score INTEGER,    -- Opportunity/Risk Score (0-100)
    recommendation TEXT,           -- BUY, HOLD, SELL, AVOID
    content TEXT NOT NULL,         -- JSON payload containing raw markdown segments
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### `portfolio`
Tracks fictive assets and investment performance starting with a €10,000 budget.
```sql
CREATE TABLE portfolio (
    ticker TEXT PRIMARY KEY,
    shares REAL NOT NULL,
    average_purchase_price REAL NOT NULL,
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(ticker) REFERENCES stocks(ticker)
);
```

### `settings`
Key-value storage for app configurations (e.g., initial balance, API keys, schedule times).
```sql
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
```

### `chat_messages`
Stores user-AI chat logs for context preservation.
```sql
CREATE TABLE chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,            -- 'user' or 'assistant'
    content TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

---

## 3. Multi-Agent Agentic Loop & AI Prompts

The backend uses a pipeline of specialized agents executing in a loop to produce high-fidelity investment recommendations.

```
                      +-------------------+
                      | Orchestrator Agent|
                      +---------+---------+
                                |
                   1. Delegate  |  5. Synthesize Result
                                v
                      +---------+---------+
                      |   Analyst Agent   |<----+
                      +---------+---------+     |
                                |               | 2. Run Computations
                                v               |
                      +---------+---------+     |
                      |  Predictor Agent  |-----+
                      +---------+---------+
                                |
         3. Hypothetical Thesis |  4. Challenge / Refine
                                v
                      +---------+---------+
                      |    Critic Agent   |
                      +-------------------+
```

### Agent Definitions & Instructions

#### 1. Orchestrator Agent
* **Role**: Pipeline Director
* **Logic**:
  1. Identifies tickers that require updating.
  2. Invokes the **Analyst Agent** to query `yfinance` and scrape recent news.
  3. Feeds the compiled technical/fundamental data into the **Predictor Agent** to construct an investment theory.
  4. Delivers the Predictor's theory to the **Critic Agent** for adversarial critique.
  5. Runs the **Synthesis Prompt** using the original thesis and the critic's review to output a final JSON-structured report.

#### 2. Analyst Agent
* **Role**: Data harvester & indicator engineer.
* **Prompt**:
```text
You are a Financial Data Analyst Agent. Your job is to calculate core market metrics.
Input: Raw stock values (Close prices, volume) and recent news headlines.
Tasks:
- Compute 14-day RSI, 50-day and 200-day Simple Moving Averages.
- Calculate annualized historical volatility (30-day standard deviation of log returns).
- Summarize news headlines into a clean JSON array format.
Return ONLY a valid JSON object matching the requested schema.
```

#### 3. Predictor Agent
* **Role**: Investment researcher creating bullish/bearish theses.
* **Prompt**:
```text
You are a Bullish/Bearish Predictor Agent. 
Data Provided:
- Ticker: {ticker}
- Technicals: RSI={rsi}, Volatility={volatility}, Price relative to SMA50/SMA200={price_rel_sma}
- Fundamentals: P/E={pe}, Debt/Equity={de}, Profit Margin={pm}
- Recent News Sentiment: {news_summary}

Task:
Formulate an investment thesis. Argue for a recommendation (BUY, HOLD, SELL, AVOID) and set a target horizon (e.g., 3 months, 1 year). Detail 3 strong pillars supporting your hypothesis.
```

#### 4. Critic Agent
* **Role**: Adversarial auditor / risk officer.
* **Prompt**:
```text
You are a Critic Agent (Devil's Advocate).
You are presented with a proposed investment thesis:
{proposed_thesis}

Your task:
Systematically challenge this thesis. 
- Highlight sector headwinds, liquidity constraints, macro vulnerabilities, and valuation risks.
- Look at the volatility ({volatility}) and news sentiment to find flaws in the predictor's arguments.
- Provide a revised confidence score and risk warning.
Be critical, precise, and objective.
```

#### 5. Backtester Simulator
* **Role**: Performance validator.
* **Workflow**:
  1. Receives a target stock and a historical baseline date (e.g., `2025-01-15`).
  2. Fetches historical stock metrics and news up to, but *excluding*, that baseline date (masking future data).
  3. Feeds this state to the Predictor/Critic loop to generate an investment recommendation.
  4. Compares the recommendation's target price/action against the *real* market price 30 days after the baseline date.
  5. Computes a performance score (percentage error/yield) and writes the results to a simulator review log to evaluate agent accuracy.

---

## 4. Core Prompts for Academic Evaluation (Part 1)

These five prompts are hardcoded inside the backend and parameter-injected by the Orchestrator during analysis:

### Prompt 1: Fundamental Analysis
```text
Role: Senior Equity Research Analyst
Task: Perform a fundamental analysis for the company: {company_name} (Ticker: {ticker}).
Data: Market Cap: {market_cap}, P/E: {pe}, Debt/Equity: {de}, Operating Margin: {om}, FCF: {fcf}.
Instructions: Evaluate financial health, balance sheet strength, valuation relative to historical averages, and sector trends. Detail key strengths and vulnerabilities in markdown.
```

### Prompt 2: Technical Analysis
```text
Role: Quantitative Market Strategist
Task: Analyze technical indicators for {ticker}.
Data: Price: {price}, 50 SMA: {sma_50}, 200 SMA: {sma_200}, RSI: {rsi}, Volatility: {vol}.
Instructions: Identify trend strength (bullish/bearish crossover), key support and resistance zones, and short-term price momentum. State if the asset is overbought or oversold.
```

### Prompt 3: Asset Comparison
```text
Role: Portfolio Manager
Task: Compare {ticker_A} against {ticker_B}.
Data A: P/E: {pe_A}, 1Y Return: {ret_A}, Beta: {beta_A}, Volatility: {vol_A}.
Data B: P/E: {pe_B}, 1Y Return: {ret_B}, Beta: {beta_B}, Volatility: {vol_B}.
Instructions: Perform a head-to-head comparison. Determine which asset provides a superior risk-adjusted return profile under current macro conditions.
```

### Prompt 4: Risk Analysis
```text
Role: Chief Risk Officer
Task: Conduct a risk assessment for {ticker}.
Data: Volatility: {vol}, Beta: {beta}, Recent News Sentiment: {news}.
Instructions: Assess downside potential, structural sector changes, regulatory headwinds, and macro exposure. Provide a clear list of potential downside triggers.
```

### Prompt 5: Final Decision Synthesis
```text
Role: Investment Committee Chair
Task: Synthesize fundamental, technical, and risk reports for {ticker} to produce a final recommendation.
Data:
- Fundamental Summary: {fundamental_analysis}
- Technical Summary: {technical_analysis}
- Risk Summary: {risk_analysis}
- Quantitative Score: {quant_score}/100
Instructions: 
Synthesize these parameters. Output a JSON object containing:
1. Recommendation: BUY, HOLD, SELL, or AVOID.
2. AI Score (0-100).
3. Target holding period.
4. Top 3 pillars of the investment thesis.
5. Top 2 risks to monitor.
```

---

## 5. AI Chat Assistant & Portfolio Action Tools Module

The Chat page allows users to interact with a conversational assistant that has access to the application's database. Unlike standard dashboards, the Bourse IA Chat Assistant is equipped with stateful transaction tools, enabling it to write directly to the watchlist and execute portfolio updates.

```
                      +-------------------+
                      |   User Message    |
                      +---------+---------+
                                |
                                v
                      +---------+---------+
                      |   FastAPI Chat    |
                      |     Endpoint      |
                      +---------+---------+
                                |
             +------------------+-------------------+
             | (Query / Read)                       | (Execute Tool / Write)
             v                                      v
   +---------+---------+                  +---------+---------+
   |   SQLite Reader   |                  | Write / Update DB |
   |  (Context Fetch)  |                  | (Portfolio/Watch) |
   +---------+---------+                  +---------+---------+
             |                                      |
             |                                      | Confirm
             +------------------+-------------------+
                                |
                                v
                      +---------+---------+
                      |   LLM Generator   |
                      +-------------------+
```

### Chat Agentic Tools (Write Operations)
The LLM integrates with function-calling capabilities to invoke the following local Python helper tools:

1. `add_to_watchlist(ticker: str) -> str`
   - Sets `is_followed = 1` for the specified ticker in the `stocks` table.
   - Returns a confirmation string: `"Ticker {ticker} was added to your watchlist."`
2. `remove_from_watchlist(ticker: str) -> str`
   - Sets `is_followed = 0` for the specified ticker in the `stocks` table.
   - Returns a confirmation string: `"Ticker {ticker} was removed from your watchlist."`
3. `execute_portfolio_transaction(ticker: str, action: str, shares: float, price: float) -> str`
   - **Validation**: Queries the current cash balance in `settings`. Assures that if `action == 'BUY'`, total cost `(shares * price)` does not exceed the available cash.
   - **Database Action**:
     - For `BUY`: Inserts or updates the position in the `portfolio` table. Recalculates `average_purchase_price` using the weighted average method. Deducts the cash from `settings`.
     - For `SELL`: Checks if the user owns at least `shares` of the stock. Subtracts the shares. If shares reach 0, deletes the row. Adds the cash proceeds to `settings`.
   - Returns a confirmation string: `"Executed: {action} {shares} shares of {ticker} at {price}."`

### Chat System Prompt
```text
You are the Bourse IA Assistant. You help users understand their investments, market trends, and specific stock metrics.
You have read-write access to the SQLite database via function-calling tools.

Tools Available:
- add_to_watchlist(ticker)
- remove_from_watchlist(ticker)
- execute_portfolio_transaction(ticker, action, shares, price)

Rules:
1. Always verify the ticker symbol before executing a trade or modifying the watchlist.
2. Ground your answers strictly in the current portfolio balance and database state.
3. If the user asks to "buy Apple", query the database for Apple's current price first, check the cash balance, and ask for confirmation or call execute_portfolio_transaction.
4. Reply concisely. If a trade is executed, return the updated portfolio details.
```

---

## 6. Frontend UI Layout & Design Mapping

The frontend adapts the aesthetics of the Key Finder project into a modern trading dashboard.

### Core Style Variables (`index.css`)
```css
.kf {
  --kf-ink: rgba(255, 255, 255, 0.94);
  --kf-ink-2: rgba(232, 234, 248, 0.62);
  --kf-ink-3: rgba(220, 224, 245, 0.40);
  --kf-line: rgba(255, 255, 255, 0.10);
  --kf-line-2: rgba(255, 255, 255, 0.16);
  --kf-glass: rgba(255, 255, 255, 0.055);
  --kf-glass-2: rgba(255, 255, 255, 0.085);
  --kf-glass-hi: rgba(255, 255, 255, 0.14);
  --kf-base: #07060e;
  --kf-mono: "JetBrains Mono", ui-monospace, monospace;
}
```

### Layout Elements & Pages

#### A. Navigation Rail (`NavRail` component)
- Left-aligned thin sidebar containing:
  - **Logo**: Glowing financial spark/shield logo.
  - **Menu**: Links to Home (`home`), Discover (`discovery`), Portfolio (`library`), Chat (`chat`), and Settings (`settings`).
  - **Language Toggle**: EN / FR switch.
  - **Theme Toggle**: Light/Dark toggle.

#### B. Home Page (`home.jsx`)
- **Hero Title**: "Enter ticker. We'll find the signal."
- **Pill Search bar**: Replicates Key Finder's URL input pill. Users type tickers (e.g., `AAPL`, `MC.PA`) to begin a multi-agent run.
- **Active Job Queue**: Displays a list of tickers currently passing through the Orchestrator/Predictor/Critic loop. It displays progress bars and status tags (e.g., "Analyzing Technicals", "Adversarial Critique", "Synthesis Report").

#### C. Discover Page (`discover.jsx`)
- **Top Bar**: Search bar and tabs (e.g., "Daily Top Gainers", "Daily Top Losers", "Macro News Feed").
- **Grid Layout**: Opportunity cards displaying:
  - Ticker name and company description.
  - Current price and daily change (with glowing green or red gradient backgrounds depending on values).
  - Sentiment badges ("Bullish", "Bearish") and calculated Risk/Opportunity score.

#### D. Portfolio Page (`portfolio.jsx`)
- **Sidebar**: Filters for watchlists (e.g., "Tech Watchlist", "Luxury Stocks") and current balance tracking (Wallet: €10,000 baseline).
- **Stock Card Grid**: Displays followed assets. Reuses the `Wave` component to draw sparklines representing historical stock trends.
- **Confidence Badge**: Displays AI rating confidence levels.

#### E. Analysis Detail Page (`analysis.jsx`)
- **Left Panel (Aesthetic Centerpiece)**:
  - Animated circular progress indicator depicting the 0-100 Score.
  - Custom sentiment indicator text.
- **Right Panel (Metrics and Reports)**:
  - Fundamental analysis stats, technical scores, and target horizons.
  - Core report tabs showcasing report components:
    - Tab 1: Fundamental Analysis Summary.
    - Tab 2: Technical Trends.
    - Tab 3: Comparative Analysis.
    - Tab 4: Chief Risk Officer Review.
    - Tab 5: Synthesis & Action Plan (BUY, HOLD, SELL, AVOID).

#### F. Chat Page (`chat.jsx`)
- A clean messaging interface styled with frosted glass cards.
- Displays chat logs between the user and the read-only assistant.
- Quick prompts (e.g., "What are the risks of holding Apple?", "Give me a summary of my CAC 40 holdings").

#### G. Settings Page (`settings.jsx`)
- Checklists to choose which Nasdaq and Euronext Paris tickers to import.
- Input fields for Gemini / OpenAI API keys (saved securely in local environment settings).
- Parameter options for adjusting initial portfolio budget (€10,000 default) and scheduler frequency.

---

## 7. Containerization & Docker Setup

To simplify local development and scaling, the services are orchestrated using a multi-container Docker compose setup.

### `docker-compose.yml`
```yaml
version: '3.8'

services:
  backend:
    build: ./backend
    container_name: bourse_backend
    volumes:
      - ./backend:/app
    ports:
      - "8000:8000"
    environment:
      - DATABASE_PATH=/app/database.db
      - GEMINI_API_KEY=${GEMINI_API_KEY}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    restart: always

  frontend:
    build: ./frontend
    container_name: bourse_frontend
    volumes:
      - ./frontend:/app
      - /app/node_modules
    ports:
      - "5173:5173"
    environment:
      - VITE_API_URL=http://localhost:8000
    depends_on:
      - backend
    restart: always
```

### Backend Dockerfile (`backend/Dockerfile`)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Frontend Dockerfile (`frontend/Dockerfile`)
```dockerfile
FROM node:20-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host"]
```

---

## 8. Detailed User Experience (UX) & Interactions Walkthrough

This section provides a page-by-page breakdown of user flows, visual states, and database bindings, ensuring coders can implement the user interface with precise alignment.

### 8.1. Home Page & Analysis Queue (Home)
1. **Initial Access State**:
   - The user opens the web application. A dark-base theme (`#07060e`) loads immediately with custom typography: headers use the geometric `Space Grotesk` font and numerical data displays in `JetBrains Mono`.
   - Five glowing aurora background shapes drift slowly behind the widgets. The overall hue of the blobs adapts dynamically based on aggregate market performance: a soft green tint (`hsl(150 80% 55%)`) for a positive day, amber/yellow (`hsl(45 95% 60%)`) for flat indices, and deep red (`hsl(8 88% 62%)`) for bearish days.
2. **Executing a Stock Query**:
   - The user is presented with a large, centered pill-shaped input box (matching the Key Finder URL bar). The input displays a subtle inner highlight (`0 1px 0 rgba(255,255,255,0.16) inset`).
   - The user types a stock symbol (e.g. `AAPL`) and presses Enter or clicks the glowing "Analyze" button.
   - An instant micro-animation sweeps across the input, clearing it and placing the ticker in the active **Processing Queue** card below.
3. **The Active Queue Feedback Loop**:
   - The entry in the queue exhibits a loading state with a spinning white ring next to the stock ticker.
   - Under the ticker, a subtext message displays real-time stages of the agentic process:
     - Stage 1: *"Analyst Agent: Fetching historical quotes from yfinance & news RSS..."*
     - Stage 2: *"Predictor Agent: Generating fundamental & technical analysis parameters..."*
     - Stage 3: *"Critic Agent: Auditing hypothesis & testing risk vectors..."*
     - Stage 4: *"Orchestrator: Consolidating final report and computing risk score..."*
   - A linear progress bar expands smoothly.
   - Once completed, the loading spinner transforms into a green checkmark badge: *"Analysis Complete - click to view report"*. The entry remains in the queue for the duration of the browser session.

### 8.2. Market Discovery Page (Discover)
1. **Browsing the Market**:
   - The user navigates to the Discover page via the NavRail. They see a clean split bar: a search bar on the right and two category tabs on the left (*"Linked Playlists" style*): **"Daily Market Leaders"** and **"AI Recommended Opportunities"**.
   - Below the tabs, a horizontal list of index chips shows performance indicators:
     - **Nasdaq-100**: `+1.2%` (pulsing green indicator)
     - **CAC 40**: `-0.4%` (pulsing red indicator)
2. **Interacting with Stock Cards**:
   - The body contains a grid of card components. Each card displays a company name, ticker, and a mini-sparkline showing the 30-day historical close price (created by rendering the custom SVG `Wave` component).
   - When the user hovers over a stock card, it scales up slightly (`transform: scale(1.02)`) and casts a glowing colored drop-shadow matching its daily sentiment (green for bullish, red for bearish).
   - In the card footer, two buttons appear:
     - **"Preview"**: Slides open a right-side drawer displaying a quick summary of the AI recommendation.
     - **"Full Report"**: Navigates the user to the Analysis Player modal for comprehensive reading.

### 8.3. Portfolio & Watchlists Page (Portfolio)
1. **Wallet Tracking**:
   - On this page, the user tracks their assets. The left sidebar displays a prominent card representing the **Fictive Investment Wallet**.
   - It shows:
     - **Total Assets Value**: Current cash + current stock value (in large JetBrains Mono typography).
     - **Unrealized Profit/Loss**: A percentage showing performance relative to the initial €10,000 baseline.
     - **Cash Balance**: The remaining available cash.
2. **Watchlist Organization**:
   - Under the wallet summary, folders group followed stocks (e.g., "Tech Stocks", "Dividend Income", "CAC 40 Blue Chips").
   - Users can drag stocks into different folders or click the "+" button next to folders to rename/reorganize.
3. **Asset Detail List**:
   - The central grid lists owned assets. Each row includes the average cost, current price, shares held, total position value, and an **Opportunity Score** (0-100 gauge) generated by the Orchestrator.
   - Next to the score is a colored **Confidence Badge**:
     - *High Confidence* (Score >= 75): Green chip (`hsla(150 70% 55% / 0.16)`) with a pulsing green dot.
     - *Medium Confidence* (Score 50-74): Amber chip (`hsla(45 95% 60% / 0.16)`) with a static amber dot.
     - *Low Confidence* (Score < 50): Purple/Red chip (`hsla(8 90% 62% / 0.16)`) with a red warning dot.

### 8.4. Analysis Player & Detail Drawer (Analysis)
1. **Opening the Signature Experience**:
   - Clicking on a stock's report opens a full-screen glassmorphic modal inspired by the Key Finder Player page. The background changes to a dark radial gradient centered around a glowing orb.
2. **Left Panel - The Radial Gauge**:
   - The visual centerpiece is a glowing circular gauge showing the Opportunity/Risk score (e.g. `82/100`).
   - An animation on load traces the progress bar ring clockwise.
   - Under the gauge, a label summarizes the AI mood: *"Strong Bullish - High Conviction"*.
3. **Right Panel - The Tabbed Reports**:
   - The right column provides the quantitative breakdown and text analysis.
   - Readout boxes display the **Technical Trend Score** and **Fundamental Valuation Score** side-by-side.
   - Below the scores, five clickable tabs organize the agentic summaries:
     - **Tab 1: Fundamental Analysis**: Shows revenue growth logs, balance sheet margin critiques, and debt audits.
     - **Tab 2: Technical Trends**: Displays SMA crossovers, 14-day RSI (overbought/oversold indicators), and key resistance prices.
     - **Tab 3: Risk Audit**: CRO evaluation of sector headwinds, volatility, and news sentiment alerts.
     - **Tab 4: Investment Thesis**: Shows the final consolidated recommendation tag (**BUY**, **HOLD**, **SELL**, **AVOID**), target holding horizon (e.g., "6 Months"), 3 supporting bullet points, and 2 key risks to monitor.
     - **Tab 5: Simulator Feedback**: Displays simulated backtesting accuracy for the stock, indicating how correct the agent's 30-day predictions were in historical runs.

### 8.5. AI Conversational Chat Console (Chat)
1. **Interactive Layout**:
   - Styled as a sleek console with a split view. The left side lists active portfolio balances and watchlist items, and the right side displays the chat thread.
2. **Stateful Conversation Flow**:
   - The chat is state-aware. The user can type commands or select pre-generated chips (e.g. *"Analyze CAC 40 performance"*, *"Which followed stock is most volatile?"*).
   - If the user types *"Buy 20 shares of AAPL"*:
     1. The assistant queries the database for Apple's current price (e.g., $180) and checks the portfolio's cash balance (e.g., €5,000).
     2. It computes the total cost ($3,600) and displays a preview card in the chat window: *"You are about to buy 20 shares of AAPL for $3,600. Current Cash: €5,000. Confirm transaction?"*
     3. Two buttons (**"Confirm"** / **"Cancel"**) render directly in the message bubble.
     4. Upon clicking "Confirm", the assistant calls `execute_portfolio_transaction`, updates the portfolio database, deducts the money, and responds: *"Executed! 20 shares of AAPL have been added to your portfolio at $180. Your remaining cash is €1,640."*
3. **Natural Language Queries**:
   - Users can query their database in natural language (e.g., *"What is my average purchase price for Apple?"*). The assistant fetches the record and responds with JetBrains Mono numbers: *"Your average purchase price for AAPL is $175.40 (Current Price: $180.00, Profit/Loss: +2.6%)."*

### 8.6. Preferences & Settings (Settings)
1. **Market Checklist**:
   - Two columns with checkboxes show the Nasdaq-100 and CAC-40 stocks.
   - Checking a stock updates its state to followed (`is_followed = 1`) in the database.
   - An input field at the top allows users to write custom tickers (e.g. `NVDA`) to append them to the checklist.
2. **Global Parameters**:
   - Input fields let users save their Gemini and OpenAI API keys securely in the local environment database.
   - Steppers adjust the starting portfolio balance (default €10,000) and a slider sets the default target horizon for agent runs (range: 1 month to 3 years).
3. **Save Confirmation**:
   - Clicking "Save Changes" triggers a success toast notification and updates the schedules in the background.

