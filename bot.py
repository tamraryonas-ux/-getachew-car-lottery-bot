import json
import os
import threading
import time
from pathlib import Path
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_CHAT_ID = int(os.environ["ADMIN_CHAT_ID"])

CBE_BANK = os.getenv("CBE_BANK", "የኢትዮጵያ ንግድ ባንክ (CBE)")
CBE_ACCOUNT = os.getenv("CBE_ACCOUNT", "1000829147452")
CBE_NAME = os.getenv("CBE_NAME", "Getachew fekadu jrata")
PHONE_CONTACT = os.getenv("PHONE_CONTACT", "0993937032")

LOCK_SECONDS = 20 * 60
STATE_FILE = Path("state.json")
FILE_LOCK = threading.Lock()

CARS = {
    "leopard_8": {
        "name": "Leopard 8",
        "price": 8000,
        "photo": "https://i.ibb.co/HLhNb922/IMG-20261229-075829-720.jpg",
    },
    "byd": {
        "name": "BYD",
        "price": 3500,
        "photo": "https://i.ibb.co/KjrcFynM/IMG-20261229-075826-364.jpg",
    },
    "hilux": {
        "name": "Hilux",
        "price": 3500,
        "photo": "https://i.ibb.co/svgz2Pt8/IMG-20261229-075821-973.jpg",
    },
}

LANG_TEXT = {
    "am": {
        "choose_lang": "👋 እንኳን ወደ እጣ መመዝገቢያ ቦት በደህና መጡ! ቋንቋ ይምረጡ፦",
        "choose_car": "🚗 መኪና ይምረጡ (የመቁረጫ ዋጋ ይለያያል)፦",
        "choose_range": "📊 የቁጥር ክልል ይምረጡ፦",
        "locked_msg": (
            "✅ ቁጥር {num} ለ20 ደቂቃ ተይዟል::\n"
            "🚗 መኪና: {car}\n"
            "💰 ዋጋ: {price:,} ብር\n\n"
            "ክፍያውን ከታች ባለው አካውንት ያስተላልፉ፤ ከዚያ የደረሰኝ (Screenshot) ፎቶ እዚህ ይላኩ፦\n"
            "🏛 {bank}\n"
            "💳 አካውንት: {acc}\n"
            "👤 ስም: {name}\n"
            "📞 ስልክ: {phone}\n"
            "⚠️ በ20 ደቂቃ ውስጥ ክፍያ ካልፈጸሙ ቁጥሩ ይለቀቃል።"
        ),
        "taken": "❌ ይህ ቁጥር ተይዟል ወይም ተሽጧል።",
        "receipt_ok": "📩 ደረሰኝዎ ለአስተዳዳሪ ተልኳል። ማረጋገጫ ይጠብቁ።",
        "no_lock": "⚠️ አሁን የያዙት ቁጥር የለም። መጀመሪያ ቁጥር ይምረጡ።",
    },
    "en": {
        "choose_lang": "👋 Welcome! Please choose your language:",
        "choose_car": "🚗 Choose a car (ticket prices vary):",
        "choose_range": "📊 Choose a number range:",
        "locked_msg": (
            "✅ Number {num} is locked for 20 minutes.\n"
            "🚗 Car: {car}\n"
            "💰 Price: {price:,} ETB\n\n"
            "Send payment and upload your receipt screenshot here:\n"
            "🏛 {bank}\n"
            "💳 Account: {acc}\n"
            "👤 Name: {name}\n"
            "📞 Phone: {phone}\n"
            "⚠️ Unpaid locks expire after 20 minutes."
        ),
        "taken": "❌ This number is already locked or sold.",
        "receipt_ok": "📩 Receipt sent to admin for verification.",
        "no_lock": "⚠️ You have no active lock. Please pick a number first.",
    },
    "om": {
        "choose_lang": "👋 Baga nagaan dhuftan! Afaan filadhaa:",
        "choose_car": "🚗 Konkolaataa filadhaa:",
        "choose_range": "📊 Gidduu lakkoofsaa filadhaa:",
        "locked_msg": (
            "✅ Lakkoofsi {num} daqiiqaa 20f qabameera.\n"
            "🚗 Konkolaataa: {car}\n"
            "💰 Gatii: {price:,} ETB\n\n"
            "Kaffaltii erga raawwattanii nagaalee (screenshot) asitti ergaa:\n"
            "🏛 {bank}\n"
            "💳 Herrega: {acc}\n"
            "👤 Maqaa: {name}\n"
            "📞 Bilbila: {phone}"
        ),
        "taken": "❌ Lakkoofsi kun qabameera.",
        "receipt_ok": "📩 Nagaaleen keessan ergameera.",
        "no_lock": "⚠️ Lakkoofsa qabame hin qabdan.",
    },
}


def load_state() -> dict:
    with FILE_LOCK:
        if not STATE_FILE.exists():
            data = {
                "users": {},
                "cars": {
                    car_key: {
                        "tickets": {
                            str(i): {"status": "free", "user_id": None, "expires_at": 0}
                            for i in range(4000)
                        }
                    }
                    for car_key in CARS
                },
            }
            STATE_FILE.write_text(json.dumps(data), encoding="utf-8")
            return data
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def save_state(data: dict) -> None:
    with FILE_LOCK:
        STATE_FILE.write_text(json.dumps(data), encoding="utf-8")


def release_expired_locks(data: dict) -> bool:
    now = time.time()
    changed = False
    for car_data in data["cars"].values():
        for t in car_data["tickets"].values():
            if t["status"] == "locked" and t["expires_at"] <= now:
                t["status"] = "free"
                t["user_id"] = None
                t["expires_at"] = 0
                changed = True
    return changed


def lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🇪🇹 አማርኛ", callback_data="lang:am"),
            InlineKeyboardButton("🇬🇧 English", callback_data="lang:en"),
        ],
        [InlineKeyboardButton("🇪🇹 Afaan Oromo", callback_data="lang:om")],
    ])


def cars_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🚗 Leopard 8 — 8,000 ብር", callback_data="car:leopard_8")],
        [InlineKeyboardButton("🚙 BYD — 3,500 ብር", callback_data="car:byd")],
        [InlineKeyboardButton("🛻 Hilux — 3,500 ብር", callback_data="car:hilux")],
        [InlineKeyboardButton("⬅️ ቋንቋ ቀይር", callback_data="back:lang")],
    ])


def ranges_keyboard(car_key: str) -> InlineKeyboardMarkup:
    rows = []
    for start in range(0, 4000, 200):
        end = start + 99
        s2 = start + 100
        e2 = start + 199
        rows.append([
            InlineKeyboardButton(f"{start}-{end}", callback_data=f"rng:{car_key}:{start}"),
            InlineKeyboardButton(f"{s2}-{e2}", callback_data=f"rng:{car_key}:{s2}"),
        ])
    rows.append([InlineKeyboardButton("⬅️ መኪና ቀይር", callback_data="back:cars")])
    return InlineKeyboardMarkup(rows)


def numbers_keyboard(car_key: str, start: int, tickets: dict) -> InlineKeyboardMarkup:
    rows = []
    row = []
    for n in range(start, start + 100):
        info = tickets[str(n)]
        icon = "🟢" if info["status"] == "free" else "🔴"
        row.append(InlineKeyboardButton(f"{icon}{n}", callback_data=f"pick:{car_key}:{start}:{n}"))
        if len(row) == 5:
            rows.append(row)
            row = []
    rows.append([InlineKeyboardButton("⬅️ ክልል ቀይር", callback_data=f"car:{car_key}")])
    return InlineKeyboardMarkup(rows)


async def send_car_photo(update: Update, car_key: str, caption: str, reply_markup=None) -> None:
    photo_url = CARS[car_key]["photo"]
    try:
        await update.effective_message.reply_photo(photo=photo_url, caption=caption, reply_markup=reply_markup)
    except Exception:
        await update.effective_message.reply_text(caption, reply_markup=reply_markup)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    data = load_state()
    if release_expired_locks(data):
        save_state(data)
    uid = str(update.effective_user.id)
    data["users"].setdefault(uid, {"lang": "am", "car": "leopard_8", "locked": None})
    save_state(data)
    await update.message.reply_text(LANG_TEXT["am"]["choose_lang"], reply_markup=lang_keyboard())


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    uid = str(q.from_user.id)
    parts = q.data.split(":")

    data = load_state()
    if release_expired_locks(data):
        save_state(data)

    user = data["users"].setdefault(uid, {"lang": "am", "car": "leopard_8", "locked": None})
    lang = user.get("lang", "am")
    txt = LANG_TEXT[lang]

    if parts[0] == "lang":
        user["lang"] = parts[1]
        save_state(data)
        lang = parts[1]
        txt = LANG_TEXT[lang]
        for car_key, car_info in CARS.items():
            await send_car_photo(update, car_key, f"{car_info['name']} — {car_info['price']:,} ብር")
        await q.message.reply_text(txt["choose_car"], reply_markup=cars_keyboard())

    elif parts[0] == "back" and parts[1] == "lang":
        await q.message.reply_text(LANG_TEXT[lang]["choose_lang"], reply_markup=lang_keyboard())

    elif parts[0] == "back" and parts[1] == "cars":
        await q.message.reply_text(txt["choose_car"], reply_markup=cars_keyboard())

    elif parts[0] == "car":
        car_key = parts[1]
        user["car"] = car_key
        tickets = data["cars"][car_key]["tickets"]
        free_cnt = sum(1 for t in tickets.values() if t["status"] == "free")
        taken_cnt = 4000 - free_cnt
        caption = (
            f"🚗 {CARS[car_key]['name']} | 💰 {CARS[car_key]['price']:,} ብር\n"
            f"🟢 ያልተያዙ: {free_cnt:,} | 🔴 የተያዙ: {taken_cnt:,}\n"
            f"{txt['choose_range']}"
        )
        save_state(data)
        await send_car_photo(update, car_key, caption, reply_markup=ranges_keyboard(car_key))

    elif parts[0] == "rng":
        car_key = parts[1]
        start_num = int(parts[2])
        tickets = data["cars"][car_key]["tickets"]
        await send_car_photo(
            update,
            car_key,
            f"🚗 {CARS[car_key]['name']} ({start_num}-{start_num + 99})",
            reply_markup=numbers_keyboard(car_key, start_num, tickets),
        )

    elif parts[0] == "pick":
        car_key = parts[1]
        num_str = parts[3]
        ticket = data["cars"][car_key]["tickets"][num_str]
        if ticket["status"] != "free":
            await q.message.reply_text(txt["taken"])
            return

        ticket["status"] = "locked"
        ticket["user_id"] = uid
        ticket["expires_at"] = time.time() + LOCK_SECONDS
        user["locked"] = {"car": car_key, "num": num_str}
        save_state(data)

        car_info = CARS[car_key]
        msg = txt["locked_msg"].format(
            num=num_str,
            car=car_info["name"],
            price=car_info["price"],
            bank=CBE_BANK,
            acc=CBE_ACCOUNT,
            name=CBE_NAME,
            phone=PHONE_CONTACT,
        )
        await send_car_photo(update, car_key, msg)

        admin_kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ አጽድቅ (Sold)", callback_data=f"adm:ok:{uid}:{car_key}:{num_str}"),
            InlineKeyboardButton("❌ ውድቅ (Free)", callback_data=f"adm:no:{uid}:{car_key}:{num_str}"),
        ]])
        await context.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=f"🔒 Lock: User {uid} | {car_info['name']} | #{num_str} ({car_info['price']:,} ETB)",
            reply_markup=admin_kb,
        )

    elif parts[0] == "adm" and int(uid) == ADMIN_CHAT_ID:
        action, target_uid, car_key, num_str = parts[1], parts[2], parts[3], parts[4]
        ticket = data["cars"][car_key]["tickets"][num_str]
        if action == "ok":
            ticket["status"] = "sold"
            ticket["expires_at"] = 0
            save_state(data)
            await context.bot.send_message(int(target_uid), f"✅ ቁጥር {num_str} ({CARS[car_key]['name']}) ተረጋግጧል።")
            await q.message.edit_text(f"✅ Approved: {car_key} #{num_str} for {target_uid}")
        else:
            ticket["status"] = "free"
            ticket["user_id"] = None
            ticket["expires_at"] = 0
            save_state(data)
            await context.bot.send_message(int(target_uid), f"❌ የቁጥር {num_str} ምዝገባ አልጸደቀም፤ ቁጥሩ ተለቋል።")
            await q.message.edit_text(f"❌ Rejected/Freed: {car_key} #{num_str}")


async def on_photo_receipt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = str(update.effective_user.id)
    data = load_state()
    if release_expired_locks(data):
        save_state(data)
    user = data["users"].get(uid, {})
    locked = user.get("locked")
    lang = user.get("lang", "am")
    if not locked:
        await update.message.reply_text(LANG_TEXT[lang]["no_lock"])
        return

    car_key, num_str = locked["car"], locked["num"]
    photo_id = update.message.photo[-1].file_id
    admin_kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ አጽድቅ (Sold)", callback_data=f"adm:ok:{uid}:{car_key}:{num_str}"),
        InlineKeyboardButton("❌ ውድቅ (Free)", callback_data=f"adm:no:{uid}:{car_key}:{num_str}"),
    ]])
    await context.bot.send_photo(
        chat_id=ADMIN_CHAT_ID,
        photo=photo_id,
        caption=f"🧾 Receipt: User {uid} | {CARS[car_key]['name']} | #{num_str} ({CARS[car_key]['price']:,} ETB)",
        reply_markup=admin_kb,
    )
    await update.message.reply_text(LANG_TEXT[lang]["receipt_ok"])


def main() -> None:
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo_receipt))
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
