import os
from dataclasses import dataclass
from dotenv import load_dotenv

@dataclass
class Config:
    token: str
    owner_id: int
    username: str
    database_url: str

def load_config():
    load_dotenv()
    token=os.getenv("BOT_TOKEN","").strip()
    owner=os.getenv("OWNER_ID","").strip()
    username=os.getenv("BOT_USERNAME","").strip().lstrip("@")
    if not token or ":" not in token: raise RuntimeError("BOT_TOKEN .env faylida noto'g'ri yoki kiritilmagan")
    if not owner.isdigit(): raise RuntimeError("OWNER_ID raqam bo'lishi kerak")
    if not username: raise RuntimeError("BOT_USERNAME kiritilmagan")
    return Config(token,int(owner),username,os.getenv("DATABASE_URL","sqlite+aiosqlite:///./hidden_image.db"))
