# IMPOSTER UZ — Telegram group game bot

Python 3.11+ / aiogram 3 / SQLite.

## Windows'da o'rnatish
1. ZIP arxivni alohida papkaga oching.
2. PowerShell'da loyiha papkasiga kiring.
3. Quyidagilarni bajaring:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

4. `.env` faylida `BOT_TOKEN`, `OWNER_ID`, `BOT_USERNAME` qiymatlarini kiriting.
5. `python -m app.main` bilan ishga tushiring.

Agar PowerShell virtual muhitni faollashtirishni bloklasa:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
So'ng terminalni qayta oching.

## Telegram sozlamalari
- Botni guruhga qo'shing va administrator qiling.
- `Delete messages` huquqini yoqing.
- BotFather'da `/setprivacy` → bot → `Disable`.
- Botga shaxsiy chatda avval `/start` yuboring.
- Bot egasi `/admin` orqali rasm va majburiy obuna kanallarini boshqaradi.
- Guruh buyruqlari: `/game`, `/start` (ro'yxatni erta yopish), `/extend`, `/stop`.

## O'yin qoidalari
- O'yin boshlanishidan oldin guruhga qisqa eslatma yuboriladi va 30 soniyadan keyin o'yin boshlanadi.
- Ro'yxatdan o'tish: 180 soniya, 3–100 o'yinchi.
- `/extend`: ro'yxatga yana 60 soniya beradi.
- Rollar tasodifiy tarqatiladi. Impostorlar soni: `(o'yinchilar - 3) // 2 + 1`.
- Oddiy o'yinchilarga umumiy rasm shaxsiy xabarda yuboriladi. Impostorga maxsus rasm yuklangan bo'lsa, u yuboriladi; bo'lmasa maxsus matn yuboriladi.
- So'z davrasi: 60 soniya. Ishtirokchi so'z yuborishi bilan guruhga darhol e'lon qilinadi. Javob bermaganlar vaqt tugaganda e'lon qilinmaydi. Oldingi davralardagi so'z takrorlansa, bot kim kimning so'zini takrorlaganini bildiradi. Barcha javoblar tugagach 220 soniyadan keyin ovoz berish boshlanadi.
- Ovoz berish: 45 soniya. Tugmalar guruhdagi xabarda bo'ladi; faqat tugmani bosgan ishtirokchining ovozi qabul qilinadi. Ovoz tanlovi maxfiy.
- Teng ovozda faqat teng ovoz olganlar qayta ovozga qo'yiladi (45 soniya). Yana teng bo'lsa, hech kim chiqarilmaydi.
- Natijada ovozlar, chiqarilgan o'yinchi va uning roli e'lon qilinadi.
- Barcha impostorlar chiqarilsa oddiy jamoa; impostorlar soni oddiy tirik o'yinchilar soniga teng yoki ko'p bo'lsa impostorlar yutadi.

## Muhim texnik eslatmalar
- Bot o'yin davomida guruhdagi oddiy foydalanuvchi xabarlarini o'chirishga urinadi. Buning uchun `Delete messages` huquqi kerak.
- Telegram bot API orqali foydalanuvchilarning guruh xabarlarini to'liq bloklash emas, bot ularni o'chirishi mumkin; ayrim xabarlar qisqa muddat ko'rinib turishi mumkin.
- Bot qayta ishga tushganda faol o'yinlar `interrupted` holatiga o'tkaziladi; vaqtinchalik taymerlar avtomatik tiklanmaydi.
- Jonli sinov uchun bot tokeni, guruh va admin huquqlari kerak. Ushbu muhitda haqiqiy Telegram bot bilan sinov bajarilmagan.
- `assets/` papkasi vizual materiallar uchun ajratilgan. Maxsus IMPOSTOR va g'alaba rasmlari hali loyiha ichiga joylanmagan; ularni asl fayllari bilan taqdim etish yoki admin sozlamalariga qo'shish kerak.


## Yangilangan versiya — 2026-12-04

### O‘yin davralari
- Async lock faqat bazadagi qisqa amallar uchun ishlatiladi; kutish va Telegram so‘rovlari qulf ichida bajarilmaydi.
- Barcha tirik o‘yinchilar so‘z yuborganda javoblar davrasi tugaydi va 220 soniyalik kutish boshlanadi.
- Barcha tirik o‘yinchilar ovoz berganda natija darhol hisoblanadi.
- Davra almashganda eski taymer bekor qilinadi.
- Durangda faqat teng ovoz olganlar qayta ovozga qo‘yiladi.

### Admin panelidagi rasmlar
`/admin` → `Rasmlar` → `Rasm qo‘shish` orqali rasm turini tanlang:
- Umumiy o‘yin rasmi
- Ro‘yxat (lobby) rasmi
- O‘yin boshlanishi rasmi
- Impostor maxsus rasmi
- So‘z davrasi
- Ovoz berish
- O‘yindan chiqarish
- Oddiylar g‘alabasi
- Impostor g‘alabasi

Eski rasmlar `common` (umumiy) turi sifatida saqlanadi. Mavjud SQLite bazasiga `images.kind` ustuni avtomatik qo‘shiladi.

### Sinov holati
Bu yangilanish Python sintaksis kompilyatsiyasidan va mavjud avtomatik testlardan o‘tdi. Telegram serverida, real guruhda va turli qurilmalarda end-to-end sinov o‘tkazilmagan. Ushbu muhitda aiogram paketini o‘rnatish uchun internet mavjud bo‘lmagani sababli Telegram bilan integratsion sinov bajarilmadi. Ishga tushirishdan oldin test guruhida tekshiring. Bot tokenini hech kimga yubormang.


## Render Free Web Service (Webhook)

The app automatically uses Telegram webhooks when `RENDER_EXTERNAL_HOSTNAME` is present.
Without that variable (for example, on Windows), it keeps using polling as before.

Render settings:
- Service type: **Web Service**
- Runtime: **Python**
- Build command: `pip install -r requirements.txt`
- Start command: `python -m app.main`
- Environment variables: `BOT_TOKEN`, `OWNER_ID`, `BOT_USERNAME`, `DATABASE_URL`
- Render automatically provides `RENDER_EXTERNAL_HOSTNAME` and `PORT`.

The webhook uses a private random URL path and Telegram's webhook secret-token header.
Do not set a public port manually; the app listens on Render's `PORT`.

**Persistence warning:** Render Free Web Services have an ephemeral filesystem. With SQLite, the database can be reset after redeploy/restart. For persistent game data, configure a persistent database (for example, PostgreSQL) and a compatible async database URL/driver before production use. This webhook update does not change the existing database schema or game rules.
