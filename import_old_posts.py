"""
РАЗОВЫЙ СКРИПТ. Запускается один раз на своём компьютере (не на Railway),
чтобы забрать старые посты из канала и добавить их в products.json.

Использует Telegram Client API (через ваш личный аккаунт), потому что
обычный бот не может прочитать историю канала — только новые посты.

Перед запуском:
1. pip install telethon
2. Получите API_ID и API_HASH на https://my.telegram.org (Api Development Tools)
3. Впишите их в .env (или ниже переменные окружения)
4. Запустите: python import_old_posts.py
   При первом запуске попросит войти в Telegram (номер телефона + код) —
   это нужно один раз, дальше сохранится сессия в файле liora_session.session
"""

import asyncio
import os

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.tl.types import MessageMediaPhoto

from parser import parse_caption
from storage import add_or_update_product

load_dotenv()

API_ID = os.getenv("TELEGRAM_API_ID")
API_HASH = os.getenv("TELEGRAM_API_HASH")
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME")  # например: @liora_bags или username без @

PHOTOS_DIR = os.path.join(os.path.dirname(__file__), "photos")


async def main():
    if not API_ID or not API_HASH or not CHANNEL_USERNAME:
        raise RuntimeError(
            "Нужно задать TELEGRAM_API_ID, TELEGRAM_API_HASH и CHANNEL_USERNAME в .env"
        )

    os.makedirs(PHOTOS_DIR, exist_ok=True)

    client = TelegramClient("liora_session", int(API_ID), API_HASH)
    await client.start()

    print("Читаю историю канала, это может занять немного времени...")

    count = 0
    async for message in client.iter_messages(CHANNEL_USERNAME, limit=None):
        if not message.photo or not isinstance(message.media, MessageMediaPhoto):
            continue

        parsed = parse_caption(message.text or "")
        photo_path = os.path.join(PHOTOS_DIR, f"{message.id}.jpg")
        await client.download_media(message, file=photo_path)

        product = {
            "id": f"import_{message.id}",
            "name": parsed["name"],
            "price": parsed["price"],
            "description": parsed["description"],
            "category": parsed["category"],
            "file_id": None,
            "photo_path": photo_path,
        }
        add_or_update_product(product)
        count += 1
        print(f"Добавлен: {product['name']}")

    print(f"\nГотово! Импортировано товаров: {count}")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
