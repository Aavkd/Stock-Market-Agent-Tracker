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
