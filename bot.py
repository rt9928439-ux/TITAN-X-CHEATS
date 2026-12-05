#!/usr/bin/env python3
"""
Telegram → Phone Number Bot — Premium Edition v13 FINAL
+ TG UserID → Phone lookup
+ Refer & Earn (1 refer = 1 point)
+ 1 search = 1 point
+ Buy plans (10 pts = ₹30 ...)
+ QR payment + UTR verify API
+ Full advance admin panel
+ Force Join: @titanisback0
+ Owner: @titanisback0 (everywhere)
+ Auto refund on API error / no result
+ Country Code + Number separate
+ Auto-delete: 30 seconds
+ Output Style: 1 (Classic Box)
"""

import os
import sys
import telebot
from telebot import types
import requests
import time
import sqlite3
import threading
import random
import string
import re
from datetime import datetime, date, timedelta

# ===================== CONFIG =====================
DB_PATH = os.getenv('BOT_DB_PATH', 'tele_bot.db')
AUTO_DELETE_SECONDS = 30

BOT_TOKEN = os.getenv('BOT_TOKEN', '8762851842:AAE3WtcFJHlFJB5LpCzas2qT6uwBfw47qak')
ADMIN_USER_ID = int(os.getenv('ADMIN_USER_ID', '8982073189'))
ADMIN_USERNAME = "titanisback0"   # ⭐ Har jagah force

FORCE_JOIN_CHANNEL_URL = os.getenv('FORCE_JOIN_CHANNEL_URL', 'https://t.me/+n2En2w2qFdY3ZDQ1')
FORCE_JOIN_CHANNEL_ID = int(os.getenv('FORCE_JOIN_CHANNEL_ID', '-1004418192406'))
DEVELOPER_LINK = "https://t.me/titanisback0"

# ⭐ CREDIT CONFIG
SEARCH_COST = 1
JOIN_BONUS = 1
REFER_BONUS = 1
REFER_NEW_USER_BONUS = 1

# ⭐ PHONE LOOKUP API
PHONE_API_BASE = "https://tele-to-phone.felixrdx.xyz/api/developer/Cyb3rB4nn3r/fast"
PHONE_API_KEY = os.getenv('PHONE_API_KEY', 'ba76fa0f97264dea84364ca1df91a2e8')

# ⭐ PAYMENT
PAYMENT_VERIFY_API = "https://dugu-payment-verify.vercel.app/api/verify"
UPI_ID = os.getenv('UPI_ID', '9328643125@fam')
UPI_NAME = os.getenv('UPI_NAME', 'MUJE NAHI PTA HE NAME !!')
QR_IMAGE_PATH = "qr.png"
WELCOME_IMAGE_PATH = "welcome.png"

SRC_PRICE = 1499
SRC_DEMO_LINK = "https://t.me/titanisback0"

# ⭐ OUTPUT STYLE (1-5) — 1 = Classic Box
OUTPUT_STYLE = 1

PLANS = {
    "1":         {"credits": 10,   "price": 30,   "label": "10 Points"},
    "2":         {"credits": 30,   "price": 75,   "label": "30 Points"},
    "3":         {"credits": 50,   "price": 150,  "label": "50 Points"},
    "4":         {"credits": 180,  "price": 300,  "label": "180 Points"},
    "5":         {"credits": 500,  "price": 750,  "label": "500 Points"},
    "6":         {"credits": 1200, "price": 1500, "label": "1200 Points"},
    "unlimited": {"credits": 9999, "price": 2500, "label": "Unlimited 1 Month"},
}

# ===================== DB =====================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY,
                  username TEXT, first_name TEXT, last_name TEXT,
                  credits REAL NOT NULL DEFAULT 0,
                  total_searches INTEGER DEFAULT 0,
                  refer_code TEXT UNIQUE,
                  referred_by INTEGER,
                  refer_count INTEGER DEFAULT 0,
                  join_bonus_claimed INTEGER DEFAULT 0,
                  date_joined TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS banned_users
                 (user_id INTEGER PRIMARY KEY,
                  username TEXT, first_name TEXT, last_name TEXT,
                  banned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  banned_by INTEGER, reason TEXT DEFAULT 'No reason provided')''')
    c.execute('''CREATE TABLE IF NOT EXISTS buy_requests
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER, username TEXT,
                  plan TEXT, points INTEGER, price INTEGER,
                  status TEXT DEFAULT 'pending',
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS redeem_codes
                 (code TEXT PRIMARY KEY, credits INTEGER NOT NULL,
                  max_uses INTEGER NOT NULL, used_count INTEGER DEFAULT 0,
                  created_by INTEGER,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  expires_at TIMESTAMP, active INTEGER DEFAULT 1)''')
    c.execute('''CREATE TABLE IF NOT EXISTS redeem_redemptions
                 (code TEXT NOT NULL, user_id INTEGER NOT NULL,
                  redeemed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  PRIMARY KEY (code, user_id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS src_requests
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER, username TEXT, first_name TEXT,
                  status TEXT DEFAULT 'pending',
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS payment_txns
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER, txn_id TEXT UNIQUE,
                  amount REAL, points REAL, plan TEXT,
                  status TEXT DEFAULT 'pending',
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()
    conn.close()

init_db()
bot = telebot.TeleBot(BOT_TOKEN)

# ===================== PHONE LOOKUP API =====================
def get_phone_from_telegram(tg_user_id):
    try:
        uid = str(tg_user_id).strip()
        if not uid.isdigit() or len(uid) < 5:
            return {"success": False, "error": "Invalid Telegram user ID"}

        url = f"{PHONE_API_BASE}?key={PHONE_API_KEY}&userid={uid}"
        r = requests.get(url, timeout=25)
        if r.status_code != 200:
            return {"success": False, "error": f"API Error (HTTP {r.status_code})"}

        data = r.json()
        if not data.get("status"):
            return {"success": False, "error": "No phone number found"}

        phones = data.get("phone") or []
        if not phones:
            return {"success": False, "error": "No phone number found"}

        primary = phones[0]
        number = primary.get("number", "N/A")
        country_code = primary.get("country_code", "")
        country = primary.get("country", "N/A")
        flag = primary.get("country_flag", "")

        name_history = data.get("name_history") or []
        groups = data.get("groups") or []
        contacts = data.get("contacts") or []

        return {
            "success": True,
            "tg_id": data.get("tg_id"),
            "full_number": f"{country_code}{number}",
            "number": number,
            "country_code": country_code,
            "country": country,
            "flag": flag,
            "all_phones": phones,
            "name_history": name_history[:3],
            "groups": groups[:5],
            "groups_count": len(groups),
            "contacts": contacts,
            "response_ms": data.get("response_ms", "N/A"),
        }
    except requests.exceptions.Timeout:
        return {"success": False, "error": "API timeout"}
    except requests.exceptions.RequestException as e:
        return {"success": False, "error": f"Network error"}
    except Exception as e:
        return {"success": False, "error": f"Error: {str(e)}"}

# ===================== PAYMENT VERIFY =====================
def verify_payment(txn_id, amount):
    try:
        url = f"{PAYMENT_VERIFY_API}?txn_id={txn_id}&amount={amount}"
        r = requests.get(url, timeout=30)
        if r.status_code != 200:
            return {"success": False, "error": f"HTTP {r.status_code}"}
        data = r.json()
        if isinstance(data, dict):
            status = str(data.get("status", "")).lower()
            success_flag = data.get("success", False)
            if success_flag or status in ["success", "verified", "completed", "paid"]:
                return {"success": True, "data": data}
            return {"success": False, "error": data.get("message", "Payment not verified"), "raw": data}
        return {"success": False, "error": "Invalid response"}
    except Exception as e:
        return {"success": False, "error": str(e)}

# ===================== HELPERS =====================
def generate_refer_code(user_id):
    return f"REF{user_id}"[:15]

def save_user(user_id, username, first_name, last_name):
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute('SELECT user_id FROM users WHERE user_id=?', (user_id,)).fetchone()
        if row:
            conn.execute('UPDATE users SET username=?, first_name=?, last_name=? WHERE user_id=?',
                         (username, first_name, last_name, user_id))
        else:
            ref_code = generate_refer_code(user_id)
            conn.execute('''INSERT INTO users 
                            (user_id, username, first_name, last_name, refer_code) 
                            VALUES (?,?,?,?,?)''',
                         (user_id, username, first_name, last_name, ref_code))
        conn.commit()
    finally:
        conn.close()

def get_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute('SELECT * FROM users WHERE user_id=?', (user_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def current_balance(user_id):
    user = get_user(user_id)
    if not user:
        return 0
    return round(float(user['credits'] or 0), 2)

def adjust_credits(user_id, delta):
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level='IMMEDIATE')
    try:
        row = conn.execute('SELECT credits FROM users WHERE user_id=?', (user_id,)).fetchone()
        if not row:
            return None
        new_balance = max(0, float(row[0] or 0) + delta)
        conn.execute('UPDATE users SET credits=? WHERE user_id=?', (new_balance, user_id))
        conn.commit()
        return round(new_balance, 2)
    finally:
        conn.close()

def consume_credits(user_id, amount):
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level='IMMEDIATE')
    try:
        row = conn.execute('SELECT credits FROM users WHERE user_id=?', (user_id,)).fetchone()
        if not row:
            conn.rollback(); return None
        current = float(row[0] or 0)
        if current < amount:
            conn.rollback(); return None
        new_bal = current - amount
        conn.execute('UPDATE users SET credits=? WHERE user_id=?', (new_bal, user_id))
        conn.execute('UPDATE users SET total_searches=total_searches+1 WHERE user_id=?', (user_id,))
        conn.commit()
        return round(new_bal, 2)
    finally:
        conn.close()

def is_user_banned(user_id):
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute('SELECT 1 FROM banned_users WHERE user_id=?', (user_id,)).fetchone()
        return row is not None
    finally:
        conn.close()

def ban_user(user_id, username, first_name, last_name, banned_by, reason=None):
    conn = sqlite3.connect(DB_PATH)
    conn.execute('''INSERT OR REPLACE INTO banned_users
                    (user_id, username, first_name, last_name, banned_by, reason)
                    VALUES (?,?,?,?,?,?)''',
                 (user_id, username, first_name, last_name, banned_by, reason))
    conn.commit(); conn.close()

def unban_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('DELETE FROM banned_users WHERE user_id=?', (user_id,))
    conn.commit()
    affected = c.rowcount
    conn.close()
    return affected > 0

def get_all_users():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT user_id FROM users')
    users = [row[0] for row in c.fetchall()]
    conn.close()
    return users

def is_member(user_id):
    return True

# ===================== REFER SYSTEM =====================
def process_referral(new_user_id, refer_code):
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level='IMMEDIATE')
    try:
        referrer = conn.execute(
            'SELECT user_id FROM users WHERE refer_code=?',
            (refer_code.upper(),)
        ).fetchone()
        if not referrer:
            return False, "Invalid refer code"

        referrer_id = referrer[0]
        if referrer_id == new_user_id:
            return False, "Self refer not allowed"

        new_user = conn.execute(
            'SELECT referred_by FROM users WHERE user_id=?',
            (new_user_id,)
        ).fetchone()
        if not new_user:
            return False, "User not found"
        if new_user[0] is not None:
            return False, "Refer already used"

        conn.execute(
            'UPDATE users SET referred_by=?, credits = credits + ? WHERE user_id=?',
            (referrer_id, REFER_NEW_USER_BONUS, new_user_id)
        )
        conn.execute(
            'UPDATE users SET credits = credits + ?, refer_count = refer_count + 1 WHERE user_id=?',
            (REFER_BONUS, referrer_id)
        )
        conn.commit()
        return True, referrer_id
    except Exception as e:
        return False, f"Error: {e}"
    finally:
        conn.close()

# ===================== AUTO DELETE =====================
def auto_delete_message(chat_id, message_id):
    def delete():
        time.sleep(AUTO_DELETE_SECONDS)
        try:
            bot.delete_message(chat_id, message_id)
        except Exception:
            pass
    threading.Thread(target=delete, daemon=True).start()

def wrapped_send_message(chat_id, text, *args, **kwargs):
    is_announcement = kwargs.pop('is_announcement', False)
    is_admin = (chat_id == ADMIN_USER_ID)
    msg = bot.send_message(chat_id, text, *args, **kwargs)
    if not is_announcement and not is_admin:
        auto_delete_message(chat_id, msg.message_id)
    return msg

# ===================== REDEEM =====================
def generate_redeem_code():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))

def create_redeem_code(credits, max_uses, expires_in_days, created_by):
    code = generate_redeem_code()
    expires_at = (datetime.now() + timedelta(days=expires_in_days)).isoformat()
    conn = sqlite3.connect(DB_PATH)
    conn.execute('INSERT INTO redeem_codes (code, credits, max_uses, created_by, expires_at, active) VALUES (?,?,?,?,?,1)',
                 (code, credits, max_uses, created_by, expires_at))
    conn.commit(); conn.close()
    return code

def redeem_code(code, user_id):
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level='IMMEDIATE')
    try:
        row = conn.execute('SELECT credits, max_uses, used_count, expires_at, active FROM redeem_codes WHERE code=?',
                          (code.upper(),)).fetchone()
        if not row:
            return False, 0, "Invalid code"
        credits, max_uses, used_count, expires_at, active = row
        if not active:
            return False, 0, "Code deactivated"
        if used_count >= max_uses:
            return False, 0, "Code used up"
        if expires_at:
            try:
                if datetime.fromisoformat(expires_at) < datetime.now():
                    return False, 0, "Code expired"
            except: pass
        existing = conn.execute('SELECT 1 FROM redeem_redemptions WHERE code=? AND user_id=?',
                               (code.upper(), user_id)).fetchone()
        if existing:
            return False, 0, "Already used"
        conn.execute('UPDATE redeem_codes SET used_count = used_count + 1 WHERE code=?', (code.upper(),))
        conn.execute('INSERT INTO redeem_redemptions (code, user_id) VALUES (?,?)', (code.upper(), user_id))
        conn.execute('UPDATE users SET credits = credits + ? WHERE user_id=?', (credits, user_id))
        conn.commit()
        return True, credits, "Success"
    except Exception as e:
        return False, 0, f"Error: {e}"
    finally:
        conn.close()

# ===================== FONT =====================
SMALL_CAPS_MAP = {
    'a':'ᴀ','b':'ʙ','c':'ᴄ','d':'ᴅ','e':'ᴇ','f':'ꜰ','g':'ɢ','h':'ʜ','i':'ɪ','j':'ᴊ',
    'k':'ᴋ','l':'ʟ','m':'ᴍ','n':'ɴ','o':'ᴏ','p':'ᴘ','q':'ǫ','r':'ʀ','s':'s','t':'ᴛ',
    'u':'ᴜ','v':'ᴠ','w':'ᴡ','x':'x','y':'ʏ','z':'ᴢ',
    'A':'ᴀ','B':'ʙ','C':'ᴄ','D':'ᴅ','E':'ᴇ','F':'ꜰ','G':'ɢ','H':'ʜ','I':'ɪ','J':'ᴊ',
    'K':'ᴋ','L':'ʟ','M':'ᴍ','N':'ɴ','O':'ᴏ','P':'ᴘ','Q':'ǫ','R':'ʀ','S':'s','T':'ᴛ',
    'U':'ᴜ','V':'ᴠ','W':'ᴡ','X':'x','Y':'ʏ','Z':'ᴢ',
}

def scp(text):
    return ''.join(SMALL_CAPS_MAP.get(ch, ch) for ch in str(text))

LINE = "━━━━━━━━━━━━━━━━━━━━━━━━━"

E_FIRE="🔥"; E_CROWN="👑"; E_SPARKLES="✨"; E_MSG="💬"; E_PIN="📌"
E_MONEY="💰"; E_BOLT="⚡"; E_TICK="✔️"; E_CROSS="❌"; E_WARN="⚠️"
E_REFRESH="🔄"; E_STAR="⭐"; E_GEM="💎"; E_LOCK="🔒"; E_SHIELD="🛡️"
E_HEART_P="💜"; E_FILE="📄"; E_SEARCH="🔍"; E_GEAR="⚙️"; E_GIFT="🎁"
E_ARROW="➡️"; E_MOBILE="📱"; E_ID="🆔"; E_MEGA="📣"; E_USERS="👥"
E_STATS="📊"; E_OK="✅"; E_MENU="🏠"; E_CART="🛒"; E_LINK="🔗"
E_BAN="🚫"; E_SRC="💻"; E_CARD="📞"; E_REF="🎯"

# ===================== COLOR HELPERS =====================
def rkb(text, style=None):
    try:
        return types.KeyboardButton(text, style=style) if style else types.KeyboardButton(text)
    except:
        return types.KeyboardButton(text)

def ikb(text, style=None, url=None, callback_data=None):
    try:
        if url:
            return types.InlineKeyboardButton(text, url=url, style=style) if style else types.InlineKeyboardButton(text, url=url)
        if callback_data:
            return types.InlineKeyboardButton(text, callback_data=callback_data, style=style) if style else types.InlineKeyboardButton(text, callback_data=callback_data)
    except:
        if url:
            return types.InlineKeyboardButton(text, url=url)
        return types.InlineKeyboardButton(text, callback_data=callback_data)

# ===================== KEYBOARDS =====================
BTN_PHONE_LOOKUP  = "📞 ᴛɢ ---> ᴘʜᴏɴᴇ"
BTN_BALANCE       = "💰 ʙᴀʟᴀɴᴄᴇ"
BTN_REFER         = "🎯 ʀᴇꜰᴇʀ & ᴇᴀʀɴ"
BTN_BUY_CREDITS   = "🛒 ʙᴜʏ ᴘᴏɪɴᴛs"
BTN_REDEEM        = "🎁 ʀᴇᴅᴇᴇᴍ ᴄᴏᴅᴇ"
BTN_BUY_SRC       = "💻 ʙᴜʏ sᴏᴜʀᴄᴇ ᴄᴏᴅᴇ"
BTN_ADMIN         = "👑 ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ"
BTN_CANCEL        = "🚫 ᴄᴀɴᴄᴇʟ"
BTN_MAIN_MENU     = "🏠 ᴍᴀɪɴ ᴍᴇɴᴜ"

def get_main_keyboard(user_id):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(rkb(BTN_PHONE_LOOKUP, 'primary'))
    kb.row(rkb(BTN_BALANCE, 'success'), rkb(BTN_REFER, 'success'))
    kb.row(rkb(BTN_REDEEM, 'primary'), rkb(BTN_BUY_CREDITS, 'primary'))
    kb.row(rkb(BTN_BUY_SRC, 'primary'))
    if user_id == ADMIN_USER_ID:
        kb.row(rkb(BTN_ADMIN, 'danger'))
    return kb

def get_cancel_keyboard():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(rkb(BTN_CANCEL, 'danger'))
    return kb

def get_join_kb():
    kb = types.InlineKeyboardMarkup()
    kb.row(ikb("📢 ᴊᴏɪɴ ᴄʜᴀɴɴᴇʟ 📢", style='primary', url=FORCE_JOIN_CHANNEL_URL))
    kb.row(ikb("✅ ɪ'ᴠᴇ ᴊᴏɪɴᴇᴅ ✅", style='success', callback_data="check_join"))
    return kb

def get_admin_keyboard():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(rkb("📣 ʙʀᴏᴀᴅᴄᴀsᴛ", 'primary'), rkb("📊 sᴛᴀᴛs", 'success'))
    kb.row(rkb("👥 ᴜsᴇʀs ʟɪsᴛ", 'primary'), rkb("🚫 ʙᴀɴɴᴇᴅ ʟɪsᴛ", 'danger'))
    kb.row(rkb("💎 ᴀᴅᴅ ᴄʀᴇᴅɪᴛs", 'success'), rkb("❌ ʀᴇᴍᴏᴠᴇ ᴄʀᴇᴅɪᴛs", 'danger'))
    kb.row(rkb("🚫 ʙᴀɴ ᴜsᴇʀ", 'danger'), rkb("✅ ᴜɴʙᴀɴ ᴜsᴇʀ", 'success'))
    kb.row(rkb("🎁 ɢᴇɴ ᴄᴏᴅᴇ", 'success'), rkb("📋 ᴄᴏᴅᴇs ʟɪsᴛ", 'primary'))
    kb.row(rkb("💰 ᴘᴇɴᴅɪɴɢ ʙᴜʏs", 'success'), rkb("💻 sʀᴄ ʀᴇǫᴜᴇsᴛs", 'primary'))
    kb.row(rkb("📨 ᴍsɢ ᴜsᴇʀ", 'primary'), rkb("🔍 ᴄʜᴇᴄᴋ ᴜsᴇʀ", 'primary'))
    kb.row(rkb("💾 ʙᴀᴄᴋᴜᴘ ᴅʙ", 'success'), rkb("📊 ᴛᴏᴘ ᴜsᴇʀs", 'success'))
    kb.row(rkb("📈 ᴛᴏᴅᴀʏ sᴛᴀᴛs", 'success'), rkb("🧹 ᴄʟᴇᴀʀ ᴘᴇɴᴅɪɴɢ", 'danger'))
    kb.row(rkb("🔄 ᴘɪɴɢ ᴀᴘɪ", 'success'), rkb(BTN_MAIN_MENU, 'success'))
    return kb

# ===================== FORCE JOIN =====================
def send_force_join(chat_id):
    text = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_LOCK} *{scp('JOIN REQUIRED')}* {E_LOCK}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_WARN} *{scp('Please join our channel')}*\n\n"
        f"{E_GIFT} *{scp('Get')} {JOIN_BONUS} {scp('Free Point on join!')}*\n\n"
        f"{LINE}\n"
        f"{E_CROWN} *{scp('Owner')}:* @{ADMIN_USERNAME}\n"
        f"{LINE}\n\n"
        f"{E_ARROW} {scp('Click join, then verify')}"
    )
    bot.send_message(chat_id, text, reply_markup=get_join_kb(), parse_mode="Markdown")

# ===================== WELCOME =====================
def build_welcome_text(first_name, user_id, balance, refer_code):
    name = (first_name or "User").upper()
    return (
        f"👋 *{scp('WELCOME')}, {name} !!!*\n\n"
        f"🤖 ɪ ᴀᴍ 𓆩 *𝐓𝐄𝐋𝐄𝐆𝐑𝐀𝐌 𝐓𝐎 𝐏𝐇𝐎𝐍𝐄* 𓆪\n\n"
        f"📞 ɢᴇᴛ ᴘʜᴏɴᴇ ɴᴜᴍʙᴇʀ ᴏꜰ ᴀɴʏ ᴛɢ ᴜsᴇʀ\n"
        f"⚡ ꜰᴀꜱᴛ • ✨ ᴇᴀꜱʏ\n\n"
        f"💫 ᴜꜱᴇ ᴛʜᴇ ᴍᴇɴᴜ ʙᴇʟᴏᴡ ᴛᴏ ɴᴀᴠɪɢᴀᴛᴇ.\n\n"
        f"{LINE}\n"
        f"{E_STAR} *{scp('User ID')}:* `{user_id}`\n"
        f"{E_GEM} *{scp('Points')}:* {balance}\n"
        f"{E_REF} *{scp('Refer Code')}:* `{refer_code}`\n"
        f"{E_CROWN} *{scp('Owner')}:* @{ADMIN_USERNAME}\n"
        f"{LINE}"
    )

def send_welcome(chat_id, first_name, user_id, balance, refer_code):
    text = build_welcome_text(first_name, user_id, balance, refer_code)
    try:
        if os.path.exists(WELCOME_IMAGE_PATH):
            with open(WELCOME_IMAGE_PATH, 'rb') as img:
                bot.send_photo(chat_id, img, caption=text,
                               reply_markup=get_main_keyboard(user_id),
                               parse_mode="Markdown")
        else:
            bot.send_message(chat_id, text,
                             reply_markup=get_main_keyboard(user_id),
                             parse_mode="Markdown")
    except Exception as e:
        print(f"Welcome image error: {e}")
        bot.send_message(chat_id, text,
                         reply_markup=get_main_keyboard(user_id),
                         parse_mode="Markdown")

# ===================== /start =====================
@bot.message_handler(commands=['start'])
def start_command(message):
    user_id = message.from_user.id
    chat_id = message.chat.id

    if is_user_banned(user_id):
        bot.send_message(chat_id,
            f"╭━━━━━━━━━━━━━━━━━━╮\n"
            f"   {E_BAN} *{scp('YOU ARE BANNED')}* {E_BAN}\n"
            f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
            f"{E_WARN} {scp('Contact owner')}\n"
            f"{E_CROWN} @{ADMIN_USERNAME}",
            parse_mode="Markdown")
        return

    save_user(user_id, message.from_user.username or '',
              message.from_user.first_name or '', message.from_user.last_name or '')

    if not is_member(user_id):
        send_force_join(chat_id)
        return

    # Refer code from /start payload
    parts = message.text.split()
    if len(parts) > 1:
        payload = parts[1].strip()
        if payload.upper().startswith("REF"):
            user = get_user(user_id)
            if user and user.get('referred_by') is None:
                success, result = process_referral(user_id, payload)
                if success:
                    try:
                        bot.send_message(user_id,
                            f"🎯 *{scp('REFER APPLIED')}*\n\n"
                            f"{E_GIFT} *+{REFER_NEW_USER_BONUS} {scp('point added')}*\n"
                            f"{E_GEM} *{scp('Balance')}:* {current_balance(user_id)}",
                            parse_mode="Markdown")
                        bot.send_message(result,
                            f"🎉 *{scp('NEW REFERRAL')}*\n\n"
                            f"{E_TICK} *{scp('Someone joined with your code')}*\n"
                            f"{E_GIFT} *+{REFER_BONUS} {scp('point added')}*\n"
                            f"{E_GEM} *{scp('Balance')}:* {current_balance(result)}",
                            parse_mode="Markdown")
                    except: pass

    process_join_bonus(user_id)

    user = get_user(user_id)
    balance = current_balance(user_id)
    refer_code = user.get('refer_code') if user else 'N/A'
    send_welcome(chat_id, message.from_user.first_name, user_id, balance, refer_code)


def process_join_bonus(user_id):
    user = get_user(user_id)
    if not user or user.get('join_bonus_claimed'):
        return
    adjust_credits(user_id, JOIN_BONUS)
    conn = sqlite3.connect(DB_PATH)
    conn.execute('UPDATE users SET join_bonus_claimed=1 WHERE user_id=?', (user_id,))
    conn.commit(); conn.close()
    try:
        bot.send_message(user_id,
            f"╭━━━━━━━━━━━━━━━━━━╮\n"
            f"   {E_GIFT} *{scp('WELCOME BONUS')}* {E_GIFT}\n"
            f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
            f"{E_TICK} *{scp('You got')} {JOIN_BONUS} {scp('Free Point!')}*\n\n"
            f"{E_GEM} *{scp('Points')}:* {current_balance(user_id)}",
            parse_mode="Markdown")
    except: pass

# ===================== CHECK JOIN =====================
@bot.callback_query_handler(func=lambda call: call.data == "check_join")
def check_join_callback(call):
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    try: bot.answer_callback_query(call.id)
    except: pass

    if is_member(user_id):
        process_join_bonus(user_id)
        try: bot.delete_message(chat_id, call.message.message_id)
        except: pass
        user = get_user(user_id)
        balance = current_balance(user_id)
        refer_code = user.get('refer_code') if user else 'N/A'
        send_welcome(chat_id, call.from_user.first_name, user_id, balance, refer_code)
    else:
        try: bot.answer_callback_query(call.id, "❌ Please join first!", show_alert=True)
        except: pass

# ===================== REFER =====================
@bot.message_handler(func=lambda m: m.text == BTN_REFER)
def refer_handler(message):
    user_id = message.from_user.id
    if is_user_banned(user_id): return
    if not is_member(user_id):
        send_force_join(message.chat.id); return

    user = get_user(user_id)
    if not user:
        bot.send_message(message.chat.id, "❌ Try /start again")
        return

    refer_code = user.get('refer_code') or 'N/A'
    refer_count = user.get('refer_count', 0)
    bot_info = bot.get_me()
    refer_link = f"https://t.me/{bot_info.username}?start={refer_code}"

    text = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_REF} *{scp('REFER & EARN')}* {E_REF}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_GIFT} *{scp('Earn')} {REFER_BONUS} {scp('point per referral')}*\n\n"
        f"{LINE}\n"
        f"{E_STAR} *{scp('Your Refer Code')}:*\n"
        f"`{refer_code}`\n\n"
        f"{E_LINK} *{scp('Your Refer Link')}:*\n"
        f"`{refer_link}`\n\n"
        f"{LINE}\n"
        f"{E_USERS} *{scp('Total Referrals')}:* {refer_count}\n"
        f"{E_GEM} *{scp('Points Earned')}:* {refer_count * REFER_BONUS}\n\n"
        f"{LINE}\n"
        f"{E_BOLT} *{scp('How it works')}:*\n"
        f"• {scp('Share your link with friends')}\n"
        f"• {scp('They join & start the bot')}\n"
        f"• {scp('You get')} +{REFER_BONUS} {scp('point')}\n"
        f"• {scp('They get')} +{REFER_NEW_USER_BONUS} {scp('point')}"
    )

    kb = types.InlineKeyboardMarkup(row_width=1)
    share_url = f"https://t.me/share/url?url={refer_link}&text=🔥 Get any Telegram user's phone number with this bot!"
    kb.row(ikb("📤 sʜᴀʀᴇ ʟɪɴᴋ", style='success', url=share_url))

    wrapped_send_message(message.chat.id, text, reply_markup=kb, parse_mode="Markdown")

# ===================== BUY SOURCE CODE =====================
@bot.message_handler(func=lambda m: m.text == BTN_BUY_SRC)
def buy_src_handler(message):
    user_id = message.from_user.id
    if is_user_banned(user_id): return
    if not is_member(user_id):
        send_force_join(message.chat.id); return

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''INSERT INTO src_requests (user_id, username, first_name)
                 VALUES (?,?,?)''',
              (user_id, message.from_user.username or "N/A",
               message.from_user.first_name or "User"))
    conn.commit(); conn.close()

    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.row(ikb("📞 ᴅᴍ ᴛᴏ ʙᴜʏ", style='success', url=DEVELOPER_LINK))

    text = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_SRC} *{scp('BUY SOURCE CODE')}* {E_SRC}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_CARD} *{scp('Telegram to Phone SRC')}*\n\n"
        f"{LINE}\n"
        f"{E_STAR} *{scp('Features')}:*\n"
        f"• {scp('Full working source code')}\n"
        f"• {scp('TG → Phone lookup')}\n"
        f"• {scp('Refer & Earn system')}\n"
        f"• {scp('Credit system')}\n"
        f"• {scp('Buy credits + Redeem codes')}\n"
        f"• {scp('Payment verify (QR + UTR)')}\n"
        f"• {scp('Full admin panel')}\n"
        f"• {scp('Color buttons + Auto-delete')}\n\n"
        f"{LINE}\n"
        f"{E_MONEY} *{scp('Price')}:* ₹{SRC_PRICE}\n"
        f"{E_TICK} *{scp('Instant delivery')}*\n"
        f"{E_SHIELD} *{scp('Lifetime support')}*\n\n"
        f"{LINE}\n"
        f"{E_MSG} *{scp('DM FOR BUY')}* :\n"
        f"{E_CROWN} @{ADMIN_USERNAME}\n\n"
        f"{E_HEART_P} _{scp('Send')} /start {scp('to continue')}_"
    )

    wrapped_send_message(message.chat.id, text, reply_markup=kb, parse_mode="Markdown")

# ===================== OUTPUT FORMATTERS (STYLE 1) =====================
def format_success_output(result, tg_id, remaining):
    country_code = result.get('country_code', 'N/A')
    number = result.get('number', 'N/A')
    flag = result.get('flag', '')
    country = result.get('country', 'N/A')
    groups_count = result.get('groups_count', 0)
    contacts_count = len(result.get('contacts') or [])
    names_count = len(result.get('name_history') or [])

    names_lines = ""
    for n in (result.get('name_history') or [])[:2]:
        nm = n.get('names') or 'N/A'
        un = n.get('username') or 'N/A'
        names_lines += f"  • {nm} ({un})\n"

    groups_lines = ""
    for g in (result.get('groups') or [])[:3]:
        groups_lines += f"  • {g.get('name', 'N/A')}\n"

    text = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   ✔️ ɴᴜᴍʙᴇʀ ꜰᴏᴜɴᴅ ✔️\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"🆔 TG ID: `{tg_id}`\n"
        f"🌍 Country Code: `{country_code}`\n"
        f"📞 Phone Number: `{number}`\n"
        f"🚩 Country: {country} {flag}\n"
        f"👥 Groups: {groups_count}\n"
        f"💬 Contacts: {contacts_count}\n"
        f"📌 Names: {names_count}\n"
    )
    if names_lines:
        text += f"\n{LINE}\n📌 Recent Names:\n{names_lines}"
    if groups_lines:
        text += f"\n{LINE}\n👥 Recent Groups:\n{groups_lines}"
    text += (
        f"\n{LINE}\n"
        f"💎 Points Left: {remaining}\n"
        f"👑 Owner: @{ADMIN_USERNAME}\n\n"
        f"⏱️ _Auto-delete in {AUTO_DELETE_SECONDS}s_"
    )
    return text


def format_error_output(tg_id, refunded_balance):
    return (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   ❌ ɴᴜᴍʙᴇʀ ɴᴏᴛ ꜰᴏᴜɴᴅ ❌\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"🆔 TG ID: `{tg_id}`\n\n"
        f"{LINE}\n"
        f"💎 Balance: {refunded_balance}\n"
        f"✔️ Points Refunded\n\n"
        f"👑 Contact: @{ADMIN_USERNAME}"
    )

# ===================== PHONE LOOKUP =====================
@bot.message_handler(func=lambda m: m.text == BTN_PHONE_LOOKUP)
def phone_lookup_start(message):
    user_id = message.from_user.id
    if is_user_banned(user_id): return
    if not is_member(user_id):
        send_force_join(message.chat.id); return

    balance = current_balance(user_id)
    if balance < SEARCH_COST:
        kb = types.InlineKeyboardMarkup()
        kb.row(ikb("🛒 ʙᴜʏ ᴘᴏɪɴᴛs", style='primary', callback_data="open_buy"))
        kb.row(ikb("🎯 ʀᴇꜰᴇʀ & ᴇᴀʀɴ ꜰʀᴇᴇ", style='success', callback_data="open_refer"))
        wrapped_send_message(message.chat.id,
            f"╭━━━━━━━━━━━━━━━━━━╮\n"
            f"   {E_CROSS} *{scp('LOW POINTS')}* {E_CROSS}\n"
            f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
            f"{E_WARN} *{scp('You need')} {SEARCH_COST} {scp('point')}*\n"
            f"{E_GEM} *{scp('Your balance')}:* {balance}\n\n"
            f"{E_GIFT} {scp('Buy points or refer friends!')}",
            reply_markup=kb, parse_mode="Markdown")
        return

    text = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_CARD} *{scp('PHONE LOOKUP')}* {E_CARD}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_GEM} *Points:* {balance}\n"
        f"{E_MONEY} *Cost:* {SEARCH_COST} Point\n\n"
        f"{LINE}\n"
        f"{E_MSG} {scp('Send Telegram User ID')}\n"
        f"{E_PIN} {scp('Example')}: `8518042438`\n\n"
        f"{E_WARN} _{scp('Get phone number of this TG ID')}_"
    )
    msg = bot.send_message(message.chat.id, text, reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    bot.register_next_step_handler(msg, process_phone_lookup)


def process_phone_lookup(message):
    user_id = message.from_user.id
    text = message.text.strip()

    if message.text == BTN_CANCEL or message.text in [BTN_PHONE_LOOKUP, BTN_BALANCE,
                                                        BTN_BUY_CREDITS, BTN_REFER,
                                                        BTN_REDEEM, BTN_ADMIN, BTN_BUY_SRC]:
        bot.send_message(message.chat.id, f"{E_CROSS} *{scp('Cancelled')}*",
                        reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")
        return

    tg_id = re.sub(r"\D", "", text)
    if not re.match(r'^\d{5,15}$', tg_id):
        msg = bot.send_message(message.chat.id,
            f"{E_CROSS} *{scp('Invalid Telegram User ID!')}*\n\n"
            f"{E_PIN} Send numeric Telegram user ID\n"
            f"{E_PIN} Example: `8518042438`",
            reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
        bot.register_next_step_handler(msg, process_phone_lookup)
        return

    remaining = consume_credits(user_id, SEARCH_COST)
    if remaining is None:
        bot.send_message(message.chat.id, f"{E_CROSS} *{scp('Insufficient points')}*",
                        reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")
        return

    loading = bot.send_message(message.chat.id,
        f"🔄 *{scp('SEARCHING')}...*\n\n"
        f"🆔 `{tg_id}`\n"
        f"⚡ {scp('Please wait...')}",
        parse_mode="Markdown")

    result = get_phone_from_telegram(tg_id)

    try: bot.delete_message(message.chat.id, loading.message_id)
    except: pass

    # ⭐ SUCCESS
    if result.get("success"):
        text_out = format_success_output(result, tg_id, remaining)
        wrapped_send_message(message.chat.id, text_out,
                            reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")

    # ⭐ NOT FOUND — refund credit
    else:
        adjust_credits(user_id, SEARCH_COST)
        refunded_balance = current_balance(user_id)
        text_out = format_error_output(tg_id, refunded_balance)
        wrapped_send_message(message.chat.id, text_out,
                            reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")

# ===================== BALANCE =====================
@bot.message_handler(func=lambda m: m.text == BTN_BALANCE)
def balance_handler(message):
    user_id = message.from_user.id
    if is_user_banned(user_id): return
    if not is_member(user_id):
        send_force_join(message.chat.id); return

    balance = current_balance(user_id)
    user = get_user(user_id)

    text = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_MONEY} *{scp('MY BALANCE')}* {E_MONEY}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_GEM} *Points:* {balance}\n"
        f"{E_STATS} *Total Searches:* {user.get('total_searches', 0) if user else 0}\n"
        f"{E_REF} *Referrals:* {user.get('refer_count', 0) if user else 0}\n\n"
        f"{LINE}\n"
        f"{E_BOLT} *Cost:* {SEARCH_COST} Point per lookup"
    )
    wrapped_send_message(message.chat.id, text, reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")

# ===================== BUY CREDITS =====================
@bot.message_handler(func=lambda m: m.text == BTN_BUY_CREDITS)
def buy_handler(message):
    user_id = message.from_user.id
    if is_user_banned(user_id): return
    if not is_member(user_id):
        send_force_join(message.chat.id); return

    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.row(
        ikb("💎 10 ᴘᴛs ➜ ₹30", 'primary', callback_data="buy_1"),
        ikb("💎 30 ᴘᴛs ➜ ₹75", 'primary', callback_data="buy_2")
    )
    kb.row(
        ikb("🔥 50 ᴘᴛs ➜ ₹150", 'primary', callback_data="buy_3"),
        ikb("🔥 180 ᴘᴛs ➜ ₹300", 'primary', callback_data="buy_4")
    )
    kb.row(
        ikb("💎 500 ᴘᴛs ➜ ₹750", 'primary', callback_data="buy_5"),
        ikb("👑 1200 ᴘᴛs ➜ ₹1500", 'danger', callback_data="buy_6")
    )
    kb.row(ikb("♾️ ᴜɴʟɪᴍɪᴛᴇᴅ 1 ᴍᴏɴᴛʜ ➜ ₹2500", 'danger', callback_data="buy_unlimited"))
    kb.row(ikb("📞 ᴘᴀʏᴍᴇɴᴛ / ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ", 'primary', url=DEVELOPER_LINK))

    text = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_CART} *{scp('BUY POINTS')}* {E_CART}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_SPARKLES} *{scp('Choose your plan below')}*\n\n"
        f"{LINE}\n"
        f"{E_GEM} *{scp('Available Plans')}:*\n"
        f"{LINE}\n\n"
        f"💎 *10 Points* ➜ ₹30\n"
        f"     _{scp('Best for starters')}_\n\n"
        f"💎 *30 Points* ➜ ₹75\n"
        f"     _{scp('Save 17%')}_\n\n"
        f"🔥 *50 Points* ➜ ₹150 ⭐\n"
        f"     _{scp('POPULAR - Save 33%')}_\n\n"
        f"🔥 *180 Points* ➜ ₹300 ⭐⭐\n"
        f"     _{scp('BEST VALUE - Save 45%')}_\n\n"
        f"💎 *500 Points* ➜ ₹750\n"
        f"     _{scp('Save 50%')}_\n\n"
        f"👑 *1200 Points* ➜ ₹1500 🏆\n"
        f"     _{scp('MEGA DEAL - Save 60%')}_\n\n"
        f"♾️ *Unlimited 1 Month* ➜ ₹2500\n"
        f"     _{scp('Best for dealers')}_\n\n"
        f"{LINE}\n"
        f"{E_BOLT} *{scp('Each Search')}:* {SEARCH_COST} Point\n"
        f"{E_WARN} *{scp('Offer valid today only!')}* ⏰"
    )
    wrapped_send_message(message.chat.id, text, reply_markup=kb, parse_mode="Markdown")


@bot.callback_query_handler(func=lambda call: call.data.startswith("buy_"))
def buy_plan_callback(call):
    plan_id = call.data.replace("buy_", "")

    if plan_id not in PLANS:
        bot.answer_callback_query(call.id, "Invalid plan!")
        return

    plan = PLANS[plan_id]
    points = plan["credits"]
    price = plan["price"]
    label = plan["label"]

    try: bot.answer_callback_query(call.id, "✅ Plan selected!")
    except: pass

    caption = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_MONEY} *{scp('PAYMENT')}* {E_MONEY}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_GEM} *{scp('Plan')}:* {label}\n"
        f"{E_MONEY} *{scp('Amount')}:* ₹{price}\n"
        f"{E_STAR} *{scp('You will get')}:* {points if points < 9999 else 'Unlimited'} Points\n\n"
        f"{LINE}\n"
        f"{E_ARROW} *{scp('Step 1')}:* Scan QR & Pay ₹{price}\n"
        f"{E_ARROW} *{scp('Step 2')}:* Copy UTR / Txn ID\n"
        f"{E_ARROW} *{scp('Step 3')}:* Send UTR here to verify\n\n"
        f"{LINE}\n"
        f"{E_MOBILE} *{scp('UPI ID')}:* `{UPI_ID}`\n"
        f"{E_USERS} *{scp('Name')}:* {UPI_NAME}\n\n"
        f"{LINE}\n"
        f"{E_WARN} _{scp('Send UTR after payment to auto-verify')}_"
    )

    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.row(ikb("✅ ɪ ᴘᴀɪᴅ - sᴇɴᴅ ᴜᴛʀ", style='success', callback_data=f"utr_{plan_id}"))
    kb.row(ikb("📞 ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ", style='primary', url=DEVELOPER_LINK))
    kb.row(ikb("❌ ᴄʟᴏsᴇ", style='danger', callback_data="close_msg"))

    try:
        if os.path.exists(QR_IMAGE_PATH):
            with open(QR_IMAGE_PATH, 'rb') as qr:
                bot.send_photo(call.message.chat.id, qr, caption=caption,
                               reply_markup=kb, parse_mode="Markdown")
        else:
            bot.send_message(call.message.chat.id, caption,
                             reply_markup=kb, parse_mode="Markdown")
    except Exception as e:
        print(f"QR send error: {e}")
        bot.send_message(call.message.chat.id, caption,
                         reply_markup=kb, parse_mode="Markdown")


@bot.callback_query_handler(func=lambda call: call.data.startswith("utr_"))
def utr_input_prompt(call):
    plan_id = call.data.replace("utr_", "")
    if plan_id not in PLANS:
        bot.answer_callback_query(call.id, "Invalid plan!"); return

    try: bot.answer_callback_query(call.id)
    except: pass

    plan = PLANS[plan_id]
    bot.send_message(call.message.chat.id,
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_MSG} *{scp('SEND UTR')}* {E_MSG}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_GEM} *{scp('Plan')}:* {plan['label']}\n"
        f"{E_MONEY} *{scp('Amount')}:* ₹{plan['price']}\n\n"
        f"{LINE}\n"
        f"{E_PIN} {scp('Send your UTR / Txn ID')}\n"
        f"{E_PIN} {scp('Example')}: `123456789012`\n\n"
        f"{E_WARN} _{scp('Payment will be auto-verified')}_",
        reply_markup=get_cancel_keyboard(), parse_mode="Markdown")

    bot.register_next_step_handler(call.message, process_utr, plan_id)


def process_utr(message, plan_id):
    user_id = message.from_user.id
    text = message.text.strip()

    if text == BTN_CANCEL or text in [BTN_PHONE_LOOKUP, BTN_BALANCE, BTN_BUY_CREDITS,
                                       BTN_REFER, BTN_REDEEM, BTN_ADMIN, BTN_BUY_SRC]:
        bot.send_message(message.chat.id, f"{E_CROSS} *{scp('Cancelled')}*",
                        reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")
        return

    utr = re.sub(r"\s+", "", text)
    if not re.match(r'^[A-Za-z0-9]{8,30}$', utr):
        msg = bot.send_message(message.chat.id,
            f"{E_CROSS} *{scp('Invalid UTR!')}*\n\n"
            f"{E_PIN} Send valid UTR / Txn ID",
            reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
        bot.register_next_step_handler(msg, process_utr, plan_id)
        return

    plan = PLANS[plan_id]
    price = plan["price"]
    points = plan["credits"]

    loading = bot.send_message(message.chat.id,
        f"🔄 *{scp('VERIFYING')}...*\n\n"
        f"🆔 `{utr}`\n"
        f"💰 ₹{price}\n"
        f"⚡ {scp('Please wait...')}",
        parse_mode="Markdown")

    conn = sqlite3.connect(DB_PATH)
    dup = conn.execute('SELECT 1 FROM payment_txns WHERE txn_id=?', (utr,)).fetchone()
    conn.close()
    if dup:
        try: bot.delete_message(message.chat.id, loading.message_id)
        except: pass
        bot.send_message(message.chat.id,
            f"{E_CROSS} *{scp('UTR already used!')}*",
            reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")
        return

    result = verify_payment(utr, price)

    try: bot.delete_message(message.chat.id, loading.message_id)
    except: pass

    conn = sqlite3.connect(DB_PATH)
    if result.get("success"):
        conn.execute('''INSERT INTO payment_txns (user_id, txn_id, amount, points, plan, status)
                        VALUES (?,?,?,?,?,?)''',
                     (user_id, utr, price, points, plan["label"], 'approved'))
        conn.commit()
        conn.close()

        if points >= 9999:
            new_bal = adjust_credits(user_id, 9999)
            added_text = "Unlimited (9999)"
        else:
            new_bal = adjust_credits(user_id, points)
            added_text = f"+{points}"

        bot.send_message(message.chat.id,
            f"╭━━━━━━━━━━━━━━━━━━╮\n"
            f"   {E_TICK} *{scp('PAYMENT VERIFIED')}* {E_TICK}\n"
            f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
            f"{E_SPARKLES} *{scp('Points added successfully!')}*\n\n"
            f"{E_ID} *UTR:* `{utr}`\n"
            f"{E_GEM} *{scp('Added')}:* {added_text}\n"
            f"{E_MONEY} *{scp('New Balance')}:* {new_bal}\n\n"
            f"{LINE}\n"
            f"{E_HEART_P} _{scp('Thank you for your purchase!')}_",
            reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")

        try:
            bot.send_message(ADMIN_USER_ID,
                f"✅ *AUTO PAYMENT VERIFIED*\n\n"
                f"👤 User: `{user_id}`\n"
                f"💎 Plan: {plan['label']}\n"
                f"💰 Amount: ₹{price}\n"
                f"🆔 UTR: `{utr}`\n"
                f"✅ Added: {added_text}",
                parse_mode="Markdown")
        except: pass
    else:
        conn.execute('''INSERT INTO payment_txns (user_id, txn_id, amount, points, plan, status)
                        VALUES (?,?,?,?,?,?)''',
                     (user_id, utr, price, points, plan["label"], 'failed'))
        conn.commit()
        conn.close()

        bot.send_message(message.chat.id,
            f"╭━━━━━━━━━━━━━━━━━━╮\n"
            f"   {E_CROSS} *{scp('VERIFICATION FAILED')}* {E_CROSS}\n"
            f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
            f"{E_WARN} *{scp('Reason')}:* {result.get('error', 'Not verified')}\n\n"
            f"{E_ID} *UTR:* `{utr}`\n"
            f"{E_MONEY} *Amount:* ₹{price}\n\n"
            f"{LINE}\n"
            f"{E_ARROW} {scp('Make sure you paid exact amount')}\n"
            f"{E_ARROW} {scp('Wait 5-10 min after payment')}\n"
            f"{E_ARROW} {scp('Contact owner if issue persists')}\n\n"
            f"{E_CROWN} @{ADMIN_USERNAME}",
            reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")

        try:
            bot.send_message(ADMIN_USER_ID,
                f"⚠️ *PAYMENT VERIFY FAILED*\n\n"
                f"👤 User: `{user_id}`\n"
                f"💎 Plan: {plan['label']}\n"
                f"💰 Amount: ₹{price}\n"
                f"🆔 UTR: `{utr}`\n"
                f"❌ Error: {result.get('error', 'Unknown')}",
                parse_mode="Markdown")
        except: pass


@bot.callback_query_handler(func=lambda call: call.data == "close_msg")
def close_msg(call):
    try: bot.answer_callback_query(call.id, "Closed")
    except: pass
    try: bot.delete_message(call.message.chat.id, call.message.message_id)
    except: pass


@bot.callback_query_handler(func=lambda call: call.data == "open_buy")
def open_buy(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    buy_handler(call.message)


@bot.callback_query_handler(func=lambda call: call.data == "open_refer")
def open_refer(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    refer_handler(call.message)

# ===================== REDEEM =====================
@bot.message_handler(func=lambda m: m.text == BTN_REDEEM)
def redeem_start(message):
    user_id = message.from_user.id
    if is_user_banned(user_id): return
    if not is_member(user_id):
        send_force_join(message.chat.id); return

    text = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_GIFT} *{scp('REDEEM CODE')}* {E_GIFT}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_MSG} {scp('Send your redeem code')}\n"
        f"{E_PIN} Example: `ABC123XYZ789`"
    )
    msg = bot.send_message(message.chat.id, text, reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    bot.register_next_step_handler(msg, process_redeem)


def process_redeem(message):
    user_id = message.from_user.id
    code = message.text.strip().upper()

    if message.text == BTN_CANCEL or message.text in [BTN_PHONE_LOOKUP, BTN_BALANCE,
                                                        BTN_BUY_CREDITS, BTN_REFER,
                                                        BTN_REDEEM, BTN_ADMIN, BTN_BUY_SRC]:
        bot.send_message(message.chat.id, f"{E_CROSS} *{scp('Cancelled')}*",
                        reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")
        return

    success, credits, msg_text = redeem_code(code, user_id)

    if success:
        new_bal = current_balance(user_id)
        wrapped_send_message(message.chat.id,
            f"╭━━━━━━━━━━━━━━━━━━╮\n"
            f"   {E_TICK} *{scp('CODE REDEEMED')}* {E_TICK}\n"
            f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
            f"{E_GEM} *Points Added:* +{credits}\n"
            f"{E_MONEY} *New Balance:* {new_bal}",
            reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")
    else:
        wrapped_send_message(message.chat.id,
            f"╭━━━━━━━━━━━━━━━━━━╮\n"
            f"   {E_CROSS} *{scp('REDEEM FAILED')}* {E_CROSS}\n"
            f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
            f"{E_WARN} *Reason:* {msg_text}",
            reply_markup=get_main_keyboard(user_id), parse_mode="Markdown")

# ===================== ADMIN PANEL =====================
@bot.message_handler(func=lambda m: m.text == BTN_ADMIN and m.from_user.id == ADMIN_USER_ID)
def admin_panel(message):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    total_users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_banned = c.execute("SELECT COUNT(*) FROM banned_users").fetchone()[0]
    total_credits = c.execute("SELECT COALESCE(SUM(credits),0) FROM users").fetchone()[0]
    total_searches = c.execute("SELECT COALESCE(SUM(total_searches),0) FROM users").fetchone()[0]
    active_codes = c.execute("SELECT COUNT(*) FROM redeem_codes WHERE active=1").fetchone()[0]
    src_pending = c.execute("SELECT COUNT(*) FROM src_requests WHERE status='pending'").fetchone()[0]
    total_txns = c.execute("SELECT COUNT(*) FROM payment_txns WHERE status='approved'").fetchone()[0]
    total_revenue = c.execute("SELECT COALESCE(SUM(amount),0) FROM payment_txns WHERE status='approved'").fetchone()[0]
    total_refers = c.execute("SELECT COALESCE(SUM(refer_count),0) FROM users").fetchone()[0]
    conn.close()

    text = (
        f"╭━━━━━━━━━━━━━━━━━━╮\n"
        f"   {E_CROWN} *{scp('ADMIN PANEL')}* {E_CROWN}\n"
        f"╰━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{E_USERS} *Users:* {total_users}\n"
        f"{E_BAN} *Banned:* {total_banned}\n"
        f"{E_GEM} *Credits:* {round(total_credits, 2)}\n"
        f"{E_SEARCH} *Searches:* {total_searches}\n"
        f"{E_REF} *Referrals:* {total_refers}\n"
        f"{E_GIFT} *Codes:* {active_codes}\n"
        f"{E_SRC} *SRC Requests:* {src_pending}\n"
        f"{E_MONEY} *Paid Txns:* {total_txns}\n"
        f"💵 *Revenue:* ₹{round(total_revenue, 2)}\n\n"
        f"{LINE}\n"
        f"{E_BOLT} *Config:*\n"
        f"• Search Cost: {SEARCH_COST} point\n"
        f"• Join Bonus: {JOIN_BONUS} point\n"
        f"• Refer Bonus: {REFER_BONUS} point\n"
        f"• SRC Price: ₹{SRC_PRICE}"
    )
    bot.send_message(message.chat.id, text, reply_markup=get_admin_keyboard(), parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "📣 ʙʀᴏᴀᴅᴄᴀsᴛ" and m.from_user.id == ADMIN_USER_ID)
def admin_broadcast_start(message):
    msg = bot.send_message(message.chat.id, "Send message to broadcast",
        reply_markup=get_cancel_keyboard())
    bot.register_next_step_handler(msg, admin_broadcast_process)

def admin_broadcast_process(message):
    if message.text == BTN_CANCEL:
        bot.send_message(message.chat.id, "Cancelled", reply_markup=get_admin_keyboard()); return
    users = get_all_users()
    sent = 0; failed = 0
    for uid in users:
        try:
            if message.photo:
                bot.send_photo(uid, message.photo[-1].file_id, caption=message.caption or "", parse_mode="Markdown")
            elif message.text:
                bot.send_message(uid, message.text, parse_mode="Markdown")
            sent += 1
        except: failed += 1
        time.sleep(0.05)
    bot.send_message(message.chat.id, f"✅ Sent: {sent} | Failed: {failed}",
                    reply_markup=get_admin_keyboard())


@bot.message_handler(func=lambda m: m.text == "📊 sᴛᴀᴛs" and m.from_user.id == ADMIN_USER_ID)
def admin_stats(message):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    tu = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    tc = c.execute("SELECT COALESCE(SUM(credits),0) FROM users").fetchone()[0]
    ts = c.execute("SELECT COALESCE(SUM(total_searches),0) FROM users").fetchone()[0]
    tb = c.execute("SELECT COUNT(*) FROM banned_users").fetchone()[0]
    tr = c.execute("SELECT COALESCE(SUM(amount),0) FROM payment_txns WHERE status='approved'").fetchone()[0]
    conn.close()
    bot.send_message(message.chat.id,
        f"📊 *STATS*\n\n👥 Users: {tu}\n💎 Credits: {round(tc, 2)}\n🔍 Searches: {ts}\n🚫 Banned: {tb}\n💰 Revenue: ₹{round(tr, 2)}",
        reply_markup=get_admin_keyboard(), parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "👥 ᴜsᴇʀs ʟɪsᴛ" and m.from_user.id == ADMIN_USER_ID)
def admin_users_list(message):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute('SELECT user_id, first_name, credits FROM users ORDER BY credits DESC LIMIT 50')
    users = c.fetchall()
    conn.close()
    text = "👥 *USERS*\n\n"
    for u in users:
        text += f"• `{u['user_id']}` — *{u['first_name'] or 'User'}* ({u['credits']}c)\n"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "🚫 ʙᴀɴɴᴇᴅ ʟɪsᴛ" and m.from_user.id == ADMIN_USER_ID)
def admin_banned_list(message):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT user_id, first_name, reason FROM banned_users')
    users = c.fetchall()
    conn.close()
    if not users:
        bot.send_message(message.chat.id, "No banned users", reply_markup=get_admin_keyboard()); return
    text = "🚫 *BANNED*\n\n"
    for u in users:
        text += f"• `{u[0]}` — *{u[1] or 'User'}*\n   _{u[2] or 'No reason'}_\n\n"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "💎 ᴀᴅᴅ ᴄʀᴇᴅɪᴛs" and m.from_user.id == ADMIN_USER_ID)
def admin_add_credits(message):
    msg = bot.send_message(message.chat.id, "Format: `user_id amount`",
        reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    bot.register_next_step_handler(msg, admin_add_credits_process)

def admin_add_credits_process(message):
    if message.text == BTN_CANCEL:
        bot.send_message(message.chat.id, "Cancelled", reply_markup=get_admin_keyboard()); return
    parts = message.text.split()
    if len(parts) != 2:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    try:
        uid = int(parts[0]); amt = float(parts[1])
    except:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    new_bal = adjust_credits(uid, amt)
    if new_bal is None:
        bot.send_message(message.chat.id, "❌ Not found", reply_markup=get_admin_keyboard()); return
    bot.send_message(message.chat.id, f"✅ Added {amt} to `{uid}`\nBalance: {new_bal}",
                    reply_markup=get_admin_keyboard(), parse_mode="Markdown")
    try: bot.send_message(uid, f"💎 +{amt}\nBalance: {new_bal}", parse_mode="Markdown")
    except: pass


@bot.message_handler(func=lambda m: m.text == "❌ ʀᴇᴍᴏᴠᴇ ᴄʀᴇᴅɪᴛs" and m.from_user.id == ADMIN_USER_ID)
def admin_remove_credits(message):
    msg = bot.send_message(message.chat.id, "Format: `user_id amount`",
        reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    bot.register_next_step_handler(msg, admin_remove_credits_process)

def admin_remove_credits_process(message):
    if message.text == BTN_CANCEL:
        bot.send_message(message.chat.id, "Cancelled", reply_markup=get_admin_keyboard()); return
    parts = message.text.split()
    if len(parts) != 2:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    try:
        uid = int(parts[0]); amt = float(parts[1])
    except:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    new_bal = adjust_credits(uid, -amt)
    if new_bal is None:
        bot.send_message(message.chat.id, "❌ Not found", reply_markup=get_admin_keyboard()); return
    bot.send_message(message.chat.id, f"✅ Removed {amt} from `{uid}`\nBalance: {new_bal}",
                    reply_markup=get_admin_keyboard(), parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "🚫 ʙᴀɴ ᴜsᴇʀ" and m.from_user.id == ADMIN_USER_ID)
def admin_ban(message):
    msg = bot.send_message(message.chat.id, "Format: `user_id reason`",
        reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    bot.register_next_step_handler(msg, admin_ban_process)

def admin_ban_process(message):
    if message.text == BTN_CANCEL:
        bot.send_message(message.chat.id, "Cancelled", reply_markup=get_admin_keyboard()); return
    parts = message.text.split(maxsplit=1)
    if not parts:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    try: uid = int(parts[0])
    except:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    reason = parts[1] if len(parts) > 1 else "Violation"
    user = get_user(uid)
    if not user:
        bot.send_message(message.chat.id, "❌ Not found", reply_markup=get_admin_keyboard()); return
    ban_user(uid, user.get('username', ''), user.get('first_name', ''),
             user.get('last_name', ''), ADMIN_USER_ID, reason)
    bot.send_message(message.chat.id, f"✅ Banned `{uid}`", reply_markup=get_admin_keyboard(), parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "✅ ᴜɴʙᴀɴ ᴜsᴇʀ" and m.from_user.id == ADMIN_USER_ID)
def admin_unban(message):
    msg = bot.send_message(message.chat.id, "Send user ID", reply_markup=get_cancel_keyboard())
    bot.register_next_step_handler(msg, admin_unban_process)

def admin_unban_process(message):
    if message.text == BTN_CANCEL:
        bot.send_message(message.chat.id, "Cancelled", reply_markup=get_admin_keyboard()); return
    try: uid = int(message.text.strip())
    except:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    if unban_user(uid):
        bot.send_message(message.chat.id, f"✅ Unbanned `{uid}`", reply_markup=get_admin_keyboard(), parse_mode="Markdown")
    else:
        bot.send_message(message.chat.id, "❌ Not banned", reply_markup=get_admin_keyboard())


@bot.message_handler(func=lambda m: m.text == "🎁 ɢᴇɴ ᴄᴏᴅᴇ" and m.from_user.id == ADMIN_USER_ID)
def admin_gen_code(message):
    msg = bot.send_message(message.chat.id, "Format: `credits max_uses days`\nExample: `10 5 7`",
        reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    bot.register_next_step_handler(msg, admin_gen_code_process)

def admin_gen_code_process(message):
    if message.text == BTN_CANCEL:
        bot.send_message(message.chat.id, "Cancelled", reply_markup=get_admin_keyboard()); return
    parts = message.text.split()
    if len(parts) != 3:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    try:
        credits = int(parts[0]); uses = int(parts[1]); days = int(parts[2])
    except:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    code = create_redeem_code(credits, uses, days, ADMIN_USER_ID)
    bot.send_message(message.chat.id,
        f"✅ *Code Generated*\n\n🎫 `{code}`\n💎 {credits} points\n🔢 {uses} uses\n📅 {days} days",
        reply_markup=get_admin_keyboard(), parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "📋 ᴄᴏᴅᴇs ʟɪsᴛ" and m.from_user.id == ADMIN_USER_ID)
def admin_codes_list(message):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT code, credits, max_uses, used_count, active FROM redeem_codes ORDER BY created_at DESC LIMIT 20')
    rows = c.fetchall()
    conn.close()
    if not rows:
        bot.send_message(message.chat.id, "No codes", reply_markup=get_admin_keyboard()); return
    text = "🎁 *CODES*\n\n"
    for r in rows:
        status = "✅" if r[4] else "❌"
        text += f"{status} `{r[0]}` — {r[1]}c / {r[3]}/{r[2]}\n"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "💰 ᴘᴇɴᴅɪɴɢ ʙᴜʏs" and m.from_user.id == ADMIN_USER_ID)
def admin_pending(message):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT id, user_id, username, plan, points, price FROM buy_requests WHERE status="pending" ORDER BY created_at DESC LIMIT 20')
    rows = c.fetchall()
    conn.close()
    if not rows:
        bot.send_message(message.chat.id, "No pending", reply_markup=get_admin_keyboard()); return
    text = "💰 *PENDING*\n\n"
    for r in rows:
        text += f"• `#{r[0]}` User `{r[1]}` (@{r[2]})\n   {r[3]} — ₹{r[5]}\n\n"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "💻 sʀᴄ ʀᴇǫᴜᴇsᴛs" and m.from_user.id == ADMIN_USER_ID)
def admin_src_requests(message):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT id, user_id, username, first_name, status, created_at FROM src_requests ORDER BY created_at DESC LIMIT 20')
    rows = c.fetchall()
    conn.close()
    if not rows:
        bot.send_message(message.chat.id, "No SRC requests", reply_markup=get_admin_keyboard()); return
    text = "💻 *SOURCE CODE REQUESTS*\n\n"
    for r in rows:
        status_icon = "⏳" if r[4] == 'pending' else "✅"
        text += f"{status_icon} `#{r[0]}` — `{r[1]}` (@{r[2]})\n   {r[3]} — ₹{SRC_PRICE}\n\n"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "📨 ᴍsɢ ᴜsᴇʀ" and m.from_user.id == ADMIN_USER_ID)
def admin_msg_user(message):
    msg = bot.send_message(message.chat.id, "Format: `user_id message`",
        reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    bot.register_next_step_handler(msg, admin_msg_user_process)

def admin_msg_user_process(message):
    if message.text == BTN_CANCEL:
        bot.send_message(message.chat.id, "Cancelled", reply_markup=get_admin_keyboard()); return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    try: uid = int(parts[0])
    except:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    try:
        bot.send_message(uid, f"📣 *Message from Admin*\n\n{parts[1]}", parse_mode="Markdown")
        bot.send_message(message.chat.id, "✅ Sent", reply_markup=get_admin_keyboard())
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Failed: {e}", reply_markup=get_admin_keyboard())


@bot.message_handler(func=lambda m: m.text == "🔍 ᴄʜᴇᴄᴋ ᴜsᴇʀ" and m.from_user.id == ADMIN_USER_ID)
def admin_check_user(message):
    msg = bot.send_message(message.chat.id, "Send user ID", reply_markup=get_cancel_keyboard())
    bot.register_next_step_handler(msg, admin_check_user_process)

def admin_check_user_process(message):
    if message.text == BTN_CANCEL:
        bot.send_message(message.chat.id, "Cancelled", reply_markup=get_admin_keyboard()); return
    try: uid = int(message.text.strip())
    except:
        bot.send_message(message.chat.id, "❌ Invalid", reply_markup=get_admin_keyboard()); return
    user = get_user(uid)
    if not user:
        bot.send_message(message.chat.id, "❌ Not found", reply_markup=get_admin_keyboard()); return
    text = (
        f"👤 *USER INFO*\n\n"
        f"🆔 `{user['user_id']}`\n"
        f"💬 @{user.get('username', 'N/A')}\n"
        f"👥 *{user.get('first_name', 'User')}*\n"
        f"💎 Credits: {user.get('credits', 0)}\n"
        f"🔍 Searches: {user.get('total_searches', 0)}\n"
        f"🎯 Referrals: {user.get('refer_count', 0)}"
    )
    bot.send_message(message.chat.id, text, reply_markup=get_admin_keyboard(), parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "💾 ʙᴀᴄᴋᴜᴘ ᴅʙ" and m.from_user.id == ADMIN_USER_ID)
def admin_backup(message):
    try:
        with open(DB_PATH, 'rb') as f:
            bot.send_document(message.chat.id, f, caption="📄 Database Backup")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Failed: {e}", reply_markup=get_admin_keyboard())


@bot.message_handler(func=lambda m: m.text == "📊 ᴛᴏᴘ ᴜsᴇʀs" and m.from_user.id == ADMIN_USER_ID)
def admin_top_users(message):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT user_id, first_name, credits, total_searches FROM users ORDER BY total_searches DESC LIMIT 10')
    rows = c.fetchall()
    conn.close()
    text = "🏆 *TOP USERS*\n\n"
    for i, r in enumerate(rows, 1):
        text += f"{i}. `{r[0]}` — *{r[1] or 'User'}* ({r[3]} searches)\n"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "📈 ᴛᴏᴅᴀʏ sᴛᴀᴛs" and m.from_user.id == ADMIN_USER_ID)
def admin_today_stats(message):
    today = date.today().isoformat()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    try:
        c.execute("SELECT COUNT(*) FROM users WHERE DATE(date_joined)=?", (today,))
        new_users = c.fetchone()[0]
    except: new_users = 0
    total = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    today_revenue = c.execute("SELECT COALESCE(SUM(amount),0) FROM payment_txns WHERE status='approved' AND DATE(created_at)=?", (today,)).fetchone()[0]
    conn.close()
    bot.send_message(message.chat.id,
        f"📈 *TODAY*\n\nNew Users: {new_users}\nTotal Users: {total}\nRevenue: ₹{round(today_revenue, 2)}\nDate: {today}",
        reply_markup=get_admin_keyboard(), parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "🧹 ᴄʟᴇᴀʀ ᴘᴇɴᴅɪɴɢ" and m.from_user.id == ADMIN_USER_ID)
def admin_clear_pending(message):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('DELETE FROM buy_requests WHERE status="pending"')
    count = c.rowcount
    conn.commit(); conn.close()
    bot.send_message(message.chat.id, f"✅ Cleared {count} pending buys",
                    reply_markup=get_admin_keyboard())


@bot.message_handler(func=lambda m: m.text == "🔄 ᴘɪɴɢ ᴀᴘɪ" and m.from_user.id == ADMIN_USER_ID)
def admin_ping_api(message):
    try:
        r = get_phone_from_telegram("8518042438")
        if r:
            bot.send_message(message.chat.id,
                f"✅ *API Status*\n\nPhone API: Online\nResponse: {r.get('response_ms', 'N/A')}ms",
                reply_markup=get_admin_keyboard(), parse_mode="Markdown")
        else:
            bot.send_message(message.chat.id,
                "❌ *API Status*\n\nPhone API: Offline",
                reply_markup=get_admin_keyboard(), parse_mode="Markdown")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {e}",
                        reply_markup=get_admin_keyboard())


# ===================== OTHER =====================
@bot.message_handler(func=lambda m: m.text == BTN_MAIN_MENU)
def main_menu(message):
    start_command(message)


@bot.message_handler(func=lambda m: m.text == BTN_CANCEL)
def cancel_handler(message):
    bot.send_message(message.chat.id, f"{E_CROSS} *{scp('Cancelled')}*",
                    reply_markup=get_main_keyboard(message.from_user.id), parse_mode="Markdown")


@bot.message_handler(commands=['cancel'])
def cancel_cmd(message):
    bot.send_message(message.chat.id, f"{E_CROSS} *{scp('Cancelled')}*",
                    reply_markup=get_main_keyboard(message.from_user.id), parse_mode="Markdown")


# ===================== RUN =====================
if __name__ == "__main__":
    print("=" * 60)
    print("  Telegram → Phone Bot — Premium Edition v13 FINAL")
    print("=" * 60)
    print(f"  Owner: @{ADMIN_USERNAME}")
    print(f"  Admin ID: {ADMIN_USER_ID}")
    print(f"  Channel: {FORCE_JOIN_CHANNEL_ID}")
    print(f"  Search Cost: {SEARCH_COST} point")
    print(f"  Join Bonus: {JOIN_BONUS} point")
    print(f"  Refer Bonus: {REFER_BONUS} point")
    print(f"  SRC Price: Rs.{SRC_PRICE}")
    print(f"  Output Style: {OUTPUT_STYLE}")
    print(f"  Auto-Delete: {AUTO_DELETE_SECONDS}s")
    print(f"  QR: {QR_IMAGE_PATH}")
    print(f"  Welcome: {WELCOME_IMAGE_PATH}")
    print("=" * 60)
    bot.infinity_polling(timeout=60, long_polling_timeout=60)