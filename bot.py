import asyncio
import json
from pathlib import Path
from typing import Dict, List

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

from config import TELEGRAM_BOT_TOKEN, ALLOWED_KEYWORDS

DATA_PATH = Path(__file__).parent / "data.json"
STATE = {}  # user_id -> dict

def load_data() -> Dict[str, dict]:
    if DATA_PATH.exists():
        return json.loads(DATA_PATH.read_text(encoding='utf-8'))
    return {}

DATA = load_data()

def keywords_from_data(data: Dict[str, dict]) -> set:
    keys = set()
    for info in data.values():
        for c in info.get("courses", []):
            for token in c.lower().replace(',', ' ').split():
                if len(token) > 2:
                    keys.add(token)
    return keys

DATA_KEYWORDS = keywords_from_data(DATA)

def is_relevant(text: str) -> bool:
    low = text.lower()
    if any(k in low for k in ALLOWED_KEYWORDS):
        return True
    # простая проверка по токенам из курсов
    hits = sum(1 for t in low.split() if t in DATA_KEYWORDS)
    return hits >= 1

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    STATE[user_id] = {"interests": set()}
    kb = [
        [InlineKeyboardButton("ML/AI", callback_data="i:ml"),
         InlineKeyboardButton("Data", callback_data="i:data")],
        [InlineKeyboardButton("Product", callback_data="i:product"),
         InlineKeyboardButton("Math/Algo", callback_data="i:math")],
        [InlineKeyboardButton("MLOps", callback_data="i:mlops"),
         InlineKeyboardButton("Готово", callback_data="i:done")],
    ]
    await update.message.reply_text(
        "Привет! Я помогу с выбором между двумя магистратурами ITMO. "
        "Выбери интересы (можно несколько), потом нажми 'Готово'.",
        reply_markup=InlineKeyboardMarkup(kb)
    )

async def on_interest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    STATE.setdefault(user_id, {"interests": set()})
    code = query.data.split(":")[1]
    if code == "done":
        rec = make_recommendation(STATE[user_id].get("interests", set()))
        await query.edit_message_text(rec)
        await query.message.reply_text("Задай вопрос по учебным планам, например: 'какие есть дисциплины по выбору?'")
    else:
        STATE[user_id]["interests"].add(code)
        await query.edit_message_text(f"Отмечено: {', '.join(sorted(STATE[user_id]['interests']))}. "
                                      f"Нажми 'Готово', когда закончил.")

def make_recommendation(interests: set) -> str:
    if not DATA:
        return "Данные ещё не собраны. Сначала запусти парсер (python parser.py)."

    # Считаем пересечение тегов программы и интересов
    scored = []
    for url, info in DATA.items():
        tags = set(info.get("tags", []))
        score = len(tags & interests)
        scored.append((score, info.get("title", url), url))
    scored.sort(reverse=True)
    best = scored[0] if scored else (0, "—", "")
    lines = ["Предварительная рекомендация:"]
    lines.append(f"- Приоритет: {best[1]} ({best[2]})")
    lines.append("Почему: пересечение интересов с тегами программы "
                 f"= {best[0]} (из " + ", ".join(sorted(interests)) + ")")
    # Мини‑подборка дисциплин по ключевым словам интересов
    samples = suggest_courses(interests)
    if samples:
        lines.append("\nПосмотри дисциплины:")
        for s in samples[:12]:
            lines.append(f"• {s}")
    return "\n".join(lines)

def suggest_courses(interests: set) -> List[str]:
    out = []
    for info in DATA.values():
        for c in info.get("courses", []):
            low = c.lower()
            if "ml" in interests and any(k in low for k in ["ml", "машин", "нейрон", "обучен"]):
                out.append(c)
            if "data" in interests and any(k in low for k in ["data", "данн", "sql", "etl", "аналит"]):
                out.append(c)
            if "product" in interests and any(k in low for k in ["product", "продакт", "управлен", "маркет"]):
                out.append(c)
            if "math" in interests and any(k in low for k in ["матем", "вероят", "оптимизац", "алгоритм"]):
                out.append(c)
            if "mlops" in interests and any(k in low for k in ["mlops", "devops", "docker", "kubern"]):
                out.append(c)
    # удаляем дубли
    seen = set()
    uniq = []
    for x in out:
        k = x.lower()
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text or ""
    if not is_relevant(text):
        await update.message.reply_text("Я отвечаю только по вопросам про учебные планы и дисциплины этих двух магистратур.")
        return

    # Простой QA: ищем все курсы, где присутствует слово из запроса
    tokens = [t for t in text.lower().split() if len(t) > 2]
    matches = []
    for info in DATA.values():
        for c in info.get("courses", []):
            low = c.lower()
            if any(t in low for t in tokens):
                matches.append(c)
    if matches:
        sample = sorted(set(matches))[:20]
        await update.message.reply_text("Нашёл по запросу:\n- " + "\n- ".join(sample))
    else:
        await update.message.reply_text("По моим данным не нашёл. Попробуй переформулировать или уточнить вопрос.")

def main():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(on_interest, pattern=r"^i:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
