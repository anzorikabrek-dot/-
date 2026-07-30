import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)
from dotenv import load_dotenv

from parser import parse_caption
from storage import (
    add_or_update_product,
    get_categories,
    get_product,
    get_products_by_category,
    update_file_id,
)

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")  # например -1001234567890
PAYMENT_PROVIDER_TOKEN = os.getenv("PAYMENT_PROVIDER_TOKEN")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = Router()


# ---------- Сбор товаров из новых постов канала ----------

@router.channel_post(F.photo)
async def on_channel_post(message: Message):
    if CHANNEL_ID and str(message.chat.id) != str(CHANNEL_ID):
        return

    parsed = parse_caption(message.caption or "")
    product = {
        "id": f"ch_{message.message_id}",
        "name": parsed["name"],
        "price": parsed["price"],
        "description": parsed["description"],
        "category": parsed["category"],
        "file_id": message.photo[-1].file_id,
        "photo_path": None,
    }
    add_or_update_product(product)
    logger.info("Добавлен товар из канала: %s", product["name"])


# ---------- Каталог для покупателей ----------

@router.message(CommandStart())
async def cmd_start(message: Message):
    categories = get_categories()
    if not categories:
        await message.answer(
            "Каталог пока пуст. Загляните позже — мы скоро добавим товары!"
        )
        return

    buttons = [
        [InlineKeyboardButton(text=cat, callback_data=f"cat:{cat}")]
        for cat in categories
    ]
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer(
        "Добро пожаловать в Liora Bags!\nВыберите категорию:",
        reply_markup=keyboard,
    )


@router.callback_query(F.data.startswith("cat:"))
async def show_category(callback: CallbackQuery):
    category = callback.data.split("cat:", 1)[1]
    products = get_products_by_category(category)

    if not products:
        await callback.answer("В этой категории пока нет товаров", show_alert=True)
        return

    buttons = [
        [
            InlineKeyboardButton(
                text=f"{p['name']} — {p['price']} руб",
                callback_data=f"product:{p['id']}",
            )
        ]
        for p in products
    ]
    buttons.append(
        [InlineKeyboardButton(text="« Назад к категориям", callback_data="back:cats")]
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.edit_text(f"Категория: {category}", reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "back:cats")
async def back_to_categories(callback: CallbackQuery):
    categories = get_categories()
    buttons = [
        [InlineKeyboardButton(text=cat, callback_data=f"cat:{cat}")]
        for cat in categories
    ]
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.edit_text("Выберите категорию:", reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data.startswith("product:"))
async def show_product(callback: CallbackQuery, bot: Bot):
    product_id = callback.data.split("product:", 1)[1]
    product = get_product(product_id)

    if not product:
        await callback.answer("Товар не найден", show_alert=True)
        return

    caption = f"<b>{product['name']}</b>\n\n{product['description']}\n\nЦена: {product['price']} руб"
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Купить", callback_data=f"buy:{product_id}")],
            [
                InlineKeyboardButton(
                    text="« Назад", callback_data=f"cat:{product['category']}"
                )
            ],
        ]
    )

    if product.get("file_id"):
        await callback.message.answer_photo(
            product["file_id"], caption=caption, reply_markup=keyboard
        )
    elif product.get("photo_path") and os.path.exists(product["photo_path"]):
        photo = FSInputFile(product["photo_path"])
        sent = await callback.message.answer_photo(
            photo, caption=caption, reply_markup=keyboard
        )
        # кешируем file_id, чтобы в следующий раз не грузить файл заново
        new_file_id = sent.photo[-1].file_id
        update_file_id(product_id, new_file_id)
    else:
        await callback.message.answer(caption, reply_markup=keyboard)

    await callback.answer()


# ---------- Оплата ----------

@router.callback_query(F.data.startswith("buy:"))
async def buy_product(callback: CallbackQuery, bot: Bot):
    product_id = callback.data.split("buy:", 1)[1]
    product = get_product(product_id)

    if not product or product["price"] <= 0:
        await callback.answer("Этот товар сейчас недоступен для покупки", show_alert=True)
        return

    if not PAYMENT_PROVIDER_TOKEN:
        await callback.answer(
            "Оплата пока не настроена. Свяжитесь с менеджером.", show_alert=True
        )
        return

    prices = [LabeledPrice(label=product["name"], amount=product["price"] * 100)]

    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title=product["name"],
        description=product["description"] or product["name"],
        payload=product_id,
        provider_token=PAYMENT_PROVIDER_TOKEN,
        currency="RUB",
        prices=prices,
    )
    await callback.answer()


@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)


@router.message(F.successful_payment)
async def process_successful_payment(message: Message, bot: Bot):
    payment = message.successful_payment
    product = get_product(payment.invoice_payload)
    product_name = product["name"] if product else payment.invoice_payload

    await message.answer(
        f"Спасибо за заказ! Оплата на сумму {payment.total_amount / 100} руб получена.\n"
        "Мы свяжемся с вами для уточнения адреса доставки."
    )

    if ADMIN_CHAT_ID:
        user = message.from_user
        await bot.send_message(
            ADMIN_CHAT_ID,
            f"Новый заказ!\n"
            f"Товар: {product_name}\n"
            f"Сумма: {payment.total_amount / 100} руб\n"
            f"Покупатель: {user.full_name} (@{user.username or '—'}, id {user.id})",
        )


# ---------- Запуск ----------

async def main():
    if not BOT_TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN в переменных окружения")

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)

    logger.info("Бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
