import os
import threading
import logging
import sqlite3
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ConversationHandler, MessageHandler, filters
)

# ================= НАСТРОЙКИ =================
BOT_TOKEN = os.getenv('TELEGRAM_TOKEN', '8730902891:AAHfrqxeEV7bfKKgqdEdhstnQ_LLHpzwEGo')
DB_NAME = 'bot_database.db'
# ============================================

# --- Инициализация базы данных ---
def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                icon TEXT DEFAULT '🔹'
            )
        ''')
        conn.commit()

def add_page(user_id, name, url, icon='🔹'):
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute('INSERT INTO pages (user_id, name, url, icon) VALUES (?,?,?,?)', (user_id, name, url, icon))
        conn.commit()
        return cur.lastrowid

def get_user_pages(user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute('SELECT id, name, url, icon FROM pages WHERE user_id = ? ORDER BY id', (user_id,))
        return cur.fetchall()

def get_page_by_id(page_id, user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute('SELECT id, name, url, icon FROM pages WHERE id = ? AND user_id = ?', (page_id, user_id))
        return cur.fetchone()

def delete_page(page_id, user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute('DELETE FROM pages WHERE id = ? AND user_id = ?', (page_id, user_id))
        conn.commit()
        return cur.rowcount > 0

# --- Состояния для ConversationHandler ---
ADD_NAME, ADD_URL, ADD_ICON = range(3)

# --- Функции бота ---
async def send_main_menu(update: Update, context, user_id, target_message=None):
    pages = get_user_pages(user_id)
    if not pages:
        text = "📭 У вас пока нет сохранённых страниц.\nДобавьте первую с помощью /add"
        if target_message:
            await target_message.reply_text(text)
        elif update.message:
            await update.message.reply_text(text)
        elif update.callback_query:
            await update.callback_query.message.reply_text(text)
        else:
            await update.effective_chat.send_message(text)
        return

    keyboard = []
    for pid, name, url, icon in pages:
        keyboard.append([InlineKeyboardButton(f"{icon} {name}", callback_data=f"open_{pid}")])
    keyboard.append([InlineKeyboardButton("➕ Добавить страницу", callback_data="add_page")])
    keyboard.append([InlineKeyboardButton("✏️ Редактировать / удалить", callback_data="edit_menu")])

    reply_text = "📁 *Ваши страницы:*\nНажми на кнопку, чтобы открыть сайт."
    markup = InlineKeyboardMarkup(keyboard)
    if target_message:
        await target_message.reply_text(reply_text, reply_markup=markup, parse_mode='Markdown')
    elif update.message:
        await update.message.reply_text(reply_text, reply_markup=markup, parse_mode='Markdown')
    elif update.callback_query:
        await update.callback_query.message.edit_text(reply_text, reply_markup=markup, parse_mode='Markdown')
    else:
        await update.effective_chat.send_message(reply_text, reply_markup=markup, parse_mode='Markdown')

async def start(update: Update, context):
    await send_main_menu(update, context, update.effective_user.id)

async def start_add(update: Update, context):
    if update.message:
        await update.message.reply_text("Введите *название* страницы (можно с эмодзи):", parse_mode='Markdown')
    elif update.callback_query:
        await update.callback_query.message.reply_text("Введите *название* страницы (можно с эмодзи):", parse_mode='Markdown')
        await update.callback_query.answer()
    return ADD_NAME

async def add_name(update: Update, context):
    context.user_data['new_name'] = update.message.text
    await update.message.reply_text("Введите *URL* страницы (с https://):", parse_mode='Markdown')
    return ADD_URL

async def add_url(update: Update, context):
    context.user_data['new_url'] = update.message.text
    await update.message.reply_text("Введите *иконку* (один или несколько эмодзи) или '-' чтобы пропустить:", parse_mode='Markdown')
    return ADD_ICON

async def add_icon(update: Update, context):
    icon = update.message.text.strip()
    if icon == '-':
        icon = '🔹'
    context.user_data['new_icon'] = icon
    user_id = update.effective_user.id
    name = context.user_data['new_name']
    url = context.user_data['new_url']
    icon = context.user_data['new_icon']
    add_page(user_id, name, url, icon)
    await update.message.reply_text(f"✅ Страница *{name}* добавлена!", parse_mode='Markdown')
    await send_main_menu(update, context, user_id, target_message=update.message)
    return ConversationHandler.END

async def cancel(update: Update, context):
    await update.message.reply_text("❌ Добавление отменено.")
    await send_main_menu(update, context, update.effective_user.id, target_message=update.message)
    return ConversationHandler.END

async def open_page(update: Update, context):
    query = update.callback_query
    await query.answer()
    page_id = int(query.data.split('_')[1])
    user_id = query.from_user.id
    page = get_page_by_id(page_id, user_id)
    if page:
        _, name, url, icon = page
        keyboard = [[InlineKeyboardButton(f"🌐 Открыть {name}", web_app=WebAppInfo(url=url))]]
        await query.message.reply_text(f"Открываю: {icon} {name}", reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await query.message.reply_text("❌ Страница не найдена или удалена.")

async def edit_menu(update: Update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    pages = get_user_pages(user_id)
    if not pages:
        await query.message.reply_text("Нет страниц для редактирования.")
        return
    keyboard = []
    for pid, name, url, icon in pages:
        keyboard.append([InlineKeyboardButton(f"🗑 {icon} {name}", callback_data=f"del_{pid}")])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")])
    await query.message.edit_text("🗑 Нажми на страницу, чтобы удалить:", reply_markup=InlineKeyboardMarkup(keyboard))

async def delete_page_callback(update: Update, context):
    query = update.callback_query
    await query.answer()
    page_id = int(query.data.split('_')[1])
    user_id = query.from_user.id
    if delete_page(page_id, user_id):
        await query.message.reply_text("✅ Страница удалена.")
    else:
        await query.message.reply_text("❌ Ошибка удаления.")
    await send_main_menu(update, context, user_id, target_message=query.message)

async def back_to_main(update: Update, context):
    query = update.callback_query
    await query.answer()
    await send_main_menu(update, context, query.from_user.id, target_message=query.message)

# --- Запуск бота (без бесконечного перезапуска) ---
def run_bot():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('add', start_add))
    conv = ConversationHandler(
        entry_points=[CommandHandler('add', start_add), CallbackQueryHandler(start_add, pattern='^add_page$')],
        states={
            ADD_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_name)],
            ADD_URL: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_url)],
            ADD_ICON: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_icon)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )
    app.add_handler(conv)
    app.add_handler(CallbackQueryHandler(open_page, pattern='^open_'))
    app.add_handler(CallbackQueryHandler(edit_menu, pattern='^edit_menu$'))
    app.add_handler(CallbackQueryHandler(delete_page_callback, pattern='^del_'))
    app.add_handler(CallbackQueryHandler(back_to_main, pattern='^back_to_main$'))
    print("✅ Бот запущен. Используй /start")
    app.run_polling()

# --- Веб-сервер для Render ---
flask_app = Flask(__name__)

@flask_app.route('/')
def health():
    return "OK", 200

def run_web():
    port = int(os.environ.get('PORT', 8080))
    flask_app.run(host='0.0.0.0', port=port)

if __name__ == "__main__":
    init_db()
    # Запускаем веб-сервер в фоновом потоке
    threading.Thread(target=run_web, daemon=True).start()
    # Запускаем бота в главном потоке
    run_bot()