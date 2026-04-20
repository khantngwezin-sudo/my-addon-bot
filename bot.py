import sqlite3
import asyncio
import os
import threading
import time
from http.server import HTTPServer, BaseHTTPRequestHandler
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters

# --- ၁။ Render Health Check (Bot မအိပ်အောင် ကာကွယ်ရန်) ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is Running")

def run_health_check():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(('0.0.0.0', port), HealthCheckHandler)
    server.serve_forever()

# --- ၂။ Settings ---
TOKEN = '8539035945:AAGGieuZF81QZ0YAPJuD12QNwmuBvZ5FoVk'
ADMIN_ID = 1923151064
WELCOME_IMAGE_URL = 'https://i.postimg.cc/rpscX5XJ/IMG-20260420-114515-665.jpg'
user_spam_data = {}

# --- ၃။ Database Functions ---
def init_db():
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS files (file_key TEXT PRIMARY KEY, file_id TEXT, caption TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY)''')
    c.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('channel_id', '@kokosmithbackup')")
    conn.commit()
    conn.close()

def get_setting(key):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key=?", (key,))
    result = c.fetchone()
    conn.close()
    return result[0] if result else None

# --- ၄။ Utility Functions ---
async def is_subscribed(context: ContextTypes.DEFAULT_TYPE, user_id: int):
    target_channel = get_setting('channel_id')
    try:
        member = await context.bot.get_chat_member(chat_id=target_channel, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except: return False

async def delete_message_after_time(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int, delay: int):
    await asyncio.sleep(delay)
    try:
        await context.bot.delete_message(chat_id=chat_id, message_id=message_id)
    except: pass

# --- ၅။ Bot Commands ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    current_time = time.time()
    
    # Anti-Spam Logic
    if user_id not in user_spam_data:
        user_spam_data[user_id] = {"count": 1, "last_time": current_time}
    else:
        if current_time - user_spam_data[user_id]["last_time"] < 60:
            user_spam_data[user_id]["count"] += 1
        else:
            user_spam_data[user_id] = {"count": 1, "last_time": current_time}
        
        if user_spam_data[user_id]["count"] > 5:
            await update.message.reply_text("L## ဖြစ်လို့ Spamနေတာလား KMKL")
            return

    user_name = update.effective_user.first_name
    args = context.args
    current_channel = get_setting('channel_id')
    channel_url = f"https://t.me/{current_channel.replace('@', '')}"

    if not await is_subscribed(context, user_id):
        keyboard = [[InlineKeyboardButton("Channel ကို Join ရန် 📢", url=channel_url)]]
        if args:
            re_url = f"https://t.me/{(await context.bot.get_me()).username}?start={args[0]}"
            keyboard.append([InlineKeyboardButton("Join ပြီးပြီ ✅", url=re_url)])
        await update.message.reply_text(f"မင်္ဂလာပါ {user_name} 🙏\n\nဖိုင်ယူရန် {current_channel} ကို အရင် Join ပေးပါ။", reply_markup=InlineKeyboardMarkup(keyboard))
        return

    # User Recording
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
    if c.fetchone() is None:
        c.execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))
        conn.commit()
        try:
            await context.bot.send_photo(chat_id=user_id, photo=WELCOME_IMAGE_URL, caption=f"မင်္ဂလာပါ {user_name}! 🙏")
        except: pass
    conn.close()

    # File First Logic
    if args:
        file_key = args[0]
        conn = sqlite3.connect('bot_database.db')
        c = conn.cursor()
        c.execute("SELECT file_id, caption FROM files WHERE file_key=?", (file_key,))
        result = c.fetchone()
        conn.close()
        
        if result:
            sent_file = await context.bot.send_document(chat_id=user_id, document=result[0], caption=result[1])
            warning_msg = await update.message.reply_text(
                "⚠️ **သတိပေးချက်**\n\n"
                "အပေါ်ကဖိုင်ကို ၅ မိနစ်ပြည့်တာနဲ့ botက auto ဖျတ်မှာမလို့ "
                "Save message ထဲထည့်သိမ်းထားပါခင်ဗျာ။"
            )
            asyncio.create_task(delete_message_after_time(context, user_id, sent_file.message_id, 300))
            asyncio.create_task(delete_message_after_time(context, user_id, warning_msg.message_id, 300))
        else:
            await update.message.reply_text("❌ ဖိုင်ရှာမတွေ့ပါ။")

# --- ၆။ Admin Functions (Stats System အသစ်ပါဝင်သည်) ---
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    u_count = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM files")
    f_count = c.fetchone()[0]
    conn.close()
    await update.message.reply_text(f"📊 **Bot Statistics**\n\n👤 User စုစုပေါင်း: {u_count} ယောက်\n📁 သိမ်းထားသောဖိုင်: {f_count} ဖိုင်")

async def set_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    if not context.args: return
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('channel_id', ?)", (context.args[0],))
    conn.commit()
    conn.close()
    await update.message.reply_text(f"✅ Channel Updated: {context.args[0]}")

async def admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    msg = update.message
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    users = [row[0] for row in c.fetchall()]
    conn.close()
    await update.message.reply_text(f"🚀 User {len(users)} ထံ ပို့ဆောင်နေသည်...")
    for u_id in users:
        try:
            if msg.photo: await context.bot.send_photo(chat_id=u_id, photo=msg.photo[-1].file_id, caption=msg.caption.replace('/broadcast', ''))
            else: await context.bot.send_message(chat_id=u_id, text=msg.text.replace('/broadcast', ''))
            await asyncio.sleep(0.05)
        except: continue

async def save_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    if update.message.document and update.message.caption:
        if "|" not in update.message.caption: return
        file_key, cap = update.message.caption.split("|", 1)
        conn = sqlite3.connect('bot_database.db')
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO files (file_key, file_id, caption) VALUES (?, ?, ?)", (file_key.strip(), update.message.document.file_id, cap.strip()))
        conn.commit()
        conn.close()
        bot_info = await context.bot.get_me()
        await update.message.reply_text(f"✅ Saved! Link: `https://t.me/{bot_info.username}?start={file_key.strip()}`")

# --- ၇။ Main ---
if __name__ == '__main__':
    init_db()
    threading.Thread(target=run_health_check, daemon=True).start()
    app = ApplicationBuilder().token(TOKEN).build()
    
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('stats', stats))
    app.add_handler(CommandHandler('setchannel', set_channel))
    app.add_handler(MessageHandler(filters.COMMAND & filters.User(ADMIN_ID) & filters.Regex(r'/broadcast'), admin_broadcast))
    app.add_handler(MessageHandler(filters.PHOTO & filters.CaptionRegex(r'/broadcast') & filters.User(ADMIN_ID), admin_broadcast))
    app.add_handler(MessageHandler(filters.Document.ALL & filters.ChatType.PRIVATE, save_file))
    
    print("Bot is ready for Render!")
    app.run_polling()