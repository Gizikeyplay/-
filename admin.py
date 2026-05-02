from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

ADD_NAME, ADD_URL, ADD_ICON = range(3)

async def start_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начинает добавление страницы."""
    if update.message:
        await update.message.reply_text("Введите *название* страницы (можно с эмодзи):", parse_mode='Markdown')
    elif update.callback_query:
        await update.callback_query.message.reply_text("Введите *название* страницы (можно с эмодзи):", parse_mode='Markdown')
        await update.callback_query.answer()
    return ADD_NAME

async def add_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['new_name'] = update.message.text
    await update.message.reply_text("Введите *URL* страницы (с https://):", parse_mode='Markdown')
    return ADD_URL

async def add_url(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['new_url'] = update.message.text
    await update.message.reply_text("Введите *иконку* (можно несколько эмодзи) или '-' чтобы пропустить:", parse_mode='Markdown')
    return ADD_ICON

async def add_icon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    icon = update.message.text
    if icon == '-':
        icon = '🔹'
    # Разрешаем любую длину, но можно ограничить при желании
    context.user_data['new_icon'] = icon
    
    user_id = update.effective_user.id
    name = context.user_data['new_name']
    url = context.user_data['new_url']
    icon = context.user_data['new_icon']
    
    from database import add_page
    add_page(user_id, name, url, icon)
    
    # Отправляем сообщение об успехе
    await update.message.reply_text(f"✅ Страница *{name}* добавлена!", parse_mode='Markdown')
    
    # Импортируем функцию главного меню и показываем его
    from app import send_main_menu
    await send_main_menu(update, context, user_id, target_message=update.message)
    
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Добавление отменено.")
    # Также возвращаем в главное меню
    from app import send_main_menu
    user_id = update.effective_user.id
    await send_main_menu(update, context, user_id, target_message=update.message)
    return ConversationHandler.END