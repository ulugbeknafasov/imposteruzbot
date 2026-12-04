from aiogram.types import InlineKeyboardMarkup,InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def home_kb(username):
    return InlineKeyboardMarkup(inline_keyboard=[
      [InlineKeyboardButton(text="📖 O'yin qoidalari",callback_data="rules")],
      [InlineKeyboardButton(text="➕ Guruhga qo'shish",url=f"https://t.me/{username}?startgroup=true")]
    ])
def admin_kb(paused):
    b=InlineKeyboardBuilder()
    for t,d in [("📊 Statistika","stats"),("🖼 Rasmlar","images"),("📢 Kanallar","channels"),(("▶️ Botni davom ettirish" if paused else "⏸ Botni to'xtatish"),"pause")]:
        b.button(text=t,callback_data="admin:"+d)
    b.adjust(1); return b.as_markup()
def image_kind_kb():
    kinds = [
        ("🖼 Umumiy o‘yin rasmi", "common"),
        ("📋 Ro‘yxat (lobby)", "lobby"),
        ("🎭 O‘yin boshlanishi", "start"),
        ("🕵️ Imposter maxsus rasmi", "impostor"),
        ("📝 So‘z davrasi", "word"),
        ("🗳 Ovoz berish", "vote"),
        ("🚪 O‘yindan chiqarish", "elimination"),
        ("🏆 Oddiylar g‘alabasi", "victory_ordinary"),
        ("🕵️ Imposter g‘alabasi", "victory_impostor"),
    ]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=label, callback_data=f"imagekind:{kind}")]
        for label, kind in kinds
    ] + [[InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin:images")]])


def images_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
      [InlineKeyboardButton(text="➕ Rasm qo'shish",callback_data="image:add")],
      [InlineKeyboardButton(text="📋 Rasmlar ro'yxati",callback_data="image:list")],
      [InlineKeyboardButton(text="⬅️ Orqaga",callback_data="admin:home")]])
def image_item_kb(i,active):
    return InlineKeyboardMarkup(inline_keyboard=[
      [InlineKeyboardButton(text="🔄 Almashtirish",callback_data=f"image:replace:{i}")],
      [InlineKeyboardButton(text="✏️ Nomini o'zgartirish",callback_data=f"image:rename:{i}")],
      [InlineKeyboardButton(text=("⛔ Faolsizlantirish" if active else "♻️ Faollashtirish"),callback_data=f"image:toggle:{i}")],
      [InlineKeyboardButton(text="🗑 O'chirish",callback_data=f"image:delete:{i}")]])
def channels_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
      [InlineKeyboardButton(text="➕ Kanal qo'shish",callback_data="channel:add")],
      [InlineKeyboardButton(text="📋 Kanallar ro'yxati",callback_data="channel:list")],
      [InlineKeyboardButton(text="⬅️ Orqaga",callback_data="admin:home")]])
def join_kb(url):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎮 O'yinga qo'shilish",url=url)]])
def action_kb(url,label):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label,url=url)]])
def vote_kb(game_id,players):
    b=InlineKeyboardBuilder()
    for p in players: b.button(text=p.name[:60],callback_data=f"vote:{game_id}:{p.user_id}")
    b.adjust(1); return b.as_markup()
def tie_kb(game_id,ids):
    b=InlineKeyboardBuilder()
    for uid in ids: b.button(text=f"Nomzod {uid}",callback_data=f"tie:{game_id}:{uid}")
    b.button(text="Qayta ovoz berish",callback_data=f"tieagain:{game_id}")
    b.adjust(1); return b.as_markup()


def group_vote_kb(game_id, candidates, voter_ids=None):
    b=InlineKeyboardBuilder()
    for p in candidates:
        b.button(text=p.name[:30],callback_data=f"vote:{game_id}:{p.user_id}")
    b.adjust(3)
    return b.as_markup()
