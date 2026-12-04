import asyncio
from aiogram import Bot,Dispatcher
from sqlalchemy import update
from app.config import load_config
from app import db
from app.models import Game
from app.handlers import private,group

async def main():
    cfg=load_config()
    db.configure(cfg.database_url)
    await db.init_db()
    async with db.Session() as s:
        await s.execute(update(Game).where(Game.status.in_(["lobby","active"])).values(status="interrupted",phase="interrupted"))
        await s.commit()
    bot=Bot(cfg.token)
    dp=Dispatcher()
    dp["config"]=cfg
    dp.include_router(group.router)
    dp.include_router(private.router)
    await dp.start_polling(bot)

if __name__=="__main__":
    asyncio.run(main())
