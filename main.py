#!/usr/bin/env python3
"""
PREMIUM TELEGRAM BOT — ULTIMATE EDITION
Railway Ready • SQLite • python-telegram-bot • aiohttp
"""
import os
import re
import json
import html
import sqlite3
import logging
import asyncio
from datetime import datetime
from typing import Optional, Dict, List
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

# ═══════════════════════════════════════════════════════════════════
# CONFIG
# ═══════════════════════════════════════════════════════════════════
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("premium_bot")

BOT_TOKEN = os.environ.get(
    "BOT_TOKEN",
    "8975807512:AAECQIU3ZhHdeUVgpRFjtHMHAUKzIoUbyWc",
).strip()

ADMIN_ID = int(os.environ.get("ADMIN_ID", "8248049273") or "8248049273")

MAIN_CHANNEL_LINK = os.environ.get(
    "MAIN_CHANNEL_LINK", "https://t.me/+er2n6R3c8rM3NThl"
)
MAIN_CHANNEL_ID = os.environ.get(
    "MAIN_CHANNEL_ID", "-1005709373505"
).strip()

GROUP_LINK = os.environ.get(
    "GROUP_LINK", "https://t.me/numtoinfosaifalihff"
)
GROUP_ID = os.environ.get(
    "GROUP_ID", "-1003862483348"
).strip()

BACKUP_CHANNEL_LINK = os.environ.get(
    "BACKUP_CHANNEL_LINK", "https://t.me/+AeOcjiUy6X5mNWQ1"
)
BACKUP_CHANNEL_ID = os.environ.get(
    "BACKUP_CHANNEL_ID", "-1005996829676"
).strip()

NUMBER_API_URL = os.environ.get(
    "NUMBER_API_URL",
    "https://dimpiiix-num-info.vercel.app/search/number?number={number}&key=dimpiiix",
)

DATABASE_DIR = os.environ.get("DATABASE_DIR", ".")
os.makedirs(DATABASE_DIR, exist_ok=True)
DB_PATH = os.environ.get("DB_PATH", os.path.join(DATABASE_DIR, "bot.db"))

# Support contacts
SUPPORT_IDS = ["saifali2123", "saifali12478"]

# ═══════════════════════════════════════════════════════════════════
# DATABASE
# ═══════════════════════════════════════════════════════════════════
class Database:
    def __init__(self, path: str):
        self.path = path
        self._init()

    def _conn(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        return c

    def _init(self):
        with self._conn() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                language TEXT DEFAULT 'en',
                lang_set INTEGER DEFAULT 0,
                joined INTEGER DEFAULT 0,
                banned INTEGER DEFAULT 0,
                created_at TEXT
            )""")
            c.execute("""CREATE TABLE IF NOT EXISTS buttons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                input_prompt TEXT,
                api_url TEXT,
                example_json TEXT,
                remove_promo INTEGER DEFAULT 1,
                promo_fields TEXT DEFAULT '[]',
                created_at TEXT
            )""")
            c.execute("""CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )""")
        self._seed()

    def _seed(self):
        with self._conn() as c:
            if c.execute("SELECT COUNT(*) FROM buttons").fetchone()[0] == 0:
                example = {
                    "Dev": "@dimpiiix",
                    "Join": "@dimpiii_osints",
                    "result": [{
                        "aadhar": None,
                        "address": "S/O Kamlesh!!33 jhopa handpump!jhopa!Argat Satna!Madhya Pradesh!485881",
                        "alt": "918962135514",
                        "circle": "JIO MP",
                        "email": None,
                        "fname": "Kamlesh",
                        "name": "Manoj",
                        "num": "6266446069",
                    }],
                    "status": "success",
                }
                c.execute(
                    """INSERT INTO buttons
                    (name, input_prompt, api_url, example_json, remove_promo, promo_fields, created_at)
                    VALUES (?,?,?,?,?,?,?)""",
                    (
                        "📱 NUMBER INFORMATION",
                        "🔢 <b>Enter 10-digit number</b>\n\n<i>Example: 9876543210</i>",
                        NUMBER_API_URL,
                        json.dumps(example, ensure_ascii=False),
                        1,
                        "[]",
                        datetime.utcnow().isoformat(),
                    ),
                )

    def get_user(self, uid):
        with self._conn() as c:
            r = c.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
            return dict(r) if r else None

    def upsert_user(self, uid, username, first_name):
        with self._conn() as c:
            exists = c.execute(
                "SELECT user_id FROM users WHERE user_id=?", (uid,)
            ).fetchone()
            if not exists:
                c.execute(
                    "INSERT INTO users (user_id, username, first_name, created_at) VALUES (?,?,?,?)",
                    (uid, username, first_name, datetime.utcnow().isoformat()),
                )

    def set_language(self, uid, lang):
        with self._conn() as c:
            c.execute(
                "UPDATE users SET language=?, lang_set=1 WHERE user_id=?",
                (lang, uid),
            )

    def get_language(self, uid):
        with self._conn() as c:
            r = c.execute(
                "SELECT language FROM users WHERE user_id=?", (uid,)
            ).fetchone()
            return r["language"] if r else "en"

    def set_joined(self, uid, joined):
        with self._conn() as c:
            c.execute(
                "UPDATE users SET joined=? WHERE user_id=?",
                (1 if joined else 0, uid),
            )

    def is_banned(self, uid):
        with self._conn() as c:
            r = c.execute(
                "SELECT banned FROM users WHERE user_id=?", (uid,)
            ).fetchone()
            return bool(r["banned"]) if r else False

    def set_banned(self, uid, banned):
        with self._conn() as c:
            c.execute(
                "UPDATE users SET banned=? WHERE user_id=?",
                (1 if banned else 0, uid),
            )

    def get_all_users(self):
        with self._conn() as c:
            rows = c.execute("SELECT user_id FROM users WHERE banned=0").fetchall()
            return [r["user_id"] for r in rows]

    def get_buttons(self):
        with self._conn() as c:
            rows = c.execute("SELECT * FROM buttons ORDER BY id").fetchall()
            return [dict(r) for r in rows]

    def get_button_by_name(self, name):
        with self._conn() as c:
            r = c.execute("SELECT * FROM buttons WHERE name=?", (name,)).fetchone()
            return dict(r) if r else None

    def get_button_by_id(self, bid):
        with self._conn() as c:
            r = c.execute("SELECT * FROM buttons WHERE id=?", (bid,)).fetchone()
            return dict(r) if r else None

    def add_button(self, name, prompt, api_url, example_json,
                   remove_promo=1, promo_fields=None):
        with self._conn() as c:
            c.execute(
                """INSERT INTO buttons
                (name, input_prompt, api_url, example_json, remove_promo, promo_fields, created_at)
                VALUES (?,?,?,?,?,?,?)""",
                (
                    name, prompt, api_url, example_json,
                    1 if remove_promo else 0,
                    json.dumps(promo_fields or [], ensure_ascii=False),
                    datetime.utcnow().isoformat(),
                ),
            )

    def update_button_api(self, bid, new_url):
        with self._conn() as c:
            c.execute("UPDATE buttons SET api_url=? WHERE id=?", (new_url, bid))


db = Database(DB_PATH)

# ═══════════════════════════════════════════════════════════════════
# TRANSLATIONS
# ═══════════════════════════════════════════════════════════════════
TRANSLATIONS = {
    "en": {
        "welcome": "╔═══════════════════════════╗\n║   ✨  <b>PREMIUM BOT</b>  ✨   ║\n║      <b>ULTIMATE EDITION</b>      ║\n╚═══════════════════════════╝\n\n🌟 <b>Welcome,</b> {name}!\n\n⚡ Fast • Secure • Reliable\n💎 World-Class Experience\n\n<i>Join our channels to unlock 🔓</i>",
        "join_prompt": "╔═══════════════════════════╗\n║   📢  <b>JOIN REQUIRED</b>  📢   ║\n╚═══════════════════════════╝\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n\n<b>1️⃣</b> Join <b>all</b> channels below\n<b>2️⃣</b> Come back here\n<b>3️⃣</b> Tap <b>✅ I Joined</b>\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬",
        "join_main": "📢 MAIN CHANNEL",
        "join_group": "👥 GROUP",
        "join_backup": "📢 BACKUP CHANNEL",
        "i_joined": "✅ I Joined",
        "must_join": "╔═══════════════════════════╗\n║   ❌  <b>JOIN INCOMPLETE</b>  ❌   ║\n╚═══════════════════════════╝\n\n<i>Missing:</i>",
        "verified": "╔═══════════════════════════╗\n║   ✅  <b>VERIFIED</b>  ✅          ║\n╚═══════════════════════════╝\n\n<i>Welcome aboard! 🎉</i>",
        "select_language": "╔═══════════════════════════╗\n║   🌐  <b>SELECT LANGUAGE</b>  🌐   ║\n╚═══════════════════════════╝\n\n<i>Choose your preferred language:</i>",
        "language_set": "✅ <b>Language updated</b>",
        "main_menu": "╔═══════════════════════════╗\n║   🏠  <b>MAIN MENU</b>  🏠          ║\n╚═══════════════════════════╝\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n✨ <b>Select a service below</b>\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬",
        "banned": "╔═══════════════════════════╗\n║   🚫  <b>ACCESS DENIED</b>  🚫    ║\n╚═══════════════════════════╝\n\n<i>You are banned from using this bot.</i>",
        "searching": "╔═══════════════════════════╗\n║   🔍  <b>SEARCHING...</b>  ⏳     ║\n╚═══════════════════════════╝\n\n<i>Please wait a moment</i>",
        "no_data": "╔═══════════════════════════╗\n║   ❌  <b>NO DATA FOUND</b>  ❌   ║\n╚═══════════════════════════╝\n\n<i>No valid result found. Try a different input.</i>",
        "service_error": "╔═══════════════════════════╗\n║   ⚠️  <b>SERVICE ERROR</b>  ⚠️    ║\n╚═══════════════════════════╝\n\n<i>Service temporarily unavailable. Please try again later.</i>",
        "invalid_number": "❌ <b>Invalid Input</b>\n\n<i>Please enter a valid 10-digit number.</i>",
        "unknown": "❓ <b>Unknown action</b>\n\n<i>Please use the menu buttons below.</i>",
        "cancel": "❌ <b>Cancelled</b>",
        "change_language": "🌐 CHANGE LANGUAGE",
        "help_support": "🆘 HELP & SUPPORT",
        "support_msg": "╔═══════════════════════════╗\n║   🆘  <b>HELP & SUPPORT</b>  🆘   ║\n╚═══════════════════════════╝\n\n💬 <b>Need assistance?</b>\nOur team is here to help!\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n\n👤 <b>CONTACT US</b>\n\n{contacts}\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n\n⚡ <b>Response Time:</b> Within 24 hours\n🕐 <b>Availability:</b> 24/7\n\n<i>💡 Tap any contact to open chat</i>",
        "admin_panel": "╔═══════════════════════════╗\n║   ⚙️  <b>ADMIN PANEL</b>  ⚙️       ║\n║   🔐 <b>RESTRICTED</b> 🔐           ║\n╚═══════════════════════════╝\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n<b>Choose an action:</b>\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬",
        "send_broadcast": "╔═══════════════════════════╗\n║   📤  <b>BROADCAST</b>  📤         ║\n╚═══════════════════════════╝\n\n<i>Send the message you want to broadcast to all users:</i>",
        "broadcast_complete": "╔═══════════════════════════╗\n║   ✅  <b>BROADCAST DONE</b>  ✅    ║\n╚═══════════════════════════╝\n\n✅ <b>Success:</b> {s}\n❌ <b>Failed:</b> {f}",
        "enter_user_id": "🆔 <b>Enter Telegram User ID:</b>",
        "user_banned": "✅ User <code>{uid}</code> <b>banned</b>.",
        "user_unbanned": "✅ User <code>{uid}</code> <b>unbanned</b>.",
        "user_not_found": "❌ User not found.",
        "enter_button_name": "╔═══════════════════════════╗\n║   ➕  <b>ADD NEW BUTTON</b>  ➕    ║\n╚═══════════════════════════╝\n\n<b>Step 1/4</b> — Send button name:\n<i>Example: NUMBER INFORMATION</i>",
        "enter_prompt": "📝 <b>Step 2/4</b> — Send prompt message shown to user:",
        "enter_json": "📝 <b>Step 3/4</b> — Send example API response (JSON):",
        "enter_url": "📝 <b>Step 4/4</b> — Send API URL (use <code>{number}</code>):",
        "button_saved": "╔═══════════════════════════╗\n║   ✅  <b>BUTTON SAVED</b>  ✅      ║\n╚═══════════════════════════╝\n\n<i>Added to user menu. Promo auto-removed.</i>",
        "invalid_url": "❌ Invalid URL. Must be HTTPS.",
        "invalid_json": "❌ Invalid JSON. Try again.",
    },
    "hi": {
        "welcome": "╔═══════════════════════════╗\n║   ✨  <b>प्रीमियम बॉट</b>  ✨    ║\n║      <b>अल्टीमेट एडिशन</b>       ║\n╚═══════════════════════════╝\n\n🌟 <b>स्वागत है,</b> {name}!\n\n⚡ तेज़ • सुरक्षित • भरोसेमंद\n💎 विश्व-स्तरीय अनुभव\n\n<i>अनलॉक करने के लिए चैनल जॉइन करें 🔓</i>",
        "join_prompt": "╔═══════════════════════════╗\n║   📢  <b>जॉइन आवश्यक</b>  📢    ║\n╚═══════════════════════════╝\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n\n<b>1️⃣</b> नीचे <b>सभी</b> चैनल जॉइन करें\n<b>2️⃣</b> यहाँ वापस आएं\n<b>3️⃣</b> <b>✅ मैंने जॉइन किया</b> दबाएं\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬",
        "join_main": "📢 मेन चैनल",
        "join_group": "👥 ग्रुप",
        "join_backup": "📢 बैकअप चैनल",
        "i_joined": "✅ मैंने जॉइन किया",
        "must_join": "╔═══════════════════════════╗\n║   ❌  <b>जॉइन अधूरा</b>  ❌          ║\n╚═══════════════════════════╝\n\n<i>बाकी:</i>",
        "verified": "╔═══════════════════════════╗\n║   ✅  <b>सत्यापित</b>  ✅          ║\n╚═══════════════════════════╝\n\n<i>स्वागत है! 🎉</i>",
        "select_language": "╔═══════════════════════════╗\n║   🌐  <b>भाषा चुनें</b>  🌐         ║\n╚═══════════════════════════╝\n\n<i>अपनी पसंदीदा भाषा चुनें:</i>",
        "language_set": "✅ <b>भाषा अपडेट हो गई</b>",
        "main_menu": "╔═══════════════════════════╗\n║   🏠  <b>मुख्य मेनू</b>  🏠          ║\n╚═══════════════════════════╝\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n✨ <b>नीचे सेवा चुनें</b>\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬",
        "banned": "╔═══════════════════════════╗\n║   🚫  <b>पहुंच अस्वीकृत</b>  🚫     ║\n╚═══════════════════════════╝\n\n<i>आपको प्रतिबंधित किया गया है।</i>",
        "searching": "╔═══════════════════════════╗\n║   🔍  <b>खोज रहे हैं...</b>  ⏳    ║\n╚═══════════════════════════╝\n\n<i>कृपया प्रतीक्षा करें</i>",
        "no_data": "╔═══════════════════════════╗\n║   ❌  <b>डेटा नहीं मिला</b>  ❌     ║\n╚═══════════════════════════╝\n\n<i>कोई परिणाम नहीं मिला। दूसरा इनपुट आज़माएं।</i>",
        "service_error": "╔═══════════════════════════╗\n║   ⚠️  <b>सेवा त्रुटि</b>  ⚠️        ║\n╚═══════════════════════════╝\n\n<i>सेवा अस्थायी रूप से अनुपलब्ध। बाद में प्रयास करें।</i>",
        "invalid_number": "❌ <b>अमान्य इनपुट</b>\n\n<i>कृपया 10 अंकों का वैध नंबर दर्ज करें।</i>",
        "unknown": "❓ <b>अज्ञात कार्य</b>\n\n<i>कृपया मेनू बटन का उपयोग करें।</i>",
        "cancel": "❌ <b>रद्द किया गया</b>",
        "change_language": "🌐 भाषा बदलें",
        "help_support": "🆘 सहायता और समर्थन",
        "support_msg": "╔═══════════════════════════╗\n║   🆘  <b>सहायता</b>  🆘          ║\n╚═══════════════════════════╝\n\n💬 <b>मदद चाहिए?</b>\nहमारी टीम यहाँ है!\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n\n👤 <b>संपर्क करें</b>\n\n{contacts}\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n\n⚡ <b>जवाब समय:</b> 24 घंटे में\n🕐 <b>उपलब्धता:</b> 24/7\n\n<i>💡 किसी भी संपर्क पर टैप करें</i>",
        "admin_panel": "╔═══════════════════════════╗\n║   ⚙️  <b>एडमिन पैनल</b>  ⚙️        ║\n║   🔐 <b>प्रतिबंधित</b> 🔐          ║\n╚═══════════════════════════╝\n\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n<b>कार्य चुनें:</b>\n▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬",
        "send_broadcast": "╔═══════════════════════════╗\n║   📤  <b>ब्रॉडकास्ट</b>  📤         ║\n╚═══════════════════════════╝\n\n<i>सभी को भेजने वाला संदेश भेजें:</i>",
        "broadcast_complete": "╔═══════════════════════════╗\n║   ✅  <b>ब्रॉडकास्ट पूर्ण</b>  ✅   ║\n╚═══════════════════════════╝\n\n✅ <b>सफल:</b> {s}\n❌ <b>विफल:</b> {f}",
        "enter_user_id": "🆔 <b>यूजर ID दर्ज करें:</b>",
        "user_banned": "✅ यूजर <code>{uid}</code> <b>बैन</b>।",
        "user_unbanned": "✅ यूजर <code>{uid}</code> <b>अनबैन</b>।",
        "user_not_found": "❌ यूजर नहीं मिला।",
        "enter_button_name": "╔═══════════════════════════╗\n║   ➕  <b>नया बटन</b>  ➕          ║\n╚═══════════════════════════╝\n\n<b>चरण 1/4</b> — बटन नाम भेजें:\n<i>उदाहरण: NUMBER INFORMATION</i>",
        "enter_prompt": "📝 <b>चरण 2/4</b> — प्रॉम्प्ट संदेश भेजें:",
        "enter_json": "📝 <b>चरण 3/4</b> — उदाहरण JSON भेजें:",
        "enter_url": "📝 <b>चरण 4/4</b> — API URL भेजें (<code>{number}</code>):",
        "button_saved": "╔═══════════════════════════╗\n║   ✅  <b>बटन सहेजा</b>  ✅         ║\n╚═══════════════════════════╝\n\n<i>मेनू में जोड़ा गया। प्रोमो ऑटो-रिमूव।</i>",
        "invalid_url": "❌ अमान्य URL।",
        "invalid_json": "❌ अमान्य JSON।",
    },
}


def t(key: str, lang: str = "en", **kw) -> str:
    base = TRANSLATIONS.get(lang, TRANSLATIONS["en"])
    txt = base.get(key, TRANSLATIONS["en"].get(key, key))
    return txt.format(**kw) if kw else txt


LANGUAGES = {
    "en": "🇬🇧 English", "hi": "🇮🇳 हिंदी", "es": "🇪🇸 Español",
    "fr": "🇫🇷 Français", "ar": "🇸🇦 العربية", "pt": "🇵🇹 Português",
    "ru": "🇷🇺 Русский", "bn": "🇧🇩 বাংলা", "ur": "🇵🇰 اردو",
    "id": "🇮🇩 Indonesia", "zh": "🇨🇳 中文", "ja": "🇯🇵 日本語",
    "de": "🇩🇪 Deutsch", "ta": "🇮🇳 தமிழ்", "te": "🇮🇳 తెలుగు",
    "ko": "🇰🇷 한국어", "tr": "🇹🇷 Türkçe", "it": "🇮🇹 Italiano",
    "nl": "🇳🇱 Nederlands", "pl": "🇵🇱 Polski", "fa": "🇮🇷 فارسی",
    "th": "🇹🇭 ไทย", "vi": "🇻🇳 Tiếng Việt", "ml": "🇮🇳 മലയാളം",
    "mr": "🇮🇳 मराठी", "gu": "🇮🇳 ગુજરાતી", "pa": "🇮🇳 ਪੰਜਾਬੀ",
    "kn": "🇮🇳 ಕನ್ನಡ",
}

# ═══════════════════════════════════════════════════════════════════
# HELPERS — AUTO REMOVE PROMO
# ═══════════════════════════════════════════════════════════════════
FIELD_LABELS = {
    "num": "📞 Number", "name": "👤 Name", "fname": "👨 Father Name",
    "address": "📍 Address", "alt": "📱 Alt Number", "circle": "📡 Circle",
    "email": "📧 Email", "aadhar": "🆔 Aadhar", "status": "Status",
    "phone": "📞 Phone", "mobile": "📱 Mobile", "dob": "🎂 DOB",
    "age": "🎂 Age", "gender": "⚧ Gender", "state": "🏞 State",
    "district": "🏙 District", "pincode": "📮 Pincode", "pan": "🪪 PAN",
    "id": "🆔 ID", "number": "📞 Number", "first_name": "👤 First Name",
    "last_name": "👤 Last Name", "full_name": "👤 Full Name",
}

EXACT_PROMO_KEYS = {
    "dev", "developer", "join", "owner", "channel", "admin",
    "credit", "credits", "powered", "poweredby", "powered_by",
    "made_by", "madeby", "created_by", "createdby", "sponsor",
    "sponsors", "ad", "ads", "promo", "promotion", "promotions",
    "meta", "backup", "telegram", "contact", "support", "website",
    "web", "site", "app", "bot", "api", "apikey", "api_key",
    "token", "link", "links", "source", "copyright", "brand",
    "company", "team", "group", "community", "official", "partner",
    "vendor", "provider", "author", "authorized", "auth",
    "maintainer", "whatsapp", "instagram", "facebook", "youtube",
    "twitter", "github", "docs", "documentation", "about",
    "disclaimer", "terms", "privacy", "owner_id", "ownerid",
    "admin_id", "adminid", "dev_id", "devid",
}

PARTIAL_PROMO_KEYWORDS = [
    "developer", "promotion", "sponsor", "poweredby", "powered_by",
    "owner_id", "ownerid", "admin_id", "adminid", "developer_id",
    "dev_id", "channel_link", "channel_name", "channel_url",
    "made_by", "created_by", "brand_", "company_", "team_",
]

DATA_CONTAINER_KEYS = [
    "result", "results", "data", "records", "items",
    "response", "payload", "output", "entries", "list",
]

META_KEYS = {
    "status", "code", "success", "message", "msg", "error",
    "erro
