import os
os.environ["DATABASE_PATH"] = "test_database.db"
# Clean up old test db if it exists
if os.path.exists("test_database.db"):
    os.remove("test_database.db")

from fastapi import FastAPI
from fastapi.testclient import TestClient
from database import init_db
import sqlite3

app = FastAPI()
from routers.chat import router as chat_router
app.include_router(chat_router, prefix="/chat")
from database import init_db
import sqlite3

# Initialize the db
init_db()

# Insert dummy data to test
conn = sqlite3.connect("test_database.db", check_same_thread=False)
conn.row_factory = sqlite3.Row
cursor = conn.cursor()
# We need a ticker to buy
cursor.execute("INSERT OR REPLACE INTO stocks (ticker, name, current_price, change_percent, volume, is_followed) VALUES ('AAPL', 'Apple Inc', 150.0, 1.2, 1000, 0)")
cursor.execute("UPDATE settings SET value='10000' WHERE key='cash_balance'")

# For testing offline without real API keys, let's just see if the endpoint processes the DB correctly and fails gracefully if API keys are missing, 
# OR we can mock the LLM call to verify the tool parsing logic.
# Wait, if we use a real API key, it's better. Do we have them in the environment? The .env has placeholders.
# Let's check what happens if we mock the LLM response to simulate tool calling.
import routers.chat

# Save the original
original_call_openai = routers.chat.call_openai_with_tools

def mock_call_openai(messages, settings, db):
    # Simulate a tool call "add_to_watchlist"
    from tools.chat_tools import add_to_watchlist
    res = add_to_watchlist("AAPL", db)
    return "Mocked response after tool: " + res, "add_to_watchlist"

routers.chat.call_openai_with_tools = mock_call_openai
cursor.execute("UPDATE settings SET value='openai' WHERE key='llm_provider'")
conn.commit()

client = TestClient(app)

print("--- Testing POST /chat (Add to watchlist) ---")
response = client.post("/chat/", json={
    "session_id": "test_session_1",
    "content": "Please add AAPL to my watchlist"
})
print("Status:", response.status_code)
print("Response:", response.json())

print("\n--- Testing GET /chat/{session_id} ---")
response2 = client.get("/chat/test_session_1")
print("Status:", response2.status_code)
print("Messages:")
for m in response2.json():
    print(f"[{m['role']}]: {m['content']}")

# Verify DB state
cursor.execute("SELECT is_followed FROM stocks WHERE ticker='AAPL'")
print("\nWatchlist status for AAPL in DB:", cursor.fetchone()[0])

# Restore
routers.chat.call_openai_with_tools = original_call_openai

# Test execution of portfolio transaction
def mock_call_openai_buy(messages, settings, db):
    from tools.chat_tools import execute_portfolio_transaction
    res = execute_portfolio_transaction("AAPL", "BUY", 10, 150.0, db)
    return "Mocked response: " + res, "execute_portfolio_transaction"

routers.chat.call_openai_with_tools = mock_call_openai_buy

print("\n--- Testing POST /chat (Buy 10 shares of AAPL) ---")
response = client.post("/chat/", json={
    "session_id": "test_session_2",
    "content": "Buy 10 shares of AAPL at $150"
})
print("Status:", response.status_code)
print("Response:", response.json())

cursor.execute("SELECT shares, average_purchase_price FROM portfolio WHERE ticker='AAPL'")
pos = cursor.fetchone()
print("\nPortfolio status for AAPL in DB:", dict(pos) if pos else None)
cursor.execute("SELECT value FROM settings WHERE key='cash_balance'")
print("Remaining cash:", cursor.fetchone()[0])
