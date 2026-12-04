import asyncio
import os
import secrets

from aiogram import Bot, Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web
from sqlalchemy import update

from app.config import load_config
from app import db
from app.models import Game
from app.handlers import private, group


async def run_polling(bot: Bot, dp: Dispatcher):
    """Local development fallback: use polling when not hosted on Render."""
    await dp.start_polling(bot)


async def run_webhook(bot: Bot, dp: Dispatcher):
    """Render Web Service entrypoint using Telegram webhooks."""
    hostname = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if not hostname:
        raise RuntimeError("RENDER_EXTERNAL_HOSTNAME topilmadi.")

    port = int(os.getenv("PORT", "10000"))
    webhook_secret = os.getenv("WEBHOOK_SECRET", "").strip() or secrets.token_urlsafe(32)
    webhook_path = f"/telegram/{secrets.token_urlsafe(24)}"
    webhook_url = f"https://{hostname}{webhook_path}"

    app = web.Application()
    app.router.add_get("/", lambda request: web.json_response({"status": "ok", "service": "IMPOSTER UZ"}))
    SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=webhook_secret,
    ).register(app, path=webhook_path)
    setup_application(app, dp, bot=bot)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=port)
    await site.start()

    try:
        await bot.set_webhook(
            url=webhook_url,
            secret_token=webhook_secret,
            allowed_updates=dp.resolve_used_update_types(),
            drop_pending_updates=False,
        )
        print(f"IMPOSTER UZ webhook server started on port {port}")
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


async def main():
    cfg = load_config()
    db.configure(cfg.database_url)
    await db.init_db()

    # Preserve the project's existing restart behavior for interrupted games.
    async with db.Session() as session:
        await session.execute(
            update(Game)
            .where(Game.status.in_(["lobby", "active"]))
            .values(status="interrupted", phase="interrupted")
        )
        await session.commit()

    bot = Bot(cfg.token)
    dp = Dispatcher()
    dp["config"] = cfg
    dp.include_router(group.router)
    dp.include_router(private.router)

    try:
        if os.getenv("RENDER_EXTERNAL_HOSTNAME"):
            await run_webhook(bot, dp)
        else:
            await run_polling(bot, dp)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
