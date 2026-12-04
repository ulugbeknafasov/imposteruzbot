from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.models import Base
engine=None
Session=None

def configure(url):
    global engine,Session
    engine=create_async_engine(url,echo=False)
    Session=async_sessionmaker(engine,expire_on_commit=False)

async def init_db():
    async with engine.begin() as c:
        await c.run_sync(Base.metadata.create_all)
        # Backward-compatible SQLite migration for existing installations.
        if engine.url.get_backend_name() == "sqlite":
            cols = await c.exec_driver_sql("PRAGMA table_info(games)")
            names = {row[1] for row in cols.fetchall()}
            if "lobby_message_id" not in names:
                await c.exec_driver_sql("ALTER TABLE games ADD COLUMN lobby_message_id BIGINT")
            if "runoff_candidates" not in names:
                await c.exec_driver_sql("ALTER TABLE games ADD COLUMN runoff_candidates TEXT")
            image_cols = await c.exec_driver_sql("PRAGMA table_info(images)")
            image_names = {row[1] for row in image_cols.fetchall()}
            if "kind" not in image_names:
                await c.exec_driver_sql("ALTER TABLE images ADD COLUMN kind VARCHAR(32) NOT NULL DEFAULT 'common'")
