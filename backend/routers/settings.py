from fastapi import APIRouter, Depends
from typing import Dict, Any
from database import get_db
from models import SettingsUpdate

router = APIRouter()

@router.get("/", response_model=Dict[str, str])
def get_settings(db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("SELECT * FROM settings")
    rows = cursor.fetchall()
    return {row["key"]: row["value"] for row in rows}

@router.put("/")
def update_setting(req: SettingsUpdate, db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (req.key, req.value))
    db.commit()
    return {"ok": True}

@router.put("/bulk")
def update_settings_bulk(settings: Dict[str, str], db=Depends(get_db)):
    cursor = db.cursor()
    for key, value in settings.items():
        cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    db.commit()
    return {"ok": True}
