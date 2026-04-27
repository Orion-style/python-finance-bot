import json
import os
from datetime import datetime
from pathlib import Path

import telebot
from telebot.types import ReplyKeyboardMarkup, KeyboardButton


APP_NAME = "T-bank Meneger"
DATA_DIR = Path("data")
DATA_FILE = DATA_DIR / "finance.json"

BUTTON_EXPENSE = "💸 Расход"
BUTTON_INCOME = "💰 Доход"
BUTTON_BALANCE = "💳 Баланс"
BUTTON_TOTALS = "📊 Итог"
BUTTON_SET_BALANCE = "✏️ Изменить баланс"
BUTTON_OPERATIONS = "📋 Операции"
BUTTON_RESET_TOTALS = "🔄 Сброс итогов"
BUTTON_MENU = "🏠 Меню"

STATE_WAITING_EXPENSE = "waiting_expense"
STATE_WAITING_INCOME = "waiting_income"
STATE_WAITING_BALANCE = "waiting_balance"

user_states = {}


def load_env_file(path=".env"):
    """Минимальная загрузка .env без дополнительных библиотек."""
    env_path = Path(path)

    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        clean_line = line.strip()

        if not clean_line or clean_line.startswith("#") or "=" not in clean_line:
            continue

        key, value = clean_line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def get_empty_data():
    return {
        "balance": 0.0,
        "total_income": 0.0,
        "total_expense": 0.0,
        "operations": [],
    }


def load_data():
    if not DATA_FILE.exists():
        return get_empty_data()

    with DATA_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_data(data):
    DATA_DIR.mkdir(exist_ok=True)

    with DATA_FILE.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def format_money(amount):
    return f"{amount:,.2f} ₽".replace(",", " ")


def parse_amount_and_comment(text):
    parts = text.strip().replace(",", ".").split(maxsplit=1)

    if not parts:
        raise ValueError("empty message")

    amount = float(parts[0])
    comment = parts[1] if len(parts) > 1 else "Без комментария"

    if amount <= 0:
        raise ValueError("amount must be positive")

    return amount, comment


def main_keyboard():
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.row(KeyboardButton(BUTTON_EXPENSE), KeyboardButton(BUTTON_INCOME))
    keyboard.row(KeyboardButton(BUTTON_BALANCE), KeyboardButton(BUTTON_TOTALS))
    keyboard.row(KeyboardButton(BUTTON_SET_BALANCE), KeyboardButton(BUTTON_OPERATIONS))
    return keyboard


def totals_keyboard():
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.row(KeyboardButton(BUTTON_RESET_TOTALS))
    keyboard.row(KeyboardButton(BUTTON_MENU))
    return keyboard


def add_operation(operation_type, amount, comment):
    data = load_data()
    operation = {
        "type": operation_type,
        "amount": amount,
        "comment": comment,
        "created_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
    }

    if operation_type == "income":
        data["balance"] += amount
        data["total_income"] += amount
    else:
        data["balance"] -= amount
        data["total_expense"] += amount

    data["operations"].append(operation)
    save_data(data)

    return data


def build_start_text():
    return (
        f"👋 Добро пожаловать в {APP_NAME}!\n\n"
        "Я помогу вручную вести доходы и расходы.\n"
        "Выбери действие на клавиатуре ниже."
    )


def build_balance_text():
    data = load_data()
    return f"💳 Текущий баланс: {format_money(data['balance'])}"


def build_totals_text():
    data = load_data()
    difference = data["total_income"] - data["total_expense"]

    return (
        "📊 Итог за все время\n\n"
        f"💰 Доходы: {format_money(data['total_income'])}\n"
        f"💸 Расходы: {format_money(data['total_expense'])}\n"
        f"🧾 Разница: {format_money(difference)}\n"
        f"💳 Баланс: {format_money(data['balance'])}"
    )


def build_operations_text():
    data = load_data()
    operations = data["operations"][-10:]

    if not operations:
        return "📋 Операций пока нет."

    lines = ["📋 Последние операции:\n"]

    for operation in reversed(operations):
        icon = "💰" if operation["type"] == "income" else "💸"
        sign = "+" if operation["type"] == "income" else "-"
        lines.append(
            f"{icon} {operation['created_at']} | "
            f"{sign}{format_money(operation['amount'])} | "
            f"{operation['comment']}"
        )

    return "\n".join(lines)


def reset_totals():
    data = load_data()
    data["total_income"] = 0.0
    data["total_expense"] = 0.0
    data["operations"] = []
    save_data(data)


def set_balance(amount):
    data = load_data()
    data["balance"] = amount
    save_data(data)
    return data


load_env_file()
TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN:
    raise RuntimeError(
        "Не найден BOT_TOKEN. Создай файл .env по примеру .env.example и вставь токен."
    )

bot = telebot.TeleBot(TOKEN)


@bot.message_handler(commands=["start", "help"])
def handle_start(message):
    user_states.pop(message.chat.id, None)
    bot.send_message(message.chat.id, build_start_text(), reply_markup=main_keyboard())


@bot.message_handler(func=lambda message: message.text == BUTTON_MENU)
def handle_menu(message):
    user_states.pop(message.chat.id, None)
    bot.send_message(message.chat.id, "🏠 Главное меню", reply_markup=main_keyboard())


@bot.message_handler(func=lambda message: message.text == BUTTON_EXPENSE)
def handle_expense_button(message):
    user_states[message.chat.id] = STATE_WAITING_EXPENSE
    bot.send_message(
        message.chat.id,
        "💸 Введи расход: сумма и комментарий.\nНапример: 250 кофе",
    )


@bot.message_handler(func=lambda message: message.text == BUTTON_INCOME)
def handle_income_button(message):
    user_states[message.chat.id] = STATE_WAITING_INCOME
    bot.send_message(
        message.chat.id,
        "💰 Введи доход: сумма и комментарий.\nНапример: 5000 подработка",
    )


@bot.message_handler(func=lambda message: message.text == BUTTON_SET_BALANCE)
def handle_set_balance_button(message):
    user_states[message.chat.id] = STATE_WAITING_BALANCE
    bot.send_message(message.chat.id, "✏️ Введи новый баланс одним числом.\nНапример: 12500")


@bot.message_handler(func=lambda message: message.text == BUTTON_BALANCE)
def handle_balance_button(message):
    bot.send_message(message.chat.id, build_balance_text(), reply_markup=main_keyboard())


@bot.message_handler(func=lambda message: message.text == BUTTON_TOTALS)
def handle_totals_button(message):
    bot.send_message(message.chat.id, build_totals_text(), reply_markup=totals_keyboard())


@bot.message_handler(func=lambda message: message.text == BUTTON_OPERATIONS)
def handle_operations_button(message):
    bot.send_message(message.chat.id, build_operations_text(), reply_markup=main_keyboard())


@bot.message_handler(func=lambda message: message.text == BUTTON_RESET_TOTALS)
def handle_reset_totals_button(message):
    reset_totals()
    bot.send_message(
        message.chat.id,
        "🔄 Итоги и история операций сброшены. Баланс не изменился.",
        reply_markup=main_keyboard(),
    )


@bot.message_handler(content_types=["text"])
def handle_text(message):
    state = user_states.get(message.chat.id)

    if state is None:
        bot.send_message(
            message.chat.id,
            "Я не понял команду. Выбери действие кнопкой ниже.",
            reply_markup=main_keyboard(),
        )
        return

    try:
        if state == STATE_WAITING_BALANCE:
            new_balance = float(message.text.strip().replace(",", "."))
            data = set_balance(new_balance)
            user_states.pop(message.chat.id, None)
            bot.send_message(
                message.chat.id,
                f"✅ Баланс изменен: {format_money(data['balance'])}",
                reply_markup=main_keyboard(),
            )
            return

        amount, comment = parse_amount_and_comment(message.text)
        operation_type = "income" if state == STATE_WAITING_INCOME else "expense"
        data = add_operation(operation_type, amount, comment)
        user_states.pop(message.chat.id, None)

        if operation_type == "income":
            text = (
                f"✅ Доход добавлен: +{format_money(amount)}\n"
                f"💳 Новый баланс: {format_money(data['balance'])}"
            )
        else:
            text = (
                f"✅ Расход добавлен: -{format_money(amount)}\n"
                f"💳 Новый баланс: {format_money(data['balance'])}"
            )

        bot.send_message(message.chat.id, text, reply_markup=main_keyboard())

    except ValueError:
        bot.send_message(
            message.chat.id,
            "Не получилось прочитать сумму. Введи положительное число.\nНапример: 250 кофе",
        )


if __name__ == "__main__":
    print(f"{APP_NAME} запущен")
    bot.infinity_polling()

