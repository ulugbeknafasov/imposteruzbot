from datetime import datetime
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__="users"
    id: Mapped[int]=mapped_column(primary_key=True)
    telegram_id: Mapped[int]=mapped_column(BigInteger,unique=True,index=True)
    full_name: Mapped[str]=mapped_column(String(255))
    username: Mapped[str|None]=mapped_column(String(64),nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Image(Base):
    __tablename__="images"
    id: Mapped[int]=mapped_column(primary_key=True)
    file_id: Mapped[str]=mapped_column(Text)
    title: Mapped[str]=mapped_column(String(100),default="Rasm")
    kind: Mapped[str]=mapped_column(String(32),default="common")
    active: Mapped[bool]=mapped_column(Boolean,default=True)
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Channel(Base):
    __tablename__="channels"
    id: Mapped[int]=mapped_column(primary_key=True)
    chat_id: Mapped[int]=mapped_column(BigInteger,unique=True)
    title: Mapped[str]=mapped_column(String(255))
    link: Mapped[str]=mapped_column(Text)
class Setting(Base):
    __tablename__="settings"
    key: Mapped[str]=mapped_column(String(50),primary_key=True)
    value: Mapped[str]=mapped_column(Text)
class Game(Base):
    __tablename__="games"
    id: Mapped[int]=mapped_column(primary_key=True)
    chat_id: Mapped[int]=mapped_column(BigInteger,index=True)
    creator_id: Mapped[int]=mapped_column(BigInteger)
    status: Mapped[str]=mapped_column(String(20),default="lobby",index=True)
    phase: Mapped[str]=mapped_column(String(20),default="lobby")
    image_id: Mapped[int|None]=mapped_column(ForeignKey("images.id"),nullable=True)
    round_no: Mapped[int]=mapped_column(Integer,default=0)
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
    ended_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    saved_permissions: Mapped[str|None]=mapped_column(Text,nullable=True)
    lobby_message_id: Mapped[int|None]=mapped_column(BigInteger,nullable=True)
    runoff_candidates: Mapped[str|None]=mapped_column(Text,nullable=True)
class Player(Base):
    __tablename__="players"
    id: Mapped[int]=mapped_column(primary_key=True)
    game_id: Mapped[int]=mapped_column(ForeignKey("games.id"),index=True)
    user_id: Mapped[int]=mapped_column(BigInteger)
    name: Mapped[str]=mapped_column(String(255))
    role: Mapped[str|None]=mapped_column(String(20),nullable=True)
    alive: Mapped[bool]=mapped_column(Boolean,default=True)
    word: Mapped[str|None]=mapped_column(String(16),nullable=True)
    voted: Mapped[bool]=mapped_column(Boolean,default=False)
    vote_target: Mapped[int|None]=mapped_column(BigInteger,nullable=True)
    __table_args__=(UniqueConstraint("game_id","user_id"),)
class Result(Base):
    __tablename__="results"
    id: Mapped[int]=mapped_column(primary_key=True)
    game_id: Mapped[int]=mapped_column(Integer,unique=True)
    chat_id: Mapped[int]=mapped_column(BigInteger)
    winner: Mapped[str]=mapped_column(String(20))
    finished_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)


class WordHistory(Base):
    __tablename__="word_history"
    id: Mapped[int]=mapped_column(primary_key=True)
    game_id: Mapped[int]=mapped_column(ForeignKey("games.id"),index=True)
    player_id: Mapped[int]=mapped_column(ForeignKey("players.id"),index=True)
    user_id: Mapped[int]=mapped_column(BigInteger,index=True)
    player_name: Mapped[str]=mapped_column(String(255))
    round_no: Mapped[int]=mapped_column(Integer)
    word: Mapped[str]=mapped_column(String(64))
