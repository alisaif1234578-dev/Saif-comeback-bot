#!/usr/bin/env python3
import os, re, json, html, sqlite3, logging, asyncio
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

import aiohttp
from telegram import (
    Update, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton, BotCommand,
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters,
)
from telegram.error import RetryAfter, Forbidden, BadRequest

# ---------------- CONFIG ----------------
logging.basicConfig(level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("bot")

BOT_TOKEN = os.environ.get("BOT_TOKEN", "8975807512:AAECQIU3ZhHdeUVgpRFjtHMHAUKzIoUbyWc").strip()
ADMIN_ID = int(os.environ.get("ADMIN_ID", "8248049273") or "8248049273")

MAIN_LINK = os.environ.get("MAIN_CHANNEL_LINK", "https://t.me/+er2n6R3c8rM3NThl")
MAIN_ID   = os.environ.get("MAIN_CHANNEL_ID", "-1005709373505").strip()
GROUP_LINK = os.environ.get("GROUP_LINK", "https://t.me/numtoinfosaifalihff")
GROUP_ID   = os.environ.get("GROUP_ID", "-1003862483348").strip()
BACK_LINK = os.environ.get("BACKUP_CHANNEL_LINK", "https://t.me/+AeOcjiUy6X5mNWQ1")
BACK_ID   = os.environ.get("BACKUP_CHANNEL_ID", "-1005996829676").strip()

NUMBER_API = os.environ.get(
    "NUMBER_API_URL",
    "https://dimpiiix-num-info.vercel.app/search/number?number={number}&key=dimpiiix")

DATABASE_DIR = os.environ.get("DATABASE_DIR", ".")
os.makedirs(DATABASE_DIR, exist_ok=True)
DB_PATH = os.environ.get("DB_PATH", os.path.join(DATABASE_DIR, "bot.db"))

SUPPORT_IDS = ["saifali2123", "saifali12478"]

# ---------------- DATABASE ----------------
class Database:
    def __init__(self, path):
        self.path = path
        with self.c() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS users(
                user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT,
                language TEXT DEFAULT 'en', lang_set INTEGER DEFAULT 0,
                joined INTEGER DEFAULT 0, banned INTEGER DEFAULT 0,
                created_at TEXT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS buttons(
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE,
                input_prompt TEXT, api_url TEXT, example_json TEXT,
                remove_promo INTEGER DEFAULT 1, promo_fields TEXT DEFAULT '[]',
                created_at TEXT)""")
        self.seed()

    def c(self):
        con = sqlite3.connect(self.path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def seed(self):
        with self.c() as con:
            if con.execute("SELECT COUNT(*) FROM buttons").fetchone()[0] == 0:
                ex = {"Dev": "@dimpiiix", "Join": "@dimpiii_osints",
                      "result": [{"num": "6266446069", "name": "Manoj",
                                  "fname": "Kamlesh", "alt": "918962135514",
                                  "circle": "JIO MP", "address": "S/O Kamlesh!!33 jhopa handpump!jhopa!Argat Satna!Madhya Pradesh!485881",
                                  "email": None, "aadhar": None}],
                      "status": "success"}
                con.execute("""INSERT INTO buttons(name,input_prompt,api_url,example_json,
                    remove_promo,promo_fields,created_at) VALUES(?,?,?,?,?,?,?)""",
                    ("📱 NUMBER INFORMATION",
                     "🔢 <b>Enter 10-digit number</b>\n\n<i>Example: 9876543210</i>",
                     NUMBER_API, json.dumps(ex), 1, "[]",
                     datetime.utcnow().isoformat()))

    def user(self, uid):
        with self.c() as con:
            r = con.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
            return dict(r) if r else None

    def upsert(self, uid, un, fn):
        with self.c() as con:
            if not con.execute("SELECT 1 FROM users WHERE user_id=?", (uid,)).fetchone():
                con.execute("INSERT INTO users(user_id,username,first_name,created_at) VALUES(?,?,?,?)",
                            (uid, un, fn, datetime.utcnow().isoformat()))

    def set_lang(self, uid, lang):
        with self.c() as con:
            con.execute("UPDATE users SET language=?,lang_set=1 WHERE user_id=?", (lang, uid))

    def lang(self, uid):
        with self.c() as con:
            r = con.execute("SELECT language FROM users WHERE user_id=?", (uid,)).fetchone()
            return r["language"] if r else "en"

    def set_joined(self, uid, j):
        with self.c() as con:
            con.execute("UPDATE users SET joined=? WHERE user_id=?", (1 if j else 0, uid))

    def banned(self, uid):
        with self.c() as con:
            r = con.execute("SELECT banned FROM users WHERE user_id=?", (uid,)).fetchone()
            return bool(r["banned"]) if r else False

    def set_banned(self, uid, b):
        with self.c() as con:
            con.execute("UPDATE users SET banned=? WHERE user_id=?", (1 if b else 0, uid))

    def all_users(self):
        with self.c() as con:
            return [r["user_id"] for r in con.execute("SELECT user_id FROM users WHERE banned=0").fetchall()]

    def buttons(self):
        with self.c() as con:
            return [dict(r) for r in con.execute("SELECT * FROM buttons ORDER BY id").fetchall()]

    def btn_name(self, name):
        with self.c() as con:
            r = con.execute("SELECT * FROM buttons WHERE name=?", (name,)).fetchone()
            return dict(r) if r else None

    def btn_id(self, bid):
        with self.c() as con:
            r = con.execute("SELECT * FROM buttons WHERE id=?", (bid,)).fetchone()
            return dict(r) if r else None

    def add_btn(self, name, prompt, url, ex):
        with self.c() as con:
            con.execute("""INSERT INTO buttons(name,input_prompt,api_url,example_json,
                remove_promo,promo_fields,created_at) VALUES(?,?,?,?,1,'[]',?)""",
                (name, prompt, url, ex, datetime.utcnow().isoformat()))

    def update_api(self, bid, url):
        with self.c() as con:
            con.execute("UPDATE buttons SET api_url=? WHERE id=?", (url, bid))

db = Database(DB_PATH)

# ---------------- LANG ----------------
LANGUAGES = {
    "en": "🇬🇧 English", "hi": "🇮🇳 हिंदी", "es": "🇪🇸 Español", "fr": "🇫🇷 Français",
    "ar": "🇸🇦 العربية", "pt": "🇵🇹 Português", "ru": "🇷🇺 Русский", "bn": "🇧🇩 বাংলা",
    "ur": "🇵🇰 اردو", "id": "🇮🇩 Indonesia", "zh": "🇨🇳 中文", "ja": "🇯🇵 日本語",
    "de": "🇩🇪 Deutsch", "ta": "🇮🇳 தமிழ்", "te": "🇮🇳 తెలుగు", "ko": "🇰🇷 한국어",
    "tr": "🇹🇷 Türkçe", "it": "🇮🇹 Italiano", "nl": "🇳🇱 Nederlands", "pl": "🇵🇱 Polski",
    "fa": "🇮🇷 فارسی", "th": "🇹🇭 ไทย", "vi": "🇻🇳 Tiếng Việt", "ml": "🇮🇳 മലയാളം",
    "mr": "🇮🇳 मराठी", "gu": "🇮🇳 ગુજરાતી", "pa": "🇮🇳 ਪੰਜਾਬੀ", "kn": "🇮🇳 ಕನ್ನಡ",
}

TXT = {
    "en": {
        "welcome": "✨ <b>WELCOME TO PREMIUM BOT</b> ✨\n\n🌟 Premium services at your fingertips.\n\n<i>Join channels to unlock 🔓</i>",
        "join": "📢 <b>Join Required</b>\n\nPlease join <b>all</b> channels, then tap <b>✅ I Joined</b>:",
        "main": "📢 MAIN CHANNEL", "grp": "👥 GROUP", "back": "📢 BACKUP CHANNEL",
        "joined": "✅ I Joined",
        "missing": "❌ <b>Join incomplete</b>\nMissing:",
        "verified": "✅ <b>Verified!</b>",
        "lang": "🌐 <b>Select Language</b>",
        "lang_set": "✅ Language updated",
        "menu": "🏠 <b>Main Menu</b>\n\n▬▬▬▬▬▬▬▬▬▬▬▬\n✨ Select a service below:\n▬▬▬▬▬▬▬▬▬▬▬▬",
        "banned": "🚫 <b>You are banned from using this bot.</b>",
        "search": "🔍 <b>Searching...</b>\n<i>Please wait</i> ⏳",
        "nodata": "❌ <b>NO DATA FOUND</b>\n\n<i>Try a different input.</i>",
        "apierr": "⚠️ <b>Service Error</b>\n\n<i>Please try again later.</i>",
        "invalid": "❌ <b>Invalid input.</b> Please enter a valid 10-digit number.",
        "unknown": "❓ Unknown action. Please use the menu.",
        "cancel": "❌ Cancelled",
        "chg_lang": "🌐 CHANGE LANGUAGE",
        "support": "🆘 HELP & SUPPORT",
        "support_msg": "🆘 <b>HELP & SUPPORT</b>\n\n💬 Need assistance?\nOur team is here!\n\n▬▬▬▬▬▬▬▬▬▬▬▬\n{contacts}\n▬▬▬▬▬▬▬▬▬▬▬▬\n\n⚡ Response: Within 24h\n🕐 Available: 24/7",
        "admin": "⚙️ <b>ADMIN PANEL</b>\n🔐 Restricted Access\n\nChoose action:",
        "bc": "📤 Send the broadcast message:",
        "bc_done": "✅ <b>Broadcast complete</b>\n\n✅ Success: {s}\n❌ Failed: {f}",
        "uid": "🆔 Enter Telegram User ID:",
        "ubanned": "✅ User <code>{uid}</code> banned.",
        "uunbanned": "✅ User <code>{uid}</code> unbanned.",
        "unf": "❌ User not found.",
        "bname": "➕ <b>ADD NEW BUTTON</b>\n\n<b>Step 1/4</b> — Send button name:",
        "bprompt": "📝 <b>Step 2/4</b> — Send prompt message:",
        "bjson": "📝 <b>Step 3/4</b> — Send example JSON response:",
        "burl": "📝 <b>Step 4/4</b> — Send API URL (use <code>{number}</code>):",
        "bsaved": "✅ <b>Button saved!</b> Added to user menu.",
        "bad_url": "❌ Invalid URL. Must be HTTPS.",
        "bad_json": "❌ Invalid JSON.",
    },
    "hi": {
        "welcome": "✨ <b>प्रीमियम बॉट में स्वागत</b> ✨\n\n🌟 प्रीमियम सेवाएं आपके लिए।\n\n<i>चैनल जॉइन करके अनलॉक करें 🔓</i>",
        "join": "📢 <b>जॉइन आवश्यक</b>\n\nसभी चैनल जॉइन करें, फिर <b>✅ मैंने जॉइन किया</b> दबाएं:",
        "main": "📢 मेन चैनल", "grp": "👥 ग्रुप", "back": "📢 बैकअप चैनल",
        "joined": "✅ मैंने जॉइन किया",
        "missing": "❌ <b>जॉइन अधूरा</b>\nबाकी:",
        "verified": "✅ <b>सत्यापित!</b>",
        "lang": "🌐 <b>भाषा चुनें</b>",
        "lang_set": "✅ भाषा अपडेट हो गई",
        "menu": "🏠 <b>मुख्य मेनू</b>\n\n▬▬▬▬▬▬▬▬▬▬▬▬\n✨ नीचे सेवा चुनें:\n▬▬▬▬▬▬▬▬▬▬▬▬",
        "banned": "🚫 <b>आप इस बॉट से प्रतिबंधित हैं।</b>",
        "search": "🔍 <b>खोज रहे हैं...</b>\n<i>कृपया प्रतीक्षा करें</i> ⏳",
        "nodata": "❌ <b>डेटा नहीं मिला</b>\n\n<i>दूसरा इनपुट आज़माएं।</i>",
        "apierr": "⚠️ <b>सेवा त्रुटि</b>\n\n<i>बाद में प्रयास करें।</i>",
        "invalid": "❌ <b>अमान्य इनपुट।</b> 10 अंकों का नंबर दर्ज करें।",
        "unknown": "❓ अज्ञात कार्य। मेनू का उपयोग करें।",
        "cancel": "❌ रद्द किया गया",
        "chg_lang": "🌐 भाषा बदलें",
        "support": "🆘 सहायता और समर्थन",
        "support_msg": "🆘 <b>सहायता और समर्थन</b>\n\n💬 मदद चाहिए?\n\n▬▬▬▬▬▬▬▬▬▬▬▬\n{contacts}\n▬▬▬▬▬▬▬▬▬▬▬▬\n\n⚡ जवाब: 24 घंटे में\n🕐 उपलब्धता: 24/7",
        "admin": "⚙️ <b>एडमिन पैनल</b>\n🔐 प्रतिबंधित\n\nकार्य चुनें:",
        "bc": "📤 ब्रॉडकास्ट संदेश भेजें:",
        "bc_done": "✅ <b>ब्रॉडकास्ट पूर्ण</b>\n\n✅ सफल: {s}\n❌ विफल: {f}",
        "uid": "🆔 यूजर ID दर्ज करें:",
        "ubanned": "✅ यूजर <code>{uid}</code> बैन।",
        "uunbanned": "✅ यूजर <code>{uid}</code> अनबैन।",
        "unf": "❌ यूजर नहीं मिला।",
        "bname": "➕ <b>नया बटन</b>\n\n<b>चरण 1/4</b> — बटन नाम भेजें:",
        "bprompt": "📝 <b>चरण 2/4</b> — प्रॉम्प्ट संदेश भेजें:",
        "bjson": "📝 <b>चरण 3/4</b> — उदाहरण JSON भेजें:",
        "burl": "📝 <b>चरण 4/4</b> — API URL भेजें (<code>{number}</code>):",
        "bsaved": "✅ <b>बटन सहेजा!</b> मेनू में जोड़ा गया।",
        "bad_url": "❌ अमान्य URL (HTTPS चाहिए)।",
        "bad_json": "❌ अमान्य JSON।",
    },
}

def t(k, lang="en", **kw):
    base = TXT.get(lang, TXT["en"])
    s = base.get(k, TXT["en"].get(k, k))
    return s.format(**kw) if kw else s

# ---------------- PROMO STRIP ----------------
EXACT_PROMO = {
    "dev","developer","join","owner","channel","admin","credit","credits",
    "powered","poweredby","powered_by","made_by","madeby","created_by","createdby",
    "sponsor","sponsors","ad","ads","promo","promotion","promotions","meta",
    "backup","telegram","contact","support","website","web","site","app","bot",
    "api","apikey","api_key","token","link","links","source","copyright","brand",
    "company","team","group","community","official","partner","vendor","provider",
    "author","authorized","auth","maintainer","whatsapp","instagram","facebook",
    "youtube","twitter","github","docs","documentation","about","disclaimer",
    "terms","privacy","owner_id","ownerid","admin_id","adminid","dev_id","devid",
}
PARTIAL_PROMO = ("developer","promotion","sponsor","poweredby","powered_by",
    "owner_id","ownerid","admin_id","adminid","developer_id","dev_id",
    "channel_link","channel_name","channel_url","made_by","created_by",
    "brand_","company_","team_")
CONTAINERS = ("result","results","data","records","items","response","payload","output","entries","list")
META = {"status","code","success","message","msg","error","error_code","http_code","query","search","searched"}

LABELS = {
    "num":"📞 Number","name":"👤 Name","fname":"👨 Father Name","address":"📍 Address",
    "alt":"📱 Alt Number","circle":"📡 Circle","email":"📧 Email","aadhar":"🆔 Aadhar",
    "status":"Status","phone":"📞 Phone","mobile":"📱 Mobile","dob":"🎂 DOB","age":"🎂 Age",
    "gender":"⚧ Gender","state":"🏞 State","district":"🏙 District","pincode":"📮 Pincode",
    "pan":"🪪 PAN","id":"🆔 ID","number":"📞 Number","first_name":"👤 First Name",
    "last_name":"👤 Last Name","full_name":"👤 Full Name",
}

def is_promo(k):
    kl = str(k).lower().strip().replace("-", "_")
    return kl in EXACT_PROMO or any(w in kl for w in PARTIAL_PROMO)

def strip_rec(obj):
    if isinstance(obj, dict):
        return {k: strip_rec(v) for k, v in obj.items()
                if not is_promo(k) and str(k).lower() not in META}
    if isinstance(obj, list):
        return [strip_rec(x) for x in obj]
    return obj

def extract_data(data):
    if not isinstance(data, dict):
        return None
    st = str(data.get("status", "")).lower()
    if st in ("error","failed","fail","false","0","no","not found"):
        return None
    for key in CONTAINERS:
        if key in data and data[key]:
            return strip_rec(data[key])
    cleaned = {k: strip_rec(v) for k, v in data.items()
               if not is_promo(k) and str(k).lower() not in META}
    return cleaned or None

def fmt_item(item):
    title = item.get("name") or item.get("full_name") or item.get("first_name")
    head = f"╭─ <b>{html.escape(str(title))}</b> ─╮\n" if title else "╭─────────────────╮\n"
    lines = []
    for k, v in item.items():
        if v is None or v == "" or str(v).lower() == "none":
            continue
        if k in ("name","full_name","first_name") and title:
            continue
        label = LABELS.get(str(k).lower(), f"• {str(k).title()}")
        val = str(v).replace("!!", " → ").replace("!", " • ") if k == "address" else str(v)
        lines.append(f"│  {label}:\n│  <b>{html.escape(val)}</b>")
    if not lines:
        return ""
    return head + "\n".join(lines) + "\n╰─────────────────╯"

def format_data(data):
    actual = extract_data(data)
    if actual is None:
        return None
    head = ("╔═══════════════════════════╗\n"
            "║   📋  <b>RESULT FOUND</b>  📋   ║\n"
            "╚═══════════════════════════╝\n\n")
    if isinstance(actual, list):
        cards = [fmt_item(i) for i in actual if isinstance(i, dict) and fmt_item(i)]
        if not cards:
            return None
        return head + "\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n\n".join(cards) + "\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬"
    if isinstance(actual, dict):
        c = fmt_item(actual)
        return (head + c + "\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬") if c else None
    return (head + html.escape(str(actual))) if actual else None

# ---------------- URL SAFETY ----------------
def safe_url(url):
    try:
        p = urlparse(url)
        if p.scheme != "https":
            return False
        h = (p.hostname or "").lower()
        if not h or h in ("localhost","127.0.0.1","0.0.0.0","::1"):
            return False
        if h.startswith("10.") or h.startswith("192.168."):
            return False
        parts = h.split(".")
        if parts[0] == "172" and len(parts) > 1:
            try:
                if 16 <= int(parts[1]) <= 31:
                    return False
            except Exception:
                pass
        return True
    except Exception:
        return False

# ---------------- MEMBERSHIP ----------------
def is_member(m):
    st = getattr(m, "status", None)
    if st in ("creator","administrator","member"):
        return True
    if st == "restricted" and getattr(m, "is_member", False):
        return True
    return False

async def check_membership(bot, uid):
    out = {}
    for k, cid in (("main", MAIN_ID), ("grp", GROUP_ID), ("back", BACK_ID)):
        if not cid:
            out[k] = True
            continue
        try:
            m = await bot.get_chat_member(cid, uid)
            out[k] = is_member(m)
        except Exception as e:
            logger.warning(f"Check failed {k}: {e}")
            out[k] = False
    return out

# ---------------- KEYBOARDS ----------------
def user_kb(lang):
    rows, row = [], []
    for b in db.buttons():
        row.append(KeyboardButton(b["name"]))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([KeyboardButton(t("support", lang)), KeyboardButton(t("chg_lang", lang))])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

def admin_kb():
    return ReplyKeyboardMarkup([
        [KeyboardButton("📢 BROADCAST"), KeyboardButton("🚫 USER BAN")],
        [KeyboardButton("✅ USER UNBAN"), KeyboardButton("➕ ADD NEW BUTTON")],
        [KeyboardButton("🔁 CHANGE API")],
        [KeyboardButton("⬅️ BACK")],
    ], resize_keyboard=True)

# ---------------- HANDLERS ----------------
async def cmd_start(update, context):
    u = update.effective_user
    uid = u.id
    if db.banned(uid) and uid != ADMIN_ID:
        await update.message.reply_text(t("banned", db.lang(uid)), parse_mode="HTML")
        return
    db.upsert(uid, u.username, u.first_name)
    if uid == ADMIN_ID:
        info = db.user(uid)
        if info and not info["joined"]:
            db.set_joined(uid, True)
    info = db.user(uid)
    lang = db.lang(uid) or "en"
    await update.message.reply_text(
        t("welcome", lang) + f"\n\n👋 <b>{html.escape(u.first_name or 'User')}</b>",
        parse_mode="HTML")
    if not info["joined"]:
        await show_join(update, context, lang)
        return
    if not info["lang_set"]:
        await show_lang(update, context)
        return
    await show_menu(update, context, lang)

async def show_join(update, context, lang):
    kb = [
        [InlineKeyboardButton(t("main", lang), url=MAIN_LINK)],
        [InlineKeyboardButton(t("grp", lang), url=GROUP_LINK)],
        [InlineKeyboardButton(t("back", lang), url=BACK_LINK)],
        [InlineKeyboardButton(t("joined", lang), callback_data="check_join")],
    ]
    txt = t("join", lang)
    if update.callback_query:
        try:
            await update.callback_query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML")
            return
        except BadRequest:
            pass
    await context.bot.send_message(update.effective_chat.id, txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML")

async def show_lang(update, context):
    lang = db.lang(update.effective_user.id) or "en"
    kb, row = [], []
    for code, name in LANGUAGES.items():
        row.append(InlineKeyboardButton(name, callback_data=f"lang:{code}"))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    txt = t("lang", lang)
    markup = InlineKeyboardMarkup(kb)
    if update.callback_query:
        try:
            await update.callback_query.edit_message_text(txt, reply_markup=markup, parse_mode="HTML")
            return
        except BadRequest:
            pass
    await context.bot.send_message(update.effective_chat.id, txt, reply_markup=markup, parse_mode="HTML")

async def show_menu(update, context, lang):
    await context.bot.send_message(update.effective_chat.id, t("menu", lang),
        reply_markup=user_kb(lang), parse_mode=
