import sqlite3
import requests
import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

# ڕێکخستنی داتابەیس (بۆ ئەوەی ئالێرتەکان هەرگیز نەفەوتێن)
def init_db():
    conn = sqlite3.connect('alerts.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS user_alerts
                 (user_id INTEGER, target_price REAL)''')
    conn.commit()
    conn.close()

def add_alert(user_id, price):
    conn = sqlite3.connect('alerts.db')
    c = conn.cursor()
    c.execute("INSERT INTO user_alerts VALUES (?, ?)", (user_id, price))
    conn.commit()
    conn.close()

def get_alerts(user_id):
    conn = sqlite3.connect('alerts.db')
    c = conn.cursor()
    c.execute("SELECT target_price FROM user_alerts WHERE user_id=?", (user_id,))
    alerts = [row[0] for row in c.fetchall()]
    conn.close()
    return alerts

def delete_all_alerts(user_id):
    conn = sqlite3.connect('alerts.db')
    c = conn.cursor()
    c.execute("DELETE FROM user_alerts WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()

def remove_single_alert(user_id, price):
    conn = sqlite3.connect('alerts.db')
    c = conn.cursor()
    c.execute("DELETE FROM user_alerts WHERE user_id=? AND target_price=?", (user_id, price))
    conn.commit()
    conn.close()

def get_all_users_alerts():
    conn = sqlite3.connect('alerts.db')
    c = conn.cursor()
    c.execute("SELECT user_id, target_price FROM user_alerts")
    rows = c.fetchall()
    conn.close()
    return rows

# فەرمانەکانی تێلێگرام
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "سڵاو! نرخی زێڕ (XAU/USD) بنێرە بۆ ئالێرت.\n"
        "نمونە: 2450.50\n"
        "بنوسە now بۆ بینین و ڕەشکردنەوەی ئالێرتەکان."
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.lower()
    user_id = update.message.chat_id

    if text == 'now':
        alerts = get_alerts(user_id)
        if not alerts:
            await update.message.reply_text("هیچ ئالێرتێک بوونی نییە.")
            return

        text_msg = "ئالێرتە چالاکەکانت:\n" + "\n".join([f"🔔 {price}" for price in alerts])
        keyboard = [[InlineKeyboardButton("🗑 ڕەشکردنەوەی هەمووی", callback_data='delete_all')]]
        await update.message.reply_text(text_msg, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        try:
            price = float(text)
            add_alert(user_id, price)
            await update.message.reply_text(f"✅ ئالێرت بۆ نرخی {price} بە سەرکەوتوویی دانرا.")
        except ValueError:
            await update.message.reply_text("تکایە تەنها نرخ بنێرە (وەک ژمارە)، یان وشەی now بنوسە.")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == 'delete_all':
        delete_all_alerts(query.message.chat_id)
        await query.edit_message_text(text="✅ هەموو ئالێرتەکان ڕەشکرانەوە.")

# هێنانی نرخی ڕاستەقینە لە ڕێگەی API (بێبەرامبەر)
async def check_prices(context: ContextTypes.DEFAULT_TYPE):
    api_key = "b60683970c26407c8f4b5719298e0c70"
    url = f"https://api.twelvedata.com/price?symbol=XAU/USD&apikey={api_key}"
    
    try:
        response = requests.get(url).json()
        if 'price' not in response:
            return
            
        current_price = float(response['price'])
        all_alerts = get_all_users_alerts()
        
        for user_id, target_price in all_alerts:
            # ئەگەر نرخەکە 0.5 خاڵ نزیک بوو لە ئامانجەکە
            if abs(current_price - target_price) <= 0.5:
                await context.bot.send_message(
                    chat_id=user_id, 
                    text=f"🚨 ئاگاداری! نرخی زێڕ گەیشتە ئامانجەکەت.\nنرخی ئێستا: {current_price}"
                )
                remove_single_alert(user_id, target_price)
                
    except Exception as e:
        print(f"Error fetching price: {e}")

def main():
    init_db()
    # تۆکنی بۆتەکەی تۆ
    application = Application.builder().token("8997125025:AAGAmiZZoyURK0Pmt7wE3u_6mtXCBYNvo_4").build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(button_handler))

    # پشکنین هەموو 110 چرکە جارێک بۆ ئەوەی لیمیتی بێبەرامبەری TwelveData تەواو نەبێت
    job_queue = application.job_queue
    job_queue.run_repeating(check_prices, interval=110, first=5)

    application.run_polling()

if __name__ == '__main__':
    main()