import asyncio
import os
import tempfile
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters,
InlineQueryHandler
)
import yt_dlp

BOT_TOKEN = "8947526426:AAGbPgndCZ9l4Of_mIwLk5zlZ8DouS6cOmM"  # Получи у @BotFather

# =================== ИСТОЧНИКИ ===================
SOURCES = {
    "youtube": "🎬 YouTube",
    "soundcloud": "🎧 SoundCloud",
    "vk": "💥 VK Music",
    "yam": "🟡 Yandex Music (только поиск)",
    "bandcamp": "🟦 Bandcamp",
    "piped": "🐙 Piped (YouTube-зеркало)",
}

# =================== КОМАНДЫ ===================

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    kb = [
        [InlineKeyboardButton("🔍 Поиск музыки", switch_inline_query_current_chat="")],
        [
            InlineKeyboardButton("📥 Скачать по ссылке", callback_data="download"),
            InlineKeyboardButton("ℹ️ Источники", callback_data="sources"),
        ],
        [InlineKeyboardButton("❓ Помощь", callback_data="help")]
    ]
    await update.message.reply_text(
        "🎶 *Привет! Я музыкальный бот.*\n\n"
        "Я могу искать и скачивать музыку из бесплатных источников.\n\n"
        "• Напиши название трека для поиска\n"
        "• Или отправь ссылку (YouTube, SoundCloud, VK)\n"
        "• Используй /sources чтобы выбрать источник по умолчанию",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Как пользоваться:*\n\n"
        "1️⃣ Напиши *название трека* — бот найдёт его\n"
        "2️⃣ Отправь *ссылку* на YouTube/SoundCloud/VK\n"
        "3️⃣ Выбери нужный результат из списка\n"
        "4️⃣ Получи MP3-файл 🎵\n\n"
        "*Команды:*\n"
        "/start — Главное меню\n"
        "/sources — Выбрать источник\n"
        "/search <запрос> — Поиск трека\n",
        parse_mode="Markdown"
    )

async def sources_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    current = ctx.user_data.get("source", "youtube")
    kb = []
    for key, name in SOURCES.items():
        mark = "✅ " if key == current else ""
        kb.append([InlineKeyboardButton(f"{mark}{name}", callback_data=f"src_{key}")])
    await update.message.reply_text(
        "🎯 *Выбери источник по умолчанию:*",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

# =================== CALLBACKS ===================

async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.startswith("src_"):
        src = data.replace("src_", "")
        ctx.user_data["source"] = src
        await query.edit_message_text(f"✅ Источник изменён на: *{SOURCES[src]}*", parse_mode="Markdown")

    elif data == "sources":
        await sources_cmd(query, ctx)

    elif data == "help":
        await help_cmd(query, ctx)

    elif data.startswith("dl|"):
        # Формат: dl|url|isrc
        parts = data.split("|", 2)
        url = parts[1]
        await download_and_send(query, ctx, url)

    elif data == "download":
        await query.edit_message_text("📥 Отправь мне ссылку на трек!")

# =================== ПОИСК ===================

def search_youtube(query: str, limit: int = 5):
    """Поиск на YouTube через yt-dlp"""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'default_search': 'ytsearch',
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            result = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
            return result.get('entries', [])
        except Exception:
            return []

def search_soundcloud(query: str, limit: int = 5):
    """Поиск на SoundCloud"""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'default_search': 'scsearch',
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            result = ydl.extract_info(f"scsearch{limit}:{query}", download=False)
            return result.get('entries', [])
        except Exception:
            return []

async def do_search(update: Update, ctx: ContextTypes.DEFAULT_TYPE, query_text: str):
    source = ctx.user_data.get("source", "youtube")
    msg = await update.message.reply_text(f"🔍 Ищу *{query_text}* в *{SOURCES.get(source, 'YouTube')}*...",
                                          parse_mode="Markdown")

    if source in ("youtube", "piped", "yam"):
        results = await asyncio.to_thread(search_youtube, query_text)
    elif source == "soundcloud":
        results = await asyncio.to_thread(search_soundcloud, query_text)
    elif source == "vk":
        results = await asyncio.to_thread(search_youtube, f"site:vk.com {query_text}")
    elif source == "bandcamp":
        results = await asyncio.to_thread(search_youtube, f"site:bandcamp.com {query_text}")
    else:
        results = await asyncio.to_thread(search_youtube, query_text)

    if not results:
        await msg.edit_text("😔 Ничего не найдено. Попробуй другой запрос или источник (/sources).")
        return

    kb = []
    text = "🎵 *Результаты:*\n\n"
    for i, entry in enumerate(results, 1):
        title = entry.get('title', 'Без названия')[:50]
        duration = entry.get('duration', 0)
        url = entry.get('url') or entry.get('webpage_url', '')
        mins = duration // 60 if duration else 0
        secs = duration % 60 if duration else 0
        text += f"*{i}.* {title} `[{mins}:{secs:02d}]`\n"
        kb.append([InlineKeyboardButton(f"📥 {i}. {title[:35]}", callback_data=f"dl|{url}|{source}")])

    kb.append([InlineKeyboardButton("🔄 Сменить источник", callback_data="sources")])
    await msg.edit_text(text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

# =================== СКАЧИВАНИЕ ===================

async def download_and_send(query_or_update, ctx: ContextTypes.DEFAULT_TYPE, url: str):
    # Определяем, откуда пришёл запрос
    if hasattr(query_or_update, 'callback_query'):
        query = query_or_update.callback_query
        chat_id = query.message.chat_id
        send = ctx.bot.send_message
    else:
        update = query_or_update
        chat_id = update.effective_chat.id
        query = None

    status = await ctx.bot.send_message(chat_id, "⏳ Скачиваю аудио...")

    tmpdir = tempfile.mkdtemp()
    outtmpl = os.path.join(tmpdir, "%(title)s.%(ext)s")

    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': outtmpl,
        'quiet': True,
        'no_warnings': True,
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
    }

    try:
        def _download():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                return info

        info = await asyncio.to_thread(_download)
        title = info.get('title', 'track')
        # Найти получившийся mp3
        mp3_file = None
        for f in os.listdir(tmpdir):
            if f.endswith('.mp3'):
                mp3_file = os.path.join(tmpdir, f)
                break

        if not mp3_file:
            await status.edit_text("❌ Не удалось сконвертировать в MP3. Проверь установку FFmpeg.")
            return

        # Ограничение Telegram: 50 МБ
        size = os.path.getsize(mp3_file)
        if size > 49 * 1024 * 1024:
            await status.edit_text("❌ Файл слишком большой для Telegram (>50 МБ).")
            return

        with open(mp3_file, 'rb') as audio:
            await ctx.bot.send_audio(
                chat_id=chat_id,
                audio=audio,
                title=title,
                performer=info.get('uploader', 'Unknown'),
                duration=info.get('duration', 0),
                read_timeout=120,
                write_timeout=120,
            )
        await status.delete()

    except Exception as e:
        await status.edit_text(f"❌ Ошибка при скачивании:\n`{str(e)[:200]}`", parse_mode="Markdown")
    finally:
        # Чистим временные файлы
        for f in os.listdir(tmpdir):
            try:
                os.remove(os.path.join(tmpdir, f))
            except Exception:
                pass
        try:
            os.rmdir(tmpdir)
        except Exception:
            pass

# =================== ОБРАБОТЧИКИ СООБЩЕНИЙ ===================

async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    # Если это ссылка — скачиваем напрямую
    if text.startswith(("http://", "https://")):
        await download_and_send(update, ctx, text)
    else:
        await do_search(update, ctx, text)

# =================== INLINE MODE ===================

async def inline_search(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.inline_query.query.strip()
    if not query:
        return
    results = await asyncio.to_thread(search_youtube, query, 10)
    from telegram import InlineQueryResultAudio
    # Inline отправляет только превью, для получения файла нужна доработка
    items = []
    for i, e in enumerate(results[:10]):
        items.append(
            InlineQueryResultAudio(
                id=str(i),
                audio_url=e.get('url', ''),
                title=e.get('title', 'track')[:60],
                performer=e.get('uploader', 'Unknown')[:30],
                audio_duration=e.get('duration', 0),
            )
        )
    await update.inline_query.answer(items, cache_time=300)

# =================== MAIN ===================

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("sources", sources_cmd))
    app.add_handler(CommandHandler("search", lambda u, c: do_search(u, c, " ".join(c.args))))

    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(InlineQueryHandler(inline_search))

    print("🎵 Бот запущен! Нажми Ctrl+C для остановки.")
    app.run_polling()

if __name__ == "__main__":
    main()
