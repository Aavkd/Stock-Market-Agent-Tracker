from fastapi import APIRouter, Depends
import json
import sqlite3
import openai
import google.generativeai as genai
from typing import List, Optional
from pydantic import BaseModel
from database import get_db
from models import ChatMessage
from tools.chat_tools import add_to_watchlist, remove_from_watchlist, execute_portfolio_transaction
from routers.portfolio import get_portfolio_summary
from agents.base import get_settings

router = APIRouter()

class ChatRequest(BaseModel):
    session_id: str
    content: str

class ChatResponse(BaseModel):
    role: str
    content: str
    tool_called: Optional[str] = None

SYSTEM_PROMPT = """You are the Bourse IA Assistant. You help users understand their investments, market trends, and specific stock metrics.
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

Context:
Portfolio: {portfolio_json}
Watchlist: {watchlist_json}
"""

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

def call_openai_with_tools(messages, settings, db):
    client = openai.OpenAI(api_key=settings.get("openai_api_key", ""))
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        tools=TOOLS,
        tool_choice="auto"
    )
    
    msg = response.choices[0].message
    tool_called = None
    
    if msg.tool_calls:
        tool_call = msg.tool_calls[0]
        func_name = tool_call.function.name
        args = json.loads(tool_call.function.arguments)
        
        tool_called = func_name
        
        if func_name == "add_to_watchlist":
            tool_result = add_to_watchlist(args["ticker"], db)
        elif func_name == "remove_from_watchlist":
            tool_result = remove_from_watchlist(args["ticker"], db)
        elif func_name == "execute_portfolio_transaction":
            tool_result = execute_portfolio_transaction(args["ticker"], args["action"], args["shares"], args["price"], db)
        else:
            tool_result = "Unknown function"
            
        messages.append(msg)
        messages.append({
            "role": "tool",
            "tool_call_id": tool_call.id,
            "name": func_name,
            "content": str(tool_result)
        })
        
        second_response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages
        )
        return second_response.choices[0].message.content, tool_called
    else:
        return msg.content, None

def call_gemini_with_tools(system_instruction, messages_history, user_msg, settings, db):
    genai.configure(api_key=settings.get("gemini_api_key", ""))
    
    tool_called = None
    
    def fn_add_to_watchlist(ticker: str) -> str:
        """Add a stock ticker to the user's watchlist"""
        nonlocal tool_called
        tool_called = "add_to_watchlist"
        return add_to_watchlist(ticker, db)
        
    def fn_remove_from_watchlist(ticker: str) -> str:
        """Remove a stock ticker from the user's watchlist"""
        nonlocal tool_called
        tool_called = "remove_from_watchlist"
        return remove_from_watchlist(ticker, db)
        
    def fn_execute_portfolio_transaction(ticker: str, action: str, shares: float, price: float) -> str:
        """Execute a BUY or SELL transaction on the user's fictive portfolio"""
        nonlocal tool_called
        tool_called = "execute_portfolio_transaction"
        return execute_portfolio_transaction(ticker, action, float(shares), float(price), db)
        
    model = genai.GenerativeModel(
        model_name="gemini-1.5-flash",
        tools=[fn_add_to_watchlist, fn_remove_from_watchlist, fn_execute_portfolio_transaction],
        system_instruction=system_instruction
    )
    
    chat = model.start_chat(history=messages_history, enable_automatic_function_calling=True)
    response = chat.send_message(user_msg)
    
    return response.text, tool_called

@router.post("/", response_model=ChatResponse)
def post_chat(req: ChatRequest, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("INSERT INTO chat_messages (session_id, role, content) VALUES (?, ?, ?)",
                   (req.session_id, "user", req.content))
    db.commit()
    
    cursor.execute("SELECT role, content FROM chat_messages WHERE session_id=? ORDER BY timestamp ASC LIMIT 20", (req.session_id,))
    history_rows = cursor.fetchall()
    
    portfolio_summary = get_portfolio_summary(db=db)
    cursor.execute("SELECT ticker, current_price FROM stocks WHERE is_followed=1")
    watchlist = [dict(row) for row in cursor.fetchall()]
    
    prompt_context = SYSTEM_PROMPT.format(
        portfolio_json=json.dumps(portfolio_summary, default=str),
        watchlist_json=json.dumps(watchlist)
    )
    
    settings = get_settings(db)
    provider = settings.get("llm_provider", "gemini")
    
    tool_called_name = None
    final_text = ""
    
    if provider == "openai":
        messages = [{"role": "system", "content": prompt_context}]
        for row in history_rows:
            messages.append({"role": row["role"], "content": row["content"]})
            
        final_text, tool_called_name = call_openai_with_tools(messages, settings, db)
    else:
        gemini_history = []
        for i in range(len(history_rows) - 1):
            row = history_rows[i]
            role = "model" if row["role"] == "assistant" else "user"
            gemini_history.append({"role": role, "parts": [row["content"]]})
            
        user_msg = history_rows[-1]["content"]
        final_text, tool_called_name = call_gemini_with_tools(prompt_context, gemini_history, user_msg, settings, db)
        
    cursor.execute("INSERT INTO chat_messages (session_id, role, content) VALUES (?, ?, ?)",
                   (req.session_id, "assistant", final_text))
    db.commit()
    
    return {
        "role": "assistant",
        "content": final_text,
        "tool_called": tool_called_name
    }

@router.get("/{session_id}", response_model=List[ChatMessage])
def get_chat_history(session_id: str, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM chat_messages WHERE session_id=? ORDER BY timestamp ASC", (session_id,))
    rows = cursor.fetchall()
    return [dict(row) for row in rows]

@router.delete("/{session_id}")
def delete_chat_session(session_id: str, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("DELETE FROM chat_messages WHERE session_id=?", (session_id,))
    db.commit()
    return {"ok": True}
