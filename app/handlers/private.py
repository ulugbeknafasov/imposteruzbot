from datetime import datetime,timedelta
from aiogram import Router,F
from aiogram.filters import CommandStart,Command
from aiogram.types import Message,CallbackQuery
from sqlalchemy import select,func
from app import db
from app.models import User,Image,Channel,Setting,Game,Player,Result
from app.keyboards import home_kb,admin_kb,images_kb,image_item_kb,channels_kb,vote_kb,image_kind_kb
from app.services.game import join,players,set_word,cast_vote
router=Router()
PENDING={}
def owner(uid,config):return uid==config.owner_id
async def paused():
    async with db.Session() as s:
        x=await s.get(Setting,"paused")
        return bool(x and x.value=="1")
async def subscription_ok(bot,uid):
    async with db.Session() as s:chs=list((await s.scalars(select(Channel))).all())
    missing=[]
    for c in chs:
        try:
            m=await bot.get_chat_member(c.chat_id,uid)
            if m.status in ("left","kicked"):missing.append(c)
        except Exception:missing.append(c)
    return missing
async def check_user(message):
    async with db.Session() as s:
        u=await s.scalar(select(User).where(User.telegram_id==message.from_user.id))
        if not u:s.add(User(telegram_id=message.from_user.id,full_name=message.from_user.full_name,username=message.from_user.username))
        await s.commit()
async def stats_text(period):
    now=datetime.utcnow()
    if period=="day":start=now.replace(hour=0,minute=0,second=0,microsecond=0)
    elif period=="week":start=now-timedelta(days=7)
    else:start=None
    async with db.Session() as s:
        uq=select(func.count(User.id))
        gq=select(func.count(Game.id))
        rq=select(func.count(Result.id))
        if start: gq=gq.where(Game.created_at>=start);rq=rq.where(Result.finished_at>=start);uq=uq.where(User.created_at>=start)
        users=await s.scalar(uq);games=await s.scalar(gq);results=list((await s.scalars(select(Result).where(Result.finished_at>=start) if start else select(Result))).all())
        groups=await s.scalar(select(func.count(func.distinct(Game.chat_id))))
        active=await s.scalar(select(func.count(Game.id)).where(Game.status=="active"))
    return f"📊 {'Kunlik' if period=='day' else 'Haftalik' if period=='week' else 'Umumiy'} statistika\n\n👤 Foydalanuvchilar: {users or 0}\n👥 Guruhlar: {groups or 0}\n🎮 O'yinlar: {games or 0}\n🟢 Faol o'yinlar: {active or 0}\n🖼 Oddiy jamoa g'alabasi: {sum(r.winner=='ordinary' for r in results)}\n🕵️ IMPOSTOR g'alabasi: {sum(r.winner=='impostor' for r in results)}"
@router.message(CommandStart(),F.chat.type=="private")
async def start(m:Message,command,config):
    await check_user(m);payload=command.args or ""
    if payload.startswith("join_"):
        if await paused():await m.answer("⏸ Bot vaqtincha to'xtatilgan.");return
        missing=await subscription_ok(m.bot,m.from_user.id)
        if missing:
            txt="📢 O'yinga qo'shilish uchun quyidagi kanallarga obuna bo'ling:\n"
            for c in missing:txt+=f"• {c.title}: {c.link}\n"
            await m.answer(txt);return
        gid=int(payload.split("_",1)[1]);ok,msg=await join(gid,m.from_user);await m.answer(msg)
        if ok:
            from app.services.game import lobby_text,game
            g=await game(gid)
            if g:
                from app.services.game import update_lobby
                await update_lobby(m.bot,gid,config.username)
        return
    if payload.startswith("role_"):
        gid=int(payload.split("_",1)[1])
        async with db.Session() as s:
            g=await s.get(Game,gid)
            p=await s.scalar(select(Player).where(Player.game_id==gid,Player.user_id==m.from_user.id))
            common=await s.get(Image,g.image_id) if g and g.image_id else None
        if not g or not p or not p.role:
            await m.answer("Bu o‘yin uchun rolingiz topilmadi.");return
        if p.role=="impostor":
            await m.answer("🕵️ <b>SIZ IMPOSTORSIZ</b>\nOddiy o‘yinchilardagi rasmni so‘zlardan aniqlashga harakat qiling.",parse_mode="HTML")
        elif common:
            await m.answer_photo(common.file_id,caption="🖼 Siz oddiy o‘yinchisiz. Rasmni diqqat bilan eslab qoling.")
        else:
            await m.answer("Rasm topilmadi. Guruh adminiga murojaat qiling.")
        return
    if payload.startswith("word_"):
        gid=int(payload.split("_",1)[1]);PENDING[m.from_user.id]=("word",gid);await m.answer("✍️ Rasmga aloqador bitta so‘z yuboring.");return
    await m.answer("🎭 IMPOSTOR UZ\nYashirin rasmni toping va IMPOSTORni aniqlang.",reply_markup=home_kb(config.username))
@router.callback_query(F.data=="rules")
async def rules(c:CallbackQuery):
    text = (
        "📖 <b>IMPOSTOR UZ — O‘YIN QOIDALARI</b>\n\n"
        "<b>🎯 Maqsad</b>\nOddiy o‘yinchilar yashirin rasmni biladigan IMPOSTOR(lar)ni aniqlaydi. "
        "IMPOSTOR esa boshqalarning so‘zlaridan rasmni topib, fosh bo‘lmaslikka harakat qiladi.\n\n"
        "<b>1. O‘yinga qo‘shilish</b>\nGuruh admini /game buyrug‘ini yuboradi. Ro‘yxat 3 daqiqa ochiq. "
        "Kamida 3, ko‘pi bilan 100 kishi qatnashadi. Qo‘shilish botning shaxsiy chatida amalga oshadi.\n\n"
        "<b>2. Maxfiy rollar</b>\nOddiy o‘yinchilar bir xil rasmni shaxsiy xabarda oladi. "
        "IMPOSTOR maxsus xabar/rasm oladi, ammo oddiy o‘yinchilardagi rasmni bilmaydi. "
        "Rollarni boshqalarga aytish mumkin emas.\n\n"
        "<b>3. So‘z yuborish</b>\nHar bir tirik ishtirokchi 60 soniyada shaxsiy chatga rasmga aloqador "
        "bitta so‘z yuboradi. Rasm nomini oshkor qilmang. Javob yuborilishi bilan guruhda e’lon qilinadi. Oldingi davralarda ishlatilgan so‘z takrorlansa, bot bu haqda xabar beradi. Hamma javob bersa, davra "
        "darhol yakunlanadi. Vaqt tugasa, javob bermaganlar javobsiz hisoblanadi.\n\n"
        "<b>4. Ovoz berish</b>\nHar bir so‘z yuborilishi bilan guruhda ko‘rinadi. So‘z yuborish vaqti tugagach, ishtirokchilar 45 soniya ichida "
        "guruhdagi tugmalar orqali bir kishiga ovoz beradi. Ovoz maxfiy, bir marta beriladi va "
        "o‘zingizga ovoz berolmaysiz. Hamma ovoz bersa, natija darhol hisoblanadi.\n\n"
        "<b>5. Durang</b>\nEng ko‘p ovoz teng bo‘lsa, faqat teng ovoz olganlar o‘rtasida qayta "
        "ovoz beriladi. Qayta ovozda ham durang bo‘lsa, hech kim chiqarilmaydi.\n\n"
        "<b>6. G‘alaba</b>\nOvozlar va chiqarilgan o‘yinchining roli e’lon qilinadi. Barcha "
        "IMPOSTORlar chiqarilsa — oddiylar yutadi. Tirik IMPOSTORlar soni oddiylar soniga teng "
        "yoki undan ko‘p bo‘lsa — IMPOSTOR yutadi.\n\n"
        "<i>O‘yin davomida guruhdagi mavzuga aloqasiz xabarlar o‘chirilishi mumkin.</i>"
    )
    await c.message.answer(text,parse_mode="HTML")
    await c.answer()
@router.message(Command("admin"),F.chat.type=="private")
async def admin(m:Message,config):
    if not owner(m.from_user.id,config):return
    await m.answer("⚙️ IMPOSTOR UZ — ADMIN PANEL",reply_markup=admin_kb(await paused()))
@router.callback_query(F.data.startswith("admin:"))
async def admin_cb(c:CallbackQuery,config):
    if not owner(c.from_user.id,config):await c.answer("Ruxsat yo'q",show_alert=True);return
    action=c.data.split(":")[1]
    if action=="home":await c.message.edit_text("⚙️ ADMIN PANEL",reply_markup=admin_kb(await paused()))
    elif action=="pause":
        async with db.Session() as s:
            x=await s.get(Setting,"paused")
            if not x:s.add(Setting(key="paused",value="1"))
            else:x.value="0" if x.value=="1" else "1"
            await s.commit()
        await c.message.edit_text("⚙️ ADMIN PANEL",reply_markup=admin_kb(await paused()))
    elif action=="images":await c.message.edit_text("🖼 Rasmlarni boshqarish",reply_markup=images_kb())
    elif action=="channels":await c.message.edit_text("📢 Majburiy obuna kanallari",reply_markup=channels_kb())
    elif action=="stats":
        from aiogram.utils.keyboard import InlineKeyboardBuilder
        b=InlineKeyboardBuilder()
        for title,key in [("Kunlik","day"),("Haftalik","week"),("Umumiy","all")]:b.button(text=title,callback_data="stats:"+key)
        b.adjust(3);await c.message.edit_text("Statistika davrini tanlang:",reply_markup=b.as_markup())
    await c.answer()
@router.callback_query(F.data.startswith("stats:"))
async def stats(c:CallbackQuery,config):
    if not owner(c.from_user.id,config):return
    await c.message.answer(await stats_text(c.data.split(":")[1]));await c.answer()
@router.callback_query(F.data.startswith("image:"))
async def image_cb(c:CallbackQuery,config):
    if not owner(c.from_user.id,config):return
    parts=c.data.split(":");act=parts[1]
    if act=="add":await c.message.edit_text("Rasm turini tanlang:",reply_markup=image_kind_kb())
    elif act=="list":
        async with db.Session() as s:items=list((await s.scalars(select(Image).order_by(Image.id.desc()).limit(30))).all())
        if not items:await c.message.answer("Rasmlar hali yo'q.")
        for x in items:await c.message.answer_photo(x.file_id,caption=f"#{x.id} — {x.title}\nTuri: {x.kind}\nHolati: {'Faol' if x.active else 'Faolsiz'}",reply_markup=image_item_kb(x.id,x.active))
    else:
        iid=int(parts[2])
        async with db.Session() as s:
            x=await s.get(Image,iid)
            if not x:await c.answer("Rasm topilmadi",show_alert=True);return
            if act=="toggle":x.active=not x.active;await s.commit();await c.message.answer("Holat yangilandi.")
            elif act=="delete":await s.delete(x);await s.commit();await c.message.answer("Rasm o'chirildi.")
            elif act=="replace":PENDING[c.from_user.id]=("image_replace",iid);await c.message.answer("Yangi rasmni yuboring.")
            elif act=="rename":PENDING[c.from_user.id]=("image_rename",iid);await c.message.answer("Yangi nomini yuboring.")
    await c.answer()
@router.callback_query(F.data.startswith("imagekind:"))
async def image_kind(c:CallbackQuery,config):
    if not owner(c.from_user.id,config):
        await c.answer("Ruxsat yo‘q",show_alert=True);return
    kind=c.data.split(":",1)[1]
    allowed={"common","lobby","start","impostor","word","vote","elimination","victory_ordinary","victory_impostor"}
    if kind not in allowed:
        await c.answer("Noto‘g‘ri rasm turi",show_alert=True);return
    PENDING[c.from_user.id]=("image_add",0,kind)
    await c.message.answer("Tanlangan tur uchun rasmni yuboring.")
    await c.answer()

@router.callback_query(F.data.startswith("channel:"))
async def channel_cb(c:CallbackQuery,config):
    if not owner(c.from_user.id,config):return
    parts=c.data.split(":");act=parts[1]
    if act=="del":
        cid=int(parts[2])
        async with db.Session() as s:
            x=await s.get(Channel,cid)
            if x:
                await s.delete(x);await s.commit()
        await c.message.answer("Kanal o'chirildi.");await c.answer();return
    if act=="add":
        PENDING[c.from_user.id]=("channel_add",0);await c.message.answer("Kanal username yoki ID sini yuboring (masalan @kanal). Bot kanal admini bo'lishi va kanal public yoki invite havolasi ma'lum bo'lishi kerak.")
    else:
        async with db.Session() as s:chs=list((await s.scalars(select(Channel))).all())
        if not chs:await c.message.answer("Kanallar ulanmagan.")
        for ch in chs:
            from aiogram.utils.keyboard import InlineKeyboardBuilder
            b=InlineKeyboardBuilder();b.button(text="🗑 O'chirish",callback_data=f"channel:del:{ch.id}")
            await c.message.answer(f"{ch.title}\n{ch.link}",reply_markup=b.as_markup())
    await c.answer()
@router.callback_query(F.data.startswith("channel:del:"))
async def channel_del(c:CallbackQuery,config):
    if not owner(c.from_user.id,config):return
    cid=int(c.data.split(":")[2])
    async with db.Session() as s:x=await s.get(Channel,cid); 
    async with db.Session() as s:
        x=await s.get(Channel,cid)
        if x:await s.delete(x);await s.commit()
    await c.message.answer("Kanal o'chirildi.");await c.answer()
@router.callback_query(F.data.startswith("vote:"))
async def vote(c:CallbackQuery):
    parts=c.data.split(":")
    if len(parts)!=3:
        await c.answer("Ovoz tugmasi eskirgan.",show_alert=True);return
    _,gid,target=parts
    from app.services.game import cast_vote
    ok,msg,info=await cast_vote(c.from_user.id,int(gid),int(target),c.bot)
    if not ok:await c.answer(msg,show_alert=True);return
    await c.answer("Ovozingiz maxfiy qabul qilindi.")

@router.message(F.chat.type=="private")
async def private_text(m:Message,config):
    uid=m.from_user.id
    if uid==config.owner_id and uid in PENDING:
        pending=PENDING[uid]
        action,iid=pending[0],pending[1]
        kind=pending[2] if len(pending)>2 else "common"
        if action in ("image_add","image_replace"):
            if not m.photo:await m.answer("Iltimos, rasm yuboring.");return
            fid=m.photo[-1].file_id
            async with db.Session() as s:
                if action=="image_add":s.add(Image(file_id=fid,title="Rasm",kind=kind))
                else:
                    x=await s.get(Image,iid)
                    if x:x.file_id=fid
                await s.commit()
            PENDING.pop(uid,None);await m.answer("✅ Rasm saqlandi.");return
        if action=="image_rename":
            async with db.Session() as s:x=await s.get(Image,iid); 
            async with db.Session() as s:
                x=await s.get(Image,iid)
                if x:x.title=(m.text or "Rasm")[:100];await s.commit()
            PENDING.pop(uid,None);await m.answer("Nom yangilandi.");return
        if action=="channel_add":
            raw=(m.text or "").strip()
            try:
                ch=await m.bot.get_chat(raw)
                me=await m.bot.get_me();member=await m.bot.get_chat_member(ch.id,me.id)
                if member.status not in ("administrator","creator"):raise ValueError()
                link=ch.invite_link or (f"https://t.me/{ch.username}" if ch.username else "")
                if not link:link=await m.bot.export_chat_invite_link(ch.id)
                async with db.Session() as s:
                    old=await s.scalar(select(Channel).where(Channel.chat_id==ch.id))
                    if old:old.title=ch.title or raw;old.link=link
                    else:s.add(Channel(chat_id=ch.id,title=ch.title or raw,link=link))
                    await s.commit()
                PENDING.pop(uid,None);await m.answer("✅ Kanal ulandi.")
            except Exception:await m.answer("Kanal topilmadi yoki bot admin emas. Kanal ID/username ni tekshiring.")
            return
    if uid in PENDING and PENDING[uid][0]=="word":
        _,gid=PENDING[uid];ok,msg=await set_word(uid,gid,(m.text or "").strip(),m.bot);await m.answer(msg)
        if ok or msg.startswith("Bu davra yopilgan"):
            PENDING.pop(uid,None)
        return
    await m.answer("Menyu:",reply_markup=home_kb(config.username))
