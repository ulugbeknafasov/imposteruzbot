import asyncio
import json
import random
from datetime import datetime
from html import escape

from sqlalchemy import select, func
from aiogram import Bot
from aiogram.types import ChatPermissions

from app import db
from app.models import Game, Player, Image, Result, WordHistory

TASKS = {}          # one timer per game
LOCKS = {}          # short critical sections only


def lock_for(gid):
    return LOCKS.setdefault(gid, asyncio.Lock())


def _cancel_timer(gid):
    task = TASKS.pop(gid, None)
    if task and task is not asyncio.current_task() and not task.done():
        task.cancel()


def _schedule(gid, coro):
    _cancel_timer(gid)
    TASKS[gid] = asyncio.create_task(coro)


def profile(name, uid):
    return f'<a href="tg://user?id={uid}">{escape(name or "Ishtirokchi")}</a>'


async def game(gid):
    async with db.Session() as s:
        return await s.get(Game, gid)


async def players(gid, alive=False):
    async with db.Session() as s:
        q = select(Player).where(Player.game_id == gid).order_by(Player.id)
        if alive:
            q = q.where(Player.alive.is_(True))
        return list((await s.scalars(q)).all())


async def lobby_text(gid, remaining=None):
    ps = await players(gid)
    lines = [f"{i + 1}. {profile(p.name, p.user_id)}" for i, p in enumerate(ps)]
    return (
        "🎭 <b>IMPOSTER UZ</b>\n\n"
        "O‘yinchilar ro‘yxatga olinmoqda!\n\n"
        + "\n".join(lines)
    )


async def open_lobby(chat_id, creator):
    async with db.Session() as s:
        old = await s.scalar(select(Game).where(
            Game.chat_id == chat_id,
            Game.status.in_(["lobby", "active"])
        ))
        if old:
            return None
        g = Game(chat_id=chat_id, creator_id=creator)
        s.add(g)
        await s.commit()
        await s.refresh(g)
        return g.id


async def join(gid, user):
    async with lock_for(gid):
        async with db.Session() as s:
            g = await s.get(Game, gid)
            if not g or g.status != "lobby":
                return False, "Ro‘yxatdan o‘tish yopilgan."
            n = await s.scalar(select(func.count(Player.id)).where(Player.game_id == gid))
            if n >= 100:
                return False, "O‘yinchilar soni 100 taga yetdi."
            p = await s.scalar(select(Player).where(
                Player.game_id == gid, Player.user_id == user.id
            ))
            if p:
                return False, "Siz allaqachon qo‘shilgansiz."
            s.add(Player(game_id=gid, user_id=user.id, name=user.full_name))
            await s.commit()
    return True, "✅ O‘yinga muvaffaqiyatli qo‘shildingiz."


async def update_lobby(bot, gid, username, remaining=None):
    g = await game(gid)
    if not g or not g.lobby_message_id or g.status != "lobby":
        return
    from app.keyboards import join_kb
    try:
        caption = await lobby_text(gid)
        keyboard = join_kb(f"https://t.me/{username}?start=join_{gid}")
        async with db.Session() as s:
            lobby_image = await s.scalar(select(Image).where(
                Image.active.is_(True), Image.kind == "lobby"
            ).order_by(Image.id.desc()))
            has_lobby_image = bool(lobby_image)
        if has_lobby_image:
            await bot.edit_message_caption(
                chat_id=g.chat_id,
                message_id=g.lobby_message_id,
                caption=caption,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
        else:
            await bot.edit_message_text(
                text=caption,
                chat_id=g.chat_id,
                message_id=g.lobby_message_id,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
    except Exception as e:
        if "message is not modified" not in str(e).lower():
            print(f"[lobby update {gid}] {e}")


async def lobby_timer(bot, gid, username, seconds=180):
    async def run():
        try:
            await asyncio.sleep(seconds)
            await start_game(bot, gid)
        except asyncio.CancelledError:
            pass
        finally:
            if TASKS.get(gid) is asyncio.current_task():
                TASKS.pop(gid, None)
    _schedule(gid, run())


async def lock_chat(bot, gid, chat_id):
    chat = await bot.get_chat(chat_id)
    perms = chat.permissions
    raw = {k: getattr(perms, k, None) for k in ChatPermissions.model_fields} if perms else {}
    async with db.Session() as s:
        g = await s.get(Game, gid)
        if g:
            g.saved_permissions = json.dumps(raw)
            await s.commit()
    # Group messages are cleaned up by the group handler; chat permissions are preserved.


async def unlock_chat(bot, g):
    try:
        raw = json.loads(g.saved_permissions or "{}")
        if raw:
            await bot.set_chat_permissions(
                g.chat_id,
                ChatPermissions(**{k: v for k, v in raw.items() if v is not None})
            )
    except Exception as e:
        print(f"[unlock chat {g.chat_id}] {e}")




async def _send_stage(bot, chat_id, kind, text, **kwargs):
    """Send an admin-configured stage image with its caption, or plain text fallback."""
    async with db.Session() as s:
        img = await s.scalar(select(Image).where(
            Image.active.is_(True), Image.kind == kind
        ).order_by(Image.id.desc()))
        file_id = img.file_id if img else None
    if file_id:
        return await bot.send_photo(chat_id, file_id, caption=text, **kwargs)
    return await bot.send_message(chat_id, text, **kwargs)

async def _get_image_for_kind(s, kind):
    # Older databases/files without a kind are treated as ordinary image pool.
    if kind == "common":
        rows = list((await s.scalars(select(Image).where(
            Image.active.is_(True), Image.kind == "common"
        ))).all())
        return random.choice(rows) if rows else None
    rows = list((await s.scalars(select(Image).where(
        Image.active.is_(True), Image.kind == kind
    ))).all())
    return random.choice(rows) if rows else None


async def start_game(bot, gid):
    async with lock_for(gid):
        async with db.Session() as s:
            g = await s.get(Game, gid)
            if not g or g.status != "lobby":
                return
            ps = list((await s.scalars(
                select(Player).where(Player.game_id == gid).order_by(Player.id)
            )).all())
            if len(ps) < 3:
                g.status = "cancelled"
                g.phase = "cancelled"
                chat = g.chat_id
                await s.commit()
                fail = "❌ O‘yinni boshlash uchun kamida 3 ishtirokchi kerak."
                chosen = None
            else:
                common = await _get_image_for_kind(s, "common")
                if not common:
                    g.status = "cancelled"
                    g.phase = "cancelled"
                    chat = g.chat_id
                    await s.commit()
                    fail = "❌ Admin panelga kamida bitta faol umumiy rasm yuklang."
                    chosen = None
                else:
                    impostor_img = await _get_image_for_kind(s, "impostor")
                    chosen = {
                        p.user_id for p in random.sample(ps, (len(ps) - 3) // 2 + 1)
                    }
                    g.image_id = common.id
                    g.status = "active"
                    g.phase = "reveal"
                    g.round_no = 1
                    chat = g.chat_id
                    common_fid = common.file_id
                    impostor_fid = impostor_img.file_id if impostor_img else None
                    for p in ps:
                        p.role = "impostor" if p.user_id in chosen else "ordinary"
                    await s.commit()
                    fail = None

    # No lock is held during Telegram calls, sleeps, or phase transitions.
    if fail:
        await bot.send_message(chat, fail)
        return
    me = await bot.get_me()
    from app.keyboards import action_kb
    await bot.send_message(
        chat,
        "🎭 <b>IMPOSTER UZ</b>\n\n"
        "O‘yin 30 soniyadan keyin boshlanadi!\n\n"
        "• O‘z rolingizni sir saqlang.\n"
        "• Rasmni boshqalarga ko‘rsatmang.\n"
        "• So‘zlarni diqqat bilan tanlang.\n"
        "• IMPOSTERni aniqlashga harakat qiling.",
        parse_mode="HTML",
        reply_markup=action_kb(
            f"https://t.me/{me.username}?start=role_{gid}", "👁️ Rolni ko‘rish"
        )
    )
    # Rollarni ogohlantirish xabari yuborilishi bilan darhol shaxsiy chatlarga yetkazamiz.
    delivered = 0
    for p in ps:
        try:
            if p.user_id in chosen:
                if impostor_fid:
                    await bot.send_photo(
                        p.user_id, impostor_fid,
                        caption="🕵️ <b>SIZ IMPOSTERSIZ</b>\nBu sizning maxsus maxfiy rasmingiz.",
                        parse_mode="HTML"
                    )
                else:
                    await bot.send_message(
                        p.user_id,
                        "🕵️ <b>SIZ IMPOSTERSIZ</b>\nOddiy o‘yinchilarda rasm bor. Ularning so‘zlaridan rasmni aniqlashga harakat qiling.",
                        parse_mode="HTML"
                    )
            else:
                await bot.send_photo(
                    p.user_id, common_fid,
                    caption="🖼 Siz oddiy o‘yinchisiz. Rasmni diqqat bilan eslab qoling."
                )
            delivered += 1
        except Exception as e:
            print(f"[role delivery {p.user_id}] {e}")
            async with db.Session() as s:
                x = await s.scalar(select(Player).where(
                    Player.game_id == gid, Player.user_id == p.user_id
                ))
                if x:
                    x.alive = False
                    await s.commit()

    await asyncio.sleep(20)
    current = await game(gid)
    if not current or current.status != "active" or current.phase != "reveal":
        return
    try:
        await lock_chat(bot, gid, chat)
    except Exception as e:
        print(f"[lock chat {chat}] {e}")

    await word_phase(bot, gid)


async def word_phase(bot, gid):
    async with lock_for(gid):
        async with db.Session() as s:
            g = await s.get(Game, gid)
            if not g or g.status != "active":
                return
            alive = list((await s.scalars(select(Player).where(
                Player.game_id == gid, Player.alive.is_(True)
            ))).all())
            if len(alive) < 2:
                chat = g.chat_id
                phase_started = False
            else:
                g.phase = "word"
                for p in alive:
                    p.word = None
                    p.voted = False
                    p.vote_target = None
                chat = g.chat_id
                round_no = g.round_no
                phase_started = True
                await s.commit()
    if not phase_started:
        await _check_winner(bot, gid)
        return

    me = await bot.get_me()
    from app.keyboards import action_kb
    await _send_stage(
        bot, chat, "word",
        f"📝 <b>{round_no}-DAVRA — SO‘Z YUBORISH</b>\n"
        "60 soniya ichida shaxsiy chatda rasmga aloqador bitta so‘z yuboring.\n\n"
        "Rasm nomini yoki asosiy mazmunini oshkor qilmang. Oldingi davralardagi so‘zlarga e’tibor bering.",
        parse_mode="HTML",
        reply_markup=action_kb(
            f"https://t.me/{me.username}?start=word_{gid}", "✍️ So‘z yuborish"
        )
    )
    _schedule(gid, _word_timer(bot, gid))


async def _word_timer(bot, gid):
    try:
        await asyncio.sleep(45)
        g = await game(gid)
        if not g or g.status != "active" or g.phase != "word":
            return
        warning = await bot.send_message(
            g.chat_id, "⏳ So‘z yuborish yakunlanishiga 15 soniya qoldi."
        )
        await asyncio.sleep(15)
        try:
            await bot.delete_message(g.chat_id, warning.message_id)
        except Exception:
            pass
        await publish_words(bot, gid)
    except asyncio.CancelledError:
        pass
    finally:
        if TASKS.get(gid) is asyncio.current_task():
            TASKS.pop(gid, None)


async def publish_words(bot, gid):
    """Close the 60-second word phase, report missing answers, then start voting."""
    async with lock_for(gid):
        async with db.Session() as s:
            g = await s.get(Game, gid)
            if not g or g.status != "active" or g.phase != "word":
                return
            ps = list((await s.scalars(select(Player).where(
                Player.game_id == gid, Player.alive.is_(True)
            ).order_by(Player.id))).all())
            chat = g.chat_id
            g.phase = "transition_vote"
            await s.commit()
        _cancel_timer(gid)

    missing = [p for p in ps if not p.word]
    if missing:
        lines = ["⏱ <b>SO‘Z YUBORISH YAKUNLANDI</b>"]
        lines.extend(f"❌ {profile(p.name, p.user_id)} — Javob bermadi" for p in missing)
        await bot.send_message(chat, "\\n".join(lines), parse_mode="HTML")
    await begin_vote(bot, gid)


async def begin_vote(bot, gid, runoff_ids=None):
    async with lock_for(gid):
        async with db.Session() as s:
            g = await s.get(Game, gid)
            if not g or g.status != "active" or g.phase not in (
                "transition_vote", "word", "vote", "runoff", "tie"
            ):
                return
            ps = list((await s.scalars(select(Player).where(
                Player.game_id == gid, Player.alive.is_(True)
            ).order_by(Player.id))).all())
            if len(ps) < 2:
                chat = g.chat_id
                no_vote = True
            else:
                no_vote = False
                g.phase = "runoff" if runoff_ids else "vote"
                g.runoff_candidates = json.dumps(sorted(runoff_ids)) if runoff_ids else None
                for p in ps:
                    p.voted = False
                    p.vote_target = None
                chat = g.chat_id
                round_no = g.round_no
                await s.commit()
        if no_vote:
            _cancel_timer(gid)
    if no_vote:
        await _check_winner(bot, gid)
        return

    from app.keyboards import group_vote_kb
    eligible = [p for p in ps if runoff_ids is None or p.user_id in runoff_ids]
    title = "⚖️ <b>QAYTA OVOZ BERISH</b>" if runoff_ids else f"🗳 <b>{round_no}-DAVRA — OVOZ BERISH</b>"
    await _send_stage(
        bot, chat, "vote",
        title + "\n45 soniya. Ovozlar maxfiy. O‘zingizga ovoz bera olmaysiz.",
        reply_markup=group_vote_kb(gid, eligible),
        parse_mode="HTML"
    )
    _schedule(gid, _vote_timer(bot, gid))


async def _vote_timer(bot, gid):
    try:
        await asyncio.sleep(30)
        g = await game(gid)
        if not g or g.status != "active" or g.phase not in ("vote", "runoff"):
            return
        warning = await bot.send_message(
            g.chat_id, "⏳ Ovoz berish tugashiga 15 soniya qoldi."
        )
        await asyncio.sleep(15)
        try:
            await bot.delete_message(g.chat_id, warning.message_id)
        except Exception:
            pass
        await finish_vote(bot, gid)
    except asyncio.CancelledError:
        pass
    finally:
        if TASKS.get(gid) is asyncio.current_task():
            TASKS.pop(gid, None)


async def finish_vote(bot, gid):
    async with lock_for(gid):
        async with db.Session() as s:
            g = await s.get(Game, gid)
            if not g or g.status != "active" or g.phase not in ("vote", "runoff"):
                return
            ps = list((await s.scalars(select(Player).where(
                Player.game_id == gid, Player.alive.is_(True)
            ).order_by(Player.id))).all())
            counts = {}
            for p in ps:
                if p.voted and p.vote_target:
                    counts[p.vote_target] = counts.get(p.vote_target, 0) + 1
            phase = g.phase
            chat = g.chat_id
            top = max(counts.values()) if counts else 0
            tied = [uid for uid, count in counts.items() if count == top] if top else []
            victim = None
            if len(tied) == 1:
                victim = next((p for p in ps if p.user_id == tied[0]), None)
                if victim:
                    victim.alive = False
            g.phase = "resolving"
            await s.commit()
        _cancel_timer(gid)

    if len(tied) > 1 and phase == "vote":
        async with db.Session() as s:
            g = await s.get(Game, gid)
            if not g or g.status != "active" or g.phase != "resolving":
                return
            g.phase = "tie"
            await s.commit()
        await bot.send_message(
            chat, "⚖️ Ovozlar teng. Faqat teng ovoz olgan nomzodlar o‘rtasida qayta ovoz beriladi."
        )
        await begin_vote(bot, gid, set(tied))
        return

    await resolve(bot, gid, chat, victim, counts, ps, phase)


async def resolve(bot, gid, chat, victim, counts, ps, phase):
    lines = ["📊 <b>OVOZ NATIJALARI</b>"]
    for p in ps:
        if p.voted and p.vote_target:
            target = next((x for x in ps if x.user_id == p.vote_target), None)
            if target:
                lines.append(f"{profile(p.name, p.user_id)} → {profile(target.name, target.user_id)}")
    lines.append("")
    for uid, count in sorted(counts.items(), key=lambda x: (-x[1], x[0])):
        target = next((x for x in ps if x.user_id == uid), None)
        if target:
            lines.append(f"{profile(target.name, target.user_id)}: {count} ovoz")
    if victim:
        lines.append(f"\n🚪 Chiqarildi: {profile(victim.name, victim.user_id)}")
        lines.append("Roli: <b>" + ("IMPOSTER" if victim.role == "impostor" else "Oddiy o‘yinchi") + "</b>")
    else:
        lines.append("\n🤝 Hech kim chiqarilmadi. Keyingi davra boshlanadi.")
    if victim:
        await _send_stage(bot, chat, "elimination", "\n".join(lines), parse_mode="HTML")
    else:
        await bot.send_message(chat, "\n".join(lines), parse_mode="HTML")
    await _check_winner(bot, gid)


async def _check_winner(bot, gid):
    alive = await players(gid, True)
    impostors = sum(p.role == "impostor" for p in alive)
    ordinary = len(alive) - impostors
    if impostors == 0:
        await end_game(bot, gid, "ordinary")
        return
    if impostors >= ordinary:
        await end_game(bot, gid, "impostor")
        return
    async with db.Session() as s:
        g = await s.get(Game, gid)
        if not g or g.status != "active":
            return
        g.round_no += 1
        await s.commit()
    await word_phase(bot, gid)


async def end_game(bot, gid, winner):
    _cancel_timer(gid)
    async with lock_for(gid):
        async with db.Session() as s:
            g = await s.get(Game, gid)
            if not g or g.status != "active":
                return
            chat = g.chat_id
            g.status = "finished"
            g.phase = "finished"
            g.ended_at = datetime.utcnow()
            exists = await s.scalar(select(Result.id).where(Result.game_id == gid))
            if not exists:
                s.add(Result(game_id=gid, chat_id=chat, winner=winner))
            await s.commit()
    await unlock_chat(bot, g)
    ps = await players(gid)
    impostors = [p for p in ps if p.role == "impostor"]
    ordinary = [p for p in ps if p.role != "impostor"]
    title = (
        "🏆 <b>TINCH AHOLI G‘ALABA QOZONDI!</b> 🛡️"
        if winner == "ordinary"
        else "🏆 <b>IMPOSTER G‘ALABA QOZONDI!</b> 🎭"
    )
    lines = [title]
    if winner == "impostor":
        lines.extend(["", *[
            f"{profile(p.name, p.user_id)}: Imposter" for p in impostors
        ], "", "<b>Qolgan o‘yinchilar:</b>"])
        lines.extend(f"{profile(p.name, p.user_id)}: Oddiy" for p in ordinary)
    else:
        lines.extend(["", *[
            f"{profile(p.name, p.user_id)}: Oddiy" for p in ordinary
        ], "", "<b>Imposterlar:</b>"])
        lines.extend(f"{profile(p.name, p.user_id)}: Imposter" for p in impostors)
    kind = "victory_ordinary" if winner == "ordinary" else "victory_impostor"
    await _send_stage(bot, chat, kind, "\n".join(lines), parse_mode="HTML")

async def set_word(uid, gid, word, bot=None):
    word = word.strip()
    if not word or len(word.split()) != 1 or len(word) > 16:
        return False, "Faqat bitta so‘z yuboring."
    all_done = False
    announcement = None
    repeated = None
    async with lock_for(gid):
        async with db.Session() as s:
            g = await s.get(Game, gid)
            p = await s.scalar(select(Player).where(
                Player.game_id == gid, Player.user_id == uid
            ))
            if not g or g.status != "active" or g.phase != "word" or not p or not p.alive:
                return False, "Bu davra yopilgan."
            if p.word:
                return False, "Javobingiz avval qabul qilingan."

            # Compare only with earlier rounds, never with answers from this round.
            history = list((await s.scalars(select(WordHistory).where(
                WordHistory.game_id == gid,
                WordHistory.round_no < g.round_no,
                WordHistory.user_id != uid
            ).order_by(WordHistory.round_no.desc(), WordHistory.id.desc()))).all())
            normalized = word.casefold()
            previous = next((h for h in history if h.word.casefold() == normalized), None)

            p.word = word
            s.add(WordHistory(
                game_id=gid, player_id=p.id, user_id=p.user_id,
                player_name=p.name, round_no=g.round_no, word=word
            ))
            announcement = (p.name, p.user_id, word)
            if previous:
                repeated = (p.name, p.user_id, previous.player_name, previous.user_id, word)
            await s.commit()
            pending = await s.scalar(select(Player.id).where(
                Player.game_id == gid,
                Player.alive.is_(True),
                Player.word.is_(None)
            ).limit(1))
            all_done = pending is None

    # Each answer is posted immediately; no need to wait for other players.
    if bot and announcement:
        name, player_id, answer = announcement
        await bot.send_message(
            g.chat_id, f"📝 {profile(name, player_id)}: {escape(answer)}",
            parse_mode="HTML"
        )
        if repeated:
            new_name, new_id, old_name, old_id, repeated_word = repeated
            await bot.send_message(
                g.chat_id,
                "⚠️ <b>SO‘Z TAKRORLANDI!</b>\n"
                f"{profile(new_name, new_id)} {profile(old_name, old_id)} ishlatgan "
                f"«{escape(repeated_word)}» so‘zini takrorladi!\n"
                "🕵️ Bu holat shubha uyg‘otishi mumkin...",
                parse_mode="HTML"
            )
    return True, "✅ So‘zingiz qabul qilindi."


async def cast_vote(uid, gid, target, bot=None):
    all_done = False
    async with lock_for(gid):
        async with db.Session() as s:
            g = await s.get(Game, gid)
            v = await s.scalar(select(Player).where(
                Player.game_id == gid, Player.user_id == uid
            ))
            t = await s.scalar(select(Player).where(
                Player.game_id == gid, Player.user_id == target
            ))
            if not g or g.status != "active" or g.phase not in ("vote", "runoff") or not v or not v.alive or not t or not t.alive:
                return False, "Ovoz berish yopilgan.", None
            if g.phase == "runoff":
                allowed = set(json.loads(g.runoff_candidates or "[]"))
                if target not in allowed:
                    return False, "Faqat teng ovoz olgan nomzodlardan birini tanlang.", None
            if uid == target:
                return False, "O‘zingizga ovoz bera olmaysiz.", None
            if v.voted:
                return False, "Siz allaqachon ovoz bergansiz.", None
            v.voted = True
            v.vote_target = target
            info = (v.name, t.name, g.chat_id)
            await s.commit()
            pending = await s.scalar(select(Player.id).where(
                Player.game_id == gid,
                Player.alive.is_(True),
                Player.voted.is_(False)
            ).limit(1))
            all_done = pending is None
    if all_done and bot:
        await finish_vote(bot, gid)
    return True, "Ovoz qabul qilindi.", info
