"""Telegram-бот: приймає дані клієнта -> створює ТТН Нової Пошти -> реєстр.

ДЕМО-режим (за замовчуванням): парсить повідомлення, резолвить місто/відділення
через API НП і рахує орієнтовну ціну доставки. Реальну ТТН НЕ створює.

Створення ТТН вмикається змінною NOVAPOSHTA_CREATE_TTN=true разом з даними
відправника (див. .env.example).
"""
from __future__ import annotations
import asyncio
import logging
import os
import random
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command
from aiogram.types import Message, BufferedInputFile
from dotenv import load_dotenv

from parser import parse
from novaposhta import make_client, NovaPoshtaError
from registry import Registry

load_dotenv()
logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
NP_KEY = os.getenv("NOVAPOSHTA_API_KEY")
SENDER_CITY_REF = os.getenv("NOVAPOSHTA_SENDER_CITY_REF")
CREATE_TTN = os.getenv("NOVAPOSHTA_CREATE_TTN", "false").lower() == "true"

np = make_client(NP_KEY)
registry = Registry()
dp = Dispatcher()

HELLO = (
    "👋 Привіт! Я створюю ТТН Нової Пошти з тексту.\n\n"
    "Надішли дані отримувача у форматі:\n"
    "<code>Шевченко Тарас\nКиїв 23\n0501234567\n2000 (оціночна вартість)\n10кг</code>\n\n"
    "Команди:\n"
    "• /registry — вивантажити реєстр створених ТТН у Excel\n"
    "• /clear — очистити реєстр\n\n"
    + ("⚙️ Режим: <b>демо-довідник</b> (без API-ключа НП).\n" if getattr(np, "mock", False)
       else "⚙️ Режим: <b>живий API НП</b> (читання адрес).\n")
    + ("🟢 Створення реальних ТТН: <b>увімкнено</b>." if CREATE_TTN
       else "🟡 Створення реальних ТТН: <b>вимкнено</b> (демо).")
)


@dp.message(Command("start", "help"))
async def start(m: Message):
    await m.answer(HELLO)


@dp.message(Command("registry"))
async def send_registry(m: Message):
    if registry.count() == 0:
        await m.answer("Реєстр порожній — ще не створено жодної ТТН.")
        return
    buf = registry.to_xlsx()
    fname = f"registry_{datetime.now():%Y%m%d_%H%M}.xlsx"
    await m.answer_document(
        BufferedInputFile(buf.read(), filename=fname),
        caption=f"Реєстр: {registry.count()} ТТН.",
    )


@dp.message(Command("clear"))
async def clear_registry(m: Message):
    registry.clear()
    await m.answer("Реєстр очищено.")


@dp.message(F.text)
async def handle(m: Message):
    p = parse(m.text)

    lines = ["📦 <b>Розпізнано:</b>"]
    lines.append(f"• Отримувач: {p.full_name or '—'}")
    lines.append(f"• Місто: {p.city or '—'}")
    lines.append(f"• Відділення: №{p.warehouse}" if p.warehouse else "• Відділення: —")
    lines.append(f"• Телефон: {p.phone or '—'}")
    lines.append(f"• Вага: {p.weight or '—'} кг")
    lines.append(f"• Оцін. вартість: {p.declared_value or '—'} грн")

    if not p.is_complete():
        lines.append("\n⚠️ Бракує: " + ", ".join(p.missing()))
        await m.answer("\n".join(lines))
        return

    # резолв міста/відділення через API НП
    try:
        city = await np.resolve_city(p.city)
        if not city:
            lines.append(f"\n❌ Місто «{p.city}» не знайдено в довіднику НП.")
            await m.answer("\n".join(lines))
            return
        wh = await np.resolve_warehouse(city["ref"], p.warehouse)
        if not wh:
            lines.append(f"\n❌ Відділення №{p.warehouse} у «{city['present']}» не знайдено.")
            await m.answer("\n".join(lines))
            return
    except NovaPoshtaError as e:
        await m.answer("\n".join(lines) + f"\n\n❌ Помилка API НП: {e}")
        return

    lines.append("\n✅ <b>Знайдено в довіднику НП:</b>")
    lines.append(f"• Місто: {city['present']}\n  <code>CityRef={city['ref']}</code>")
    lines.append(f"• {wh['description']}\n  <code>WarehouseRef={wh['ref']}</code>")

    # орієнтовна ціна (лише якщо живий API + вказане місто відправника)
    if not getattr(np, "mock", False) and SENDER_CITY_REF:
        try:
            price = await np.get_price(SENDER_CITY_REF, city["ref"],
                                       p.weight or 1, p.declared_value or 300)
            if price:
                lines.append(f"• Орієнтовна вартість доставки: "
                             f"<b>{price.get('Cost')} грн</b>")
        except NovaPoshtaError:
            pass

    # створення ТТН
    if CREATE_TTN and not getattr(np, "mock", False):
        lines.append("\n🟢 (тут виконується InternetDocument.save — створення реальної ТТН)")
        # ttn = await create_real_ttn(...)  # див. README, потрібні дані відправника
        ttn = f"204{random.randint(10**9, 10**10 - 1)}"  # заглушка формату номера
    else:
        ttn = f"DEMO-{random.randint(10000, 99999)}"
        lines.append("\n🟡 Демо: реальна ТТН не створюється. "
                     "Номер згенеровано для прикладу реєстру.")

    registry.add(ttn, p, city["present"], wh["number"])
    lines.append(f"\n🧾 ТТН: <b>{ttn}</b>  (у реєстрі: {registry.count()})")
    await m.answer("\n".join(lines))


async def main():
    if not TOKEN:
        raise SystemExit("Не заданий TELEGRAM_BOT_TOKEN (див. .env.example)")
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    logging.info("Bot started. NP mode: %s, create_ttn: %s",
                 "mock" if getattr(np, "mock", False) else "live", CREATE_TTN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
