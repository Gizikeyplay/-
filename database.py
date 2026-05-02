# database.py
import sqlite3

DB_NAME = 'bot_database.db'

def init_db():
    """Создаёт таблицу pages, если её нет."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                icon TEXT,
                user_id INTEGER NOT NULL
            )
        ''')
        conn.commit()

def add_page(user_id, name, url, icon='🔹'):
    """Добавляет новую страницу для конкретного пользователя."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO pages (user_id, name, url, icon) VALUES (?, ?, ?, ?)',
            (user_id, name, url, icon)
        )
        conn.commit()
        return cursor.lastrowid

def get_user_pages(user_id):
    """Возвращает список всех страниц пользователя."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, url, icon FROM pages WHERE user_id = ? ORDER BY id', (user_id,))
        return cursor.fetchall()  # list of (id, name, url, icon)

def get_page_by_id(page_id, user_id):
    """Получает страницу по её id и проверяет, что она принадлежит пользователю."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, url, icon FROM pages WHERE id = ? AND user_id = ?', (page_id, user_id))
        return cursor.fetchone()

def delete_page(page_id, user_id):
    """Удаляет страницу (только если она принадлежит пользователю)."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM pages WHERE id = ? AND user_id = ?', (page_id, user_id))
        conn.commit()
        return cursor.rowcount > 0

def update_page(page_id, user_id, name=None, url=None, icon=None):
    """Обновляет поля страницы."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        if name:
            cursor.execute('UPDATE pages SET name = ? WHERE id = ? AND user_id = ?', (name, page_id, user_id))
        if url:
            cursor.execute('UPDATE pages SET url = ? WHERE id = ? AND user_id = ?', (url, page_id, user_id))
        if icon:
            cursor.execute('UPDATE pages SET icon = ? WHERE id = ? AND user_id = ?', (icon, page_id, user_id))
        conn.commit()