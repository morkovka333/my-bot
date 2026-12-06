import asyncio
import random
import json
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ChatAction

# ==========================================
# ТОКЕН (уже вставлен):
BOT_TOKEN = "9052619499:AAE-LJOEdVbI6G1feHz4tnSg0IQsjato0mo"
# ==========================================

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Файл, куда бот будет сохранять базу данных
DB_FILE = "users_db.json"

# Загружаем базу при запуске (если файл есть)
if os.path.exists(DB_FILE):
    with open(DB_FILE, "r", encoding="utf-8") as f:
        users_db = json.load(f)
else:
    users_db = {}

# Словарь для хранения тех, кто ждет ввода для батла
waiting_for_battle = {}

# --- Функция сохранения базы ---
def save_db():
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(users_db, f, ensure_ascii=False, indent=4)

# --- Кнопки ---
def get_main_keyboard():
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Оценить мой профиль", callback_data="rate_me")],
        [InlineKeyboardButton(text="⚔️ Устроить батл", callback_data="start_battle")],
        [InlineKeyboardButton(text="🆔 Узнать мой ID", callback_data="my_id")],
        [InlineKeyboardButton(text="ℹ️ Помощь", callback_data="help")]
    ])
    return keyboard

def get_cancel_keyboard():
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_battle")]
    ])
    return keyboard

# --- Тексты ---
comments = {
    "high": ["Ого, да у тебя тут всё по красоте! 🔥", "Максимальный флекс! ✨", "10/10! Тут даже придраться не к чему."],
    "medium": ["Неплохо, но есть куда стремиться. 👍", "Хороший профиль.", "Симпатично! Но заполнено не всё."],
    "low": ["Хм, аватарку бы поставить не помешало... 🙈", "Профиль немного пустоват.", "Можно и получше!"]
}

# --- Оценка ---
async def get_profile_score(user):
    score = 0
    reasons = []
    try:
        photos = await bot.get_user_profile_photos(user.id, limit=1)
        if photos.total_count > 0: score += 3; reasons.append("✅ Аватарка (+3)")
        else: reasons.append("❌ Нет аватарки (0)")
    except Exception: reasons.append("❓ Ошибка аватарки")

    if user.username: score += 2; reasons.append(f"✅ Юзернейм @{user.username} (+2)")
    else: reasons.append("❌ Нет юзернейма (0)")

    if user.first_name: score += 1; reasons.append("✅ Имя (+1)")
    if user.last_name: score += 2; reasons.append("✅ Фамилия (+2)")
    else: reasons.append("❌ Нет фамилии (0)")

    if getattr(user, 'is_premium', False): score += 2; reasons.append("✅ Premium (+2)")
    else: reasons.append("❌ Нет Premium (0)")

    return score, reasons

def generate_rating_card(name, score):
    stars = "⭐" * (score // 2) + "✩" * (5 - score // 2)
    return f"┌──────────────────────┐\n   📊 РЕЙТИНГ\n├──────────────────────┤\n   👤 {name}\n   🏆 Оценка: {score}/10\n   {stars}\n└──────────────────────┘"

# ==========================================
# СБОР ИНФОРМАЦИИ (Срабатывает на любое сообщение)
# ==========================================
@dp.message()
async def collect_info(message: Message):
    if not message.from_user: return

    uid = str(message.from_user.id)
    user = message.from_user

    # Если пользователя нет в базе, добавляем
    if uid not in users_db:
        users_db[uid] = {
            "first_name": user.first_name,
            "last_name": user.last_name,
            "username": user.username,
            "is_premium": getattr(user, 'is_premium', False),
            "messages_count": 0,
            "last_message": ""
        }
        print(f"Новый пользователь добавлен в базу: {user.first_name}")
    
    # Обновляем статистику
    users_db[uid]["messages_count"] += 1
    users_db[uid]["last_message"] = message.text
    users_db[uid]["username"] = user.username # Обновляем на случай смены ника
    
    save_db() # Сохраняем в файл на телефоне

# --- Хэндлеры ---
@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        f"Привет, {message.from_user.first_name}! 👋\n"
        "Выбери действие ниже 👇",
        reply_markup=get_main_keyboard()
    )

@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    # Секретная команда для просмотра базы
    total_users = len(users_db)
    await message.answer(f"👑 **Панель админа**\n\nВсего пользователей в базе: {total_users}\n\nБаза сохранена в файле `{DB_FILE}`.", parse_mode="Markdown")

@dp.message(Command("myid"))
async def cmd_myid(message: Message):
    await message.answer(f"🆔 Твой ID: `{message.from_user.id}`", parse_mode="Markdown")

@dp.message(Command("rate"))
async def cmd_rate(message: Message):
    await message.answer("🔍 Анализирую твой профиль...")
    await asyncio.sleep(1.2)
    score, reasons = await get_profile_score(message.from_user)
    comment = random.choice(comments["high" if score >= 9 else "medium" if score >= 6 else "low"])
    card = generate_rating_card(message.from_user.first_name, score)
    await message.answer(f"```\n{card}\n```\n\n{comment}\n\n**Детали:**\n" + "\n".join(reasons), parse_mode="Markdown", reply_markup=get_main_keyboard())

# --- Батл ---
@dp.message(Command("battle"))
async def cmd_battle(message: Message):
    waiting_for_battle[message.from_user.id] = True
    await message.answer(
        "⚔️ **Режим Рейт-Батла!**\n\n"
        "Отправь мне **цифровой ID** или **юзернейм** (без @).\n"
        "Например: `123456789` или `durov`",
        parse_mode="Markdown", reply_markup=get_cancel_keyboard()
    )

@dp.message(F.text & ~F.text.startswith("/"))
async def handle_battle_input(message: Message):
    user_id = message.from_user.id
    if not waiting_for_battle.get(user_id): return

    text = message.text.strip()
    target_user = None
    
    # 1. Если ввели цифры (ID)
    if text.isdigit():
        try:
            target_user = await bot.get_chat(int(text))
        except Exception:
            if text in users_db:
                class DBUser:
                    def __init__(self, d): 
                        self.id = int(text)
                        self.first_name = d['first_name']
                        self.last_name = d['last_name']
                        self.username = d['username']
                        self.is_premium = d['is_premium']
                target_user = DBUser(users_db[text])
    
    # 2. Если ввели текст (юзернейм)
    else:
        username = text.replace("@", "").lower()
        for uid, data in users_db.items():
            if data["username"] and data["username"].lower() == username:
                class DBUser:
                    def __init__(self, d): 
                        self.id = int(uid)
                        self.first_name = d['first_name']
                        self.last_name = d['last_name']
                        self.username = d['username']
                        self.is_premium = d['is_premium']
                target_user = DBUser(data)
                break

    if target_user:
        await message.answer("⏳ Сравниваю профили...")
        await asyncio.sleep(1.2)
        
        score1, _ = await get_profile_score(message.from_user)
        score2, _ = await get_profile_score(target_user)

        winner = f"🏆 Победил {message.from_user.first_name}!" if score1 > score2 else f"🏆 Победил {target_user.first_name}!" if score2 > score1 else "🤝 Ничья!"

        battle_card = f"┌──────────────────────┐\n   ⚔️ БАТЛ\n├──────────────────────┤\n   👤 {message.from_user.first_name}: {score1}/10\n   🆚\n   👤 {target_user.first_name}: {score2}/10\n├──────────────────────┤\n   {winner}\n└──────────────────────┘"
        await message.answer(f"```\n{battle_card}\n```", parse_mode="Markdown", reply_markup=get_main_keyboard())
    else:
        await message.answer("❌ Пользователь не найден. Он должен хотя бы раз написать боту.", reply_markup=get_main_keyboard())
    
    waiting_for_battle[user_id] = False

# --- Обработка кнопок ---
@dp.callback_query(F.data == "rate_me")
async def callback_rate(callback: CallbackQuery):
    await callback.message.edit_text("🔍 Анализирую...")
    await asyncio.sleep(1)
    score, reasons = await get_profile_score(callback.from_user)
    comment = random.choice(comments["high" if score >= 9 else "medium" if score >= 6 else "low"])
    card = generate_rating_card(callback.from_user.first_name, score)
    await callback.message.edit_text(f"```\n{card}\n```\n\n{comment}\n\n**Детали:**\n" + "\n".join(reasons), parse_mode="Markdown", reply_markup=get_main_keyboard())
    await callback.answer()

@dp.callback_query(F.data == "start_battle")
async def callback_battle(callback: CallbackQuery):
    waiting_for_battle[callback.from_user.id] = True
    await callback.message.edit_text("⚔️ **Батл!**\n\nОтправь ID или юзернейм.", parse_mode="Markdown", reply_markup=get_cancel_keyboard())
    await callback.answer()

@dp.callback_query(F.data == "cancel_battle")
async def callback_cancel(callback: CallbackQuery):
    waiting_for_battle[callback.from_user.id] = False
    await callback.message.edit_text("Отменено.", reply_markup=get_main_keyboard())
    await callback.answer()

@dp.callback_query(F.data == "my_id")
async def callback_my_id(callback: CallbackQuery):
    await callback.message.answer(f"🆔 Твой ID: `{callback.from_user.id}`", parse_mode="Markdown")
    await callback.answer()

@dp.callback_query(F.data == "help")
async def callback_help(callback: CallbackQuery):
    await callback.message.edit_text("📖 Помощь: просто пользуйся кнопками.", reply_markup=get_main_keyboard())
    await callback.answer()

async def main():
    print("Бот-Оценщик (v6) успешно запущен и работает!")
    # Тот самый проблемный кусок с отправкой сообщения убран
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
