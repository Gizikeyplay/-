import os
import sqlite3
import time
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ConversationHandler, MessageHandler, filters
)

# ========================= НАСТРОЙКИ =========================
BOT_TOKEN = '8730902891:AAHfrqxeEV7bfKKgqdEdhstnQ_LLHpzwEGo'  # замените при необходимости
DB_NAME = 'bot_database.db'
# =============================================================

# ---- СОСТОЯНИЯ ДЛЯ ДОБАВЛЕНИЯ СТРАНИЦЫ ----
ADD_NAME, ADD_URL, ADD_ICON = range(3)

# ---- РАБОТА С БАЗОЙ ДАННЫХ (SQLite) ----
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
        cur.execute(
            'INSERT INTO pages (user_id, name, url, icon) VALUES (?, ?, ?, ?)',
            (user_id, name, url, icon)
        )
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

# ---- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ----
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
    for page_id, name, url, icon in pages:
        keyboard.append([InlineKeyboardButton(f"{icon} {name}", callback_data=f"open_{page_id}")])
    keyboard.append([InlineKeyboardButton("➕ Добавить страницу", callback_data="add_page")])
    keyboard.append([InlineKeyboardButton("✏️ Редактировать / удалить", callback_data="edit_menu")])

    reply_text = "📁 *Ваши страницы:*\nНажми на кнопку, чтобы открыть сайт."
    reply_markup = InlineKeyboardMarkup(keyboard)

    if target_message:
        await target_message.reply_text(reply_text, reply_markup=reply_markup, parse_mode='Markdown')
    elif update.message:
        await update.message.reply_text(reply_text, reply_markup=reply_markup, parse_mode='Markdown')
    elif update.callback_query:
        await update.callback_query.message.edit_text(reply_text, reply_markup=reply_markup, parse_mode='Markdown')
    else:
        await update.effective_chat.send_message(reply_text, reply_markup=reply_markup, parse_mode='Markdown')

# ---- ОБРАБОТЧИКИ КОМАНД И КНОПОК ----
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
    for page_id, name, url, icon in pages:
        keyboard.append([InlineKeyboardButton(f"🗑 {icon} {name}", callback_data=f"del_{page_id}")])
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

# ---- ЗАПУСК БОТА С АВТОПЕРЕЗАПУСКОМ ----
def run_bot():
    application = Application.builder().token(BOT_TOKEN).build()

    # Регистрация обработчиков
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('add', start_add))

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('add', start_add), CallbackQueryHandler(start_add, pattern='^add_page$')],
        states={
            ADD_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_name)],
            ADD_URL: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_url)],
            ADD_ICON: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_icon)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )
    application.add_handler(conv_handler)

    application.add_handler(CallbackQueryHandler(open_page, pattern='^open_'))
    application.add_handler(CallbackQueryHandler(edit_menu, pattern='^edit_menu$'))
    application.add_handler(CallbackQueryHandler(delete_page_callback, pattern='^del_'))
    application.add_handler(CallbackQueryHandler(back_to_main, pattern='^back_to_main$'))

    print("✅ Бот запущен. Используй /start")
    application.run_polling()

def main():
    init_db()
    while True:
        try:
            run_bot()
        except Exception as e:
            logging.error(f"Бот упал: {e}")
            print(f"Ошибка: {e}. Перезапуск через 10 секунд...")
            time.sleep(10)
            continue

if __name__ == '__main__':
    main()
    
