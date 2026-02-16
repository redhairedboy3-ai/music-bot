# bot.py
import asyncio
import logging
import os
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

import yt_dlp

# ─── НАСТРОЙКИ ───────────────────────────────────────────────────────────────

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    TOKEN = "8142068731:AAGGN-LEOCT9MzKJEpQU0AsCTfF-4jQEGVg"  # ← замени!

DOWNLOAD_DIR = Path("downloads")
DOWNLOAD_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)

ydl_audio_opts = {
    "format": "bestaudio/best",
    "outtmpl": str(DOWNLOAD_DIR / "%(title)s.%(ext)s"),
    "postprocessors": [{
        "key": "FFmpegExtractAudio",
        "preferredcodec": "mp3",
        "preferredquality": "192",
    }],
    "quiet": True,
    "no_warnings": True,
    "continuedl": True,
    "noplaylist": True,
}

ydl_video_opts = {
    "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "outtmpl": str(DOWNLOAD_DIR / "%(title)s.%(ext)s"),
    "merge_output_format": "mp4",
    "quiet": True,
    "no_warnings": True,
    "continuedl": True,
    "noplaylist": True,
}

# ─── КЛАВИАТУРА ──────────────────────────────────────────────────────────────

main_kb = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="🎵 Аудио (MP3)"),
            KeyboardButton(text="🎬 Видео (MP4)"),
        ],
        [KeyboardButton(text="/clean")],
    ],
    resize_keyboard=True,
    one_time_keyboard=False,
)

# ─── СОСТОЯНИЯ ───────────────────────────────────────────────────────────────

class DownloadForm(StatesGroup):
    waiting_for_query = State()


# ─── БОТ ─────────────────────────────────────────────────────────────────────

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)

dp = Dispatcher(storage=MemoryStorage())


# ─── ХЕНДЛЕРЫ ────────────────────────────────────────────────────────────────

@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    text = (
        "🎵 <b>YouTube Downloader</b>\n\n"
        "Пиши название песни или ссылку — скачаю <b>аудио (MP3)</b> по умолчанию\n"
        "Хочешь видео? → нажми кнопку ниже или напиши /video\n\n"
        "Доступные команды:\n"
        "/audio — переключить на аудио\n"
        "/video — переключить на видео\n"
        "/clean — очистить временные файлы"
    )
    await message.answer(text, reply_markup=main_kb)


@dp.message(Command("audio"))
async def set_audio_mode(message: types.Message, state: FSMContext):
    await state.update_data(mode="audio")
    await state.set_state(DownloadForm.waiting_for_query)
    await message.reply("Режим <b>Аудио (MP3)</b> включён\nПиши название или ссылку")


@dp.message(Command("video"))
async def set_video_mode(message: types.Message, state: FSMContext):
    await state.update_data(mode="video")
    await state.set_state(DownloadForm.waiting_for_query)
    await message.reply("Режим <b>Видео (MP4)</b> включён\nПиши название или ссылку")


@dp.message(lambda m: m.text in ["🎵 Аудио (MP3)", "🎬 Видео (MP4)"])
async def set_mode_from_button(message: types.Message, state: FSMContext):
    if "Аудио" in message.text:
        mode = "audio"
        txt = "Режим <b>Аудио (MP3)</b> включён"
    else:
        mode = "video"
        txt = "Режим <b>Видео (MP4)</b> включён"

    await state.update_data(mode=mode)
    await state.set_state(DownloadForm.waiting_for_query)
    await message.reply(f"{txt}\nПиши название или ссылку")


@dp.message(Command("clean"))
async def cmd_clean(message: types.Message):
    count = 0
    for file in DOWNLOAD_DIR.iterdir():
        try:
            file.unlink()
            count += 1
        except:
            pass
    await message.reply(f"🧹 Удалено {count} файлов")


@dp.message()
async def handle_any_text(message: types.Message, state: FSMContext):
    # Пропускаем команды и кнопки (они уже обработаны выше)
    if message.text.startswith('/') or message.text in ["🎵 Аудио (MP3)", "🎬 Видео (MP4)", "/clean"]:
        return

    data = await state.get_data()
    mode = data.get("mode", "audio")  # по умолчанию — аудио

    if not await state.get_state():
        # если состояния нет → ставим аудио и продолжаем
        await state.update_data(mode="audio")
        mode = "audio"

    query = message.text.strip()
    if not query:
        await message.reply("Напиши название или ссылку")
        return

    is_url = bool(urlparse(query).scheme in ("http", "https"))

    status = await message.reply(
        f"{'📥 Скачиваю аудио' if mode == 'audio' else '🎬 Скачиваю видео'} …"
    )

    try:
        ydl_opts = ydl_audio_opts if mode == "audio" else ydl_video_opts

        url = query
        if not is_url:
            with yt_dlp.YoutubeDL({**ydl_opts, "extract_flat": True}) as ydl:
                search = ydl.extract_info(f"ytsearch:{query}", download=False)
                if not search.get("entries"):
                    raise Exception("Ничего не найдено")
                url = search["entries"][0]["url"]

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

        title = (info.get("title") or "track").replace("/", "_").replace("\\", "_")
        ext = "mp3" if mode == "audio" else "mp4"

        file_path = None
        for f in DOWNLOAD_DIR.glob(f"*{title}*.{ext}"):
            file_path = f
            break
        if not file_path:
            file_path = DOWNLOAD_DIR / f"{title}.{ext}"

        if not file_path.exists():
            raise Exception("Файл не найден")

        size_mb = file_path.stat().st_size / (1024 * 1024)

        if size_mb > 48:
            await status.edit_text(
                f"❌ Файл слишком большой ({size_mb:.1f} МБ)\nЛимит ~50 МБ"
            )
        else:
            input_file = types.FSInputFile(file_path)

            if mode == "audio":
                await message.answer_audio(
                    audio=input_file,
                    title=info.get("title"),
                    performer=info.get("uploader", "YouTube"),
                    duration=info.get("duration", 0),
                )
            else:
                await message.answer_video(
                    video=input_file,
                    caption=f"<b>{info.get('title', 'Видео')}</b>\n{info.get('uploader', '')}",
                    supports_streaming=True,
                )

            await status.delete()

        try:
            file_path.unlink()
        except:
            pass

    except Exception as e:
        logging.error("Ошибка", exc_info=True)
        err = str(e).lower()
        if "geo" in err or "unavailable" in err:
            text = "Видео недоступно в твоей стране или возрастное"
        elif "size" in err:
            text = "Файл слишком большой"
        else:
            text = "Не удалось скачать. Попробуй другое название/ссылку"
        await status.edit_text(f"❌ {text}")

    finally: pass
        # состояние НЕ очищаем — чтобы можно было сразу писать следующий трек
        # await state.clear()   ← убрали эту строку


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())