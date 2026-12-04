import asyncio
from aiogram import Router,F
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select
from app import db
from app.models import Game,Setting,Image
from app.services.game import open_lobby,lobby_text,lobby_timer,TASKS,start_game,update_lobby
from app.keyboards import join_kb

router=Router()

async def is_admin(m):
    x=await m.bot.get_chat_member(m.chat.id,m.from_user.id)
    return x.status in ("administrator","creator")

@router.message(Command("game"),F.chat.type.in_({"group","supergroup"}))
async def game_cmd(m:Message,config):
    if not await is_admin(m):await m.reply("Faqat guruh admini.");return
    async with db.Session() as s:
        x=await s.get(Setting,"paused")
        if x and x.value=="1":await m.answer("Bot vaqtincha to‘xtatilgan.");return
    gid=await open_lobby(m.chat.id,m.from_user.id)
    if not gid:await m.answer("Bu guruhda faol o‘yin bor.");return
    url=f"https://t.me/{config.username}?start=join_{gid}"
    async with db.Session() as s:
        lobby_image=await s.scalar(select(Image).where(
            Image.active.is_(True),Image.kind=="lobby"
        ).order_by(Image.id.desc()))
        lobby_fid=lobby_image.file_id if lobby_image else None
    lobby_caption = await lobby_text(gid)
    if lobby_fid:
        msg = await m.answer_photo(
            lobby_fid,
            caption=lobby_caption,
            reply_markup=join_kb(url),
            parse_mode="HTML"
        )
    else:
        msg = await m.answer(
            lobby_caption,
            reply_markup=join_kb(url),
            parse_mode="HTML"
        )
    async with db.Session() as s:
        g=await s.get(Game,gid);g.lobby_message_id=msg.message_id;await s.commit()
    await lobby_timer(m.bot,gid,config.username)

@router.message(Command("start"),F.chat.type.in_({"group","supergroup"}))
async def start_cmd(m:Message):
    if not await is_admin(m):
        # Admin bo'lmagan foydalanuvchiga ogohlantirishni shaxsiy chatga yuboramiz.
        # Telegram bot foydalanuvchi botni avval ochmagan bo'lsa DM yubora olmaydi.
        try:
            await m.bot.send_message(
                m.from_user.id,
                "Faqat guruh admini o‘yinni boshlashi mumkin."
            )
        except Exception:
            pass
        return
    async with db.Session() as s:
        g=await s.scalar(select(Game).where(Game.chat_id==m.chat.id,Game.status=="lobby"))
        gid=g.id if g else None
    if not gid:await m.answer("Ro‘yxat faol emas.");return
    t=TASKS.pop(gid,None)
    if t:t.cancel()
    await start_game(m.bot,gid)

@router.message(Command("extend"),F.chat.type.in_({"group","supergroup"}))
async def extend_cmd(m:Message,config):
    if not await is_admin(m):await m.reply("Faqat guruh admini.");return
    async with db.Session() as s:g=await s.scalar(select(Game).where(Game.chat_id==m.chat.id,Game.status=="lobby"))
    if not g:await m.answer("Faol ro‘yxat topilmadi.");return
    t=TASKS.pop(g.id,None)
    if t:t.cancel()
    async def later():
        try:
            await asyncio.sleep(60);await start_game(m.bot,g.id)
        except asyncio.CancelledError:pass
    TASKS[g.id]=asyncio.create_task(later())
    await m.answer("⏳ Ro‘yxat yana 60 soniyaga uzaytirildi.")
    await update_lobby(m.bot,g.id,config.username,"01:00")

@router.message(Command("stop"),F.chat.type.in_({"group","supergroup"}))
async def stop_cmd(m:Message):
    if not await is_admin(m):await m.reply("Faqat guruh admini.");return
    async with db.Session() as s:
        g=await s.scalar(select(Game).where(Game.chat_id==m.chat.id,Game.status.in_(["lobby","active"])))
        if not g:await m.answer("Faol o‘yin yo‘q.");return
        gid=g.id;g.status="stopped";await s.commit()
    t=TASKS.pop(gid,None)
    if t:t.cancel()
    await m.answer("🛑 O‘yin to‘xtatildi.")

@router.message(F.chat.type.in_({"group","supergroup"}))
async def cleanup(m:Message):
    async with db.Session() as s:
        g=await s.scalar(select(Game).where(Game.chat_id==m.chat.id,Game.status=="active"))
    if g and m.from_user and not m.from_user.is_bot:
        try:await m.delete()
        except Exception:pass
