import telebot
from telebot import types, apihelper
import random
import time
import json
import os

# --- НАСТРОЙКИ КАСТОМНОГО СЕРВЕРА RESPEGRAM ---
TOKEN = "1780243766:6GDmDR-SLLWeUOj-WY7PTExyIkK4TjHxwqE"

# Список ID администраторов
ADMIN_IDS = [8871078133, 1780243760]

# Файл базы данных
DB_FILE = "bd.txt"

# Ссылка на менеджера / техподдержку
KRASAVA_LINK = "http://2.27.21.133:2401/Krasava"

# Указываем шаблон для кастомного Bot API сервера Respegram
apihelper.API_URL = "https://api.respegram.ru/bot{0}/{1}"
apihelper.FILE_URL = "https://api.respegram.ru/file/bot{0}/{1}"

bot = telebot.TeleBot(TOKEN)

# --- РАБОТА С ФАЙЛОМ BD.TXT И СТРУКТУРОЙ ---
def load_data():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                raw_users = data.get("users", {})
                users_data = {}
                for k, v in raw_users.items():
                    users_data[int(k)] = {
                        "balance": v.get("balance", 0),
                        "games": v.get("games", 0),
                        "wins": v.get("wins", 0)
                    }
                vault_data = data.get("owner_vault", {"balance": 0})
                return users_data, vault_data
        except Exception:
            pass
    return {}, {"balance": 0}

def save_data():
    data = {
        "users": users,
        "owner_vault": owner_vault
    }
    try:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Ошибка сохранения БД: {e}")

# Загружаем данные при старте
users, owner_vault = load_data()
matchmaking_queue = {}
admin_states = {}
user_states = {}  # Состояния для ввода собственной ставки в играх

def get_user(user_id):
    if user_id not in users:
        users[user_id] = {"balance": 0, "games": 0, "wins": 0}
        save_data()
    return users[user_id]

def add_to_vault(amount):
    """Кабинет владельца забирает 80% от проигрыша (строго в плюс овнеру)"""
    cut = int(amount * 0.80)
    if cut < 1 and amount > 0:
        cut = 1
    owner_vault["balance"] += cut
    save_data()

# --- КЛАВИАТУРЫ ---
def main_keyboard(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn_games = types.KeyboardButton("🎮 Игровой Зал")
    btn_profile = types.KeyboardButton("👤 Профиль")
    btn_topup = types.KeyboardButton("⭐ Пополнить")
    btn_withdraw = types.KeyboardButton("💸 Вывод")
    btn_help = types.KeyboardButton("ℹ️ Помощь")
    
    markup.add(btn_games, btn_profile, btn_topup, btn_withdraw, btn_help)
    
    if user_id in ADMIN_IDS:
        btn_admin = types.KeyboardButton("👑 Админ-панель")
        markup.add(btn_admin)
        
    return markup

def admin_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("💰 Кабинет владельца (Дом)", callback_data="admin_vault"),
        types.InlineKeyboardButton("➕ Выдать звёзды", callback_data="admin_give"),
        types.InlineKeyboardButton("➖ Снять звёзды", callback_data="admin_take"),
        types.InlineKeyboardButton("📢 Сделать рассылку", callback_data="admin_broadcast"),
        types.InlineKeyboardButton("📄 Скачать базу (bd.txt)", callback_data="admin_get_db"),
        types.InlineKeyboardButton("📊 Статистика бота", callback_data="admin_stats")
    )
    return markup

def games_inline_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_pvp = types.InlineKeyboardButton("⚔️ Дуэль (PvP)", callback_data="game_pvp_menu")
    btn_cases = types.InlineKeyboardButton("📦 Кейсы", callback_data="game_cases")
    btn_slots = types.InlineKeyboardButton("🎰 Слоты", callback_data="game_slots_menu")
    btn_dice = types.InlineKeyboardButton("🎲 Кости", callback_data="game_dice_menu")
    markup.add(btn_pvp, btn_cases, btn_slots, btn_dice)
    return markup

def pvp_bets_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("⭐ 50 Stars", callback_data="pvp_create_50"),
        types.InlineKeyboardButton("⭐ 100 Stars", callback_data="pvp_create_100"),
        types.InlineKeyboardButton("⭐ 250 Stars", callback_data="pvp_create_250"),
        types.InlineKeyboardButton("⭐ 500 Stars", callback_data="pvp_create_500"),
        types.InlineKeyboardButton("✍️ Своя ставка", callback_data="pvp_create_custom")
    )
    return markup

def slots_bets_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("⭐ 25 Stars", callback_data="slots_play_25"),
        types.InlineKeyboardButton("⭐ 50 Stars", callback_data="slots_play_50"),
        types.InlineKeyboardButton("⭐ 100 Stars", callback_data="slots_play_100"),
        types.InlineKeyboardButton("⭐ 250 Stars", callback_data="slots_play_250"),
        types.InlineKeyboardButton("✍️ Своя ставка", callback_data="slots_play_custom")
    )
    return markup

def dice_bets_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("⭐ 25 Stars", callback_data="dice_play_25"),
        types.InlineKeyboardButton("⭐ 50 Stars", callback_data="dice_play_50"),
        types.InlineKeyboardButton("⭐ 100 Stars", callback_data="dice_play_100"),
        types.InlineKeyboardButton("⭐ 250 Stars", callback_data="dice_play_250"),
        types.InlineKeyboardButton("✍️ Своя ставка", callback_data="dice_play_custom")
    )
    return markup

def cases_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("📦 Обычный кейс (50 ⭐)", callback_data="case_open_50"),
        types.InlineKeyboardButton("🎁 Элитный кейс (150 ⭐)", callback_data="case_open_150"),
        types.InlineKeyboardButton("💎 VIP Кейс (300 ⭐)", callback_data="case_open_300")
    )
    return markup

# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ИГР ---

def process_slots_game(chat_id, user_id, bet):
    user = get_user(user_id)
    if user["balance"] < bet:
        bot.send_message(chat_id, f"❌ Недостаточно средств! Нужно **{bet} ⭐**", parse_mode="Markdown")
        return

    user["balance"] -= bet
    user["games"] += 1

    msg = bot.send_message(chat_id, "🎰 КРУТИМ БАРАБАНЫ...\n[ ❓ | ❓ | ❓ ]")
    time.sleep(1)

    items = ["🍎", "🍋", "7️⃣", "💎", "🍒"]

    # ~33% на выигрыш, ~67% в пользу дома
    if random.random() < 0.33:
        if random.random() < 0.20:
            chosen = random.choice(items)
            res = [chosen, chosen, chosen]
        else:
            chosen = random.choice(items)
            other = random.choice([x for x in items if x != chosen])
            res = [chosen, chosen, other]
            random.shuffle(res)
    else:
        res = random.sample(items, 3)

    if res[0] == res[1] == res[2]:
        win = bet * 3
        user["balance"] += win
        user["wins"] += 1
        result_text = f"🎉 **ДЖЕКПОТ!** +{win} ⭐"
    elif res[0] == res[1] or res[1] == res[2] or res[0] == res[2]:
        win = int(bet * 1.3)
        user["balance"] += win
        user["wins"] += 1
        result_text = f"✨ **Выигрыш!** +{win} ⭐"
    else:
        result_text = "❌ Увы, проигрыш!"
        add_to_vault(bet)

    save_data()

    bot.edit_message_text(
        f"🎰 **СЛОТЫ** (Ставка: {bet} ⭐)\n\n[ {res[0]} | {res[1]} | {res[2]} ]\n\n{result_text}\n⭐ Баланс: **{user['balance']} Stars**",
        chat_id,
        msg.message_id,
        parse_mode="Markdown"
    )

def process_dice_game(chat_id, user_id, bet):
    user = get_user(user_id)
    if user["balance"] < bet:
        bot.send_message(chat_id, f"❌ Недостаточно средств! Нужно **{bet} ⭐**", parse_mode="Markdown")
        return

    user["balance"] -= bet
    user["games"] += 1

    # Строгие шансы в костях (33% победа игрока, 67% победа бота)
    if random.random() < 0.33:
        player_score = random.randint(3, 6)
        bot_score = random.randint(1, player_score - 1)
    else:
        bot_score = random.randint(2, 6)
        player_score = random.randint(1, bot_score)

    if player_score > bot_score:
        win = int(bet * 1.6)
        user["balance"] += win
        user["wins"] += 1
        res = f"🎉 **Вы победили!** +{win} ⭐"
    else:
        res = "❌ **Бот победил!**"
        add_to_vault(bet)

    save_data()

    text = (
        f"🎲 **ИГРА В КОСТИ** (Ставка: {bet} ⭐)\n\n"
        f"👤 Ваш бросок: **{player_score}**\n"
        f"🤖 Бросок бота: **{bot_score}**\n\n"
        f"{res}\n⭐ Баланс: **{user['balance']} Stars**"
    )
    bot.send_message(chat_id, text, parse_mode="Markdown")

# --- КОМАНДЫ ---

@bot.message_handler(commands=['start'])
def start_cmd(message):
    user_id = message.from_user.id
    get_user(user_id)
    welcome_text = (
        f"👋 **Привет, {message.from_user.first_name}!**\n\n"
        "🔥 Добро пожаловать в **Dodep Bot**!\n"
        "Играй на крупную сумму ⭐, открывай элитные кейсы и побеждай в PvP ⚔️\n\n"
        f"⭐ Ваш баланс: **{users[user_id]['balance']} Stars**\n"
        "Пополните баланс через техподдержку в меню ниже 👇"
    )
    bot.send_message(message.chat.id, welcome_text, parse_mode="Markdown", reply_markup=main_keyboard(user_id))

# --- ТЕКСТОВЫЕ КНОПКИ И ОБРАБОТКА ВВОДА ---

@bot.message_handler(func=lambda m: True)
def text_handler(message):
    user_id = message.from_user.id
    text = message.text

    if text == "👑 Админ-панель":
        if user_id not in ADMIN_IDS:
            return
        bot.send_message(
            message.chat.id,
            "👑 **ПАНЕЛЬ АДМИНИСТРАТОРА**\n\nВыберите действие:",
            reply_markup=admin_keyboard(),
            parse_mode="Markdown"
        )
        return

    # Обработка пользовательского ввода собственных ставок
    if user_id in user_states:
        state = user_states[user_id]
        if state.get("action") in ["custom_pvp", "custom_slots", "custom_dice"]:
            del user_states[user_id]
            try:
                bet = int(text)
                if bet <= 0:
                    bot.send_message(message.chat.id, "❌ Ставка должна быть больше 0!")
                    return
            except ValueError:
                bot.send_message(message.chat.id, "❌ Введите корректное число!")
                return

            user = get_user(user_id)
            if user["balance"] < bet:
                bot.send_message(message.chat.id, f"❌ Недостаточно средств! Ваш баланс: **{user['balance']} ⭐**", parse_mode="Markdown")
                return

            act = state["action"]
            if act == "custom_slots":
                process_slots_game(message.chat.id, user_id, bet)
                return
            elif act == "custom_dice":
                process_dice_game(message.chat.id, user_id, bet)
                return
            elif act == "custom_pvp":
                if bet in matchmaking_queue:
                    bot.send_message(message.chat.id, "⚠️ Лобби с такой ставкой уже ждет игрока! Выберите другую сумму.")
                    return

                user["balance"] -= bet
                save_data()

                join_markup = types.InlineKeyboardMarkup()
                join_markup.add(types.InlineKeyboardButton("⚔️ Принять бой", callback_data=f"pvp_join_{bet}"))

                msg = bot.send_message(
                    message.chat.id,
                    f"⚔️ **ОТКРЫТАЯ ДУЭЛЬ**\n\n"
                    f"👤 Создатель: {message.from_user.first_name}\n"
                    f"⭐ Ставка: **{bet} Stars**\n\n"
                    f"⏳ Ожидание второго игрока...",
                    reply_markup=join_markup,
                    parse_mode="Markdown"
                )

                matchmaking_queue[bet] = {
                    "user_id": user_id,
                    "user_name": message.from_user.first_name,
                    "message_id": msg.message_id,
                    "chat_id": message.chat.id
                }
                bot.send_message(message.chat.id, "✅ Дуэль успешно создана!")
                return

    # Ожидание текста рассылки от админа
    if user_id in admin_states and admin_states[user_id] == "waiting_broadcast":
        del admin_states[user_id]
        success_count = 0
        fail_count = 0
        
        bot.send_message(message.chat.id, "🚀 Рассылка запущена...", parse_mode="Markdown")
        
        for target_id in users.keys():
            try:
                bot.send_message(target_id, text, parse_mode="Markdown")
                success_count += 1
                time.sleep(0.05)
            except Exception:
                fail_count += 1
                
        bot.send_message(
            message.chat.id,
            f"📢 **Рассылка завершена!**\n\n"
            f"✅ Успешно доставлено: `{success_count}`\n"
            f"❌ Ошибок (заблокировали бота): `{fail_count}`",
            parse_mode="Markdown"
        )
        return

    # Выдача звезд через чат
    if user_id in admin_states and admin_states[user_id] == "waiting_give":
        try:
            parts = text.split()
            target_id = int(parts[0])
            amount = int(parts[1])
            user = get_user(target_id)
            user["balance"] += amount
            save_data()
            bot.send_message(message.chat.id, f"✅ Успешно начислено **{amount} ⭐** пользователю `{target_id}`!", parse_mode="Markdown")
            bot.send_message(target_id, f"🎉 Администратор начислил вам **{amount} ⭐** на баланс!")
        except Exception:
            bot.send_message(message.chat.id, "❌ Ошибка формата! Введите через пробел: `ID СУММА`", parse_mode="Markdown")
        del admin_states[user_id]
        return

    # Снятие звезд через чат
    if user_id in admin_states and admin_states[user_id] == "waiting_take":
        try:
            parts = text.split()
            target_id = int(parts[0])
            amount = int(parts[1])
            user = get_user(target_id)
            user["balance"] = max(0, user["balance"] - amount)
            save_data()
            bot.send_message(message.chat.id, f"✅ Успешно списано **{amount} ⭐** у пользователя `{target_id}`!", parse_mode="Markdown")
            bot.send_message(target_id, f"⚠️ Администратор списал у вас **{amount} ⭐** с баланса.")
        except Exception:
            bot.send_message(message.chat.id, "❌ Ошибка формата! Введите через пробел: `ID СУММА`", parse_mode="Markdown")
        del admin_states[user_id]
        return

    if text == "🎮 Игровой Зал":
        text_menu = (
            "✨ **ИГРОВОЙ ЗАЛ** ✨\n\n"
            "📦 **Кейсы** — Открывай боксы с анимированным дропом!\n"
            "⚔️ **Дуэль (PvP)** — Сразись с игроком 1 на 1!\n"
            "🎰 **Слоты** — Классический автомат\n"
            "🎲 **Кости** — Брось вызов боту"
        )
        bot.send_message(message.chat.id, text_menu, parse_mode="Markdown", reply_markup=games_inline_keyboard())

    elif text == "👤 Профиль":
        user = get_user(user_id)
        winrate = round((user['wins'] / user['games'] * 100), 1) if user['games'] > 0 else 0
        text_profile = (
            "📊 **ВАШ ПРОФИЛЬ**\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"👤 Имя: **{message.from_user.first_name}**\n"
            f"🆔 ID: `{user_id}`\n"
            f"⭐ Баланс: **{user['balance']} Stars**\n"
            f"🎮 Всего игр: **{user['games']}**\n"
            f"🏆 Побед: **{user['wins']}** ({winrate}%)\n"
            "━━━━━━━━━━━━━━━━━━━"
        )
        bot.send_message(message.chat.id, text_profile, parse_mode="Markdown")

    elif text == "⭐ Пополнить":
        text_topup = (
            "⭐ **ПОПОЛНЕНИЕ БАЛАНСА**\n\n"
            f"Для пополнения баланса напишите менеджеру: {KRASAVA_LINK}\n"
            f"Укажите ваш ID: `{user_id}` и количество звёзд."
        )
        bot.send_message(message.chat.id, text_topup, parse_mode="Markdown")

    elif text == "💸 Вывод":
        user = get_user(user_id)
        text_withdraw = (
            "💸 **ВЫВОД СРЕДСТВ**\n\n"
            f"⭐ Ваш баланс: **{user['balance']} Stars**\n\n"
            f"Для вывода средств напишите менеджеру: {KRASAVA_LINK}\n"
            f"Укажите ваш ID: `{user_id}`."
        )
        bot.send_message(message.chat.id, text_withdraw, parse_mode="Markdown")

    elif text == "ℹ️ Помощь":
        text_help = (
            "❓ **СПРАВКА**\n\n"
            f"⭐ Все операции с пополнением и выводом звёзд производит менеджер: {KRASAVA_LINK}\n"
            "📦 Открывай кейсы, играй в слоты, кости и дуэли с другими игроками!"
        )
        bot.send_message(message.chat.id, text_help, parse_mode="Markdown")

# --- ИГРОВАЯ И АДМИНСКАЯ ЛОГИКА (CALLBACKS) ---

@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    user_id = call.from_user.id
    user = get_user(user_id)
    data = call.data

    # --- АДМИН-ПАНЕЛЬ ---
    if data == "admin_give":
        if user_id not in ADMIN_IDS:
            return
        admin_states[user_id] = "waiting_give"
        bot.send_message(call.message.chat.id, "✍️ Отправьте в чат ID игрока и сумму для выдачи через пробел (например: `123456789 5`)", parse_mode="Markdown")
        bot.answer_callback_query(call.id)
        return

    elif data == "admin_take":
        if user_id not in ADMIN_IDS:
            return
        admin_states[user_id] = "waiting_take"
        bot.send_message(call.message.chat.id, "✍️ Отправьте в чат ID игрока и сумму для списания через пробел (например: `123456789 5`)", parse_mode="Markdown")
        bot.answer_callback_query(call.id)
        return

    elif data == "admin_broadcast":
        if user_id not in ADMIN_IDS:
            return
        admin_states[user_id] = "waiting_broadcast"
        bot.send_message(call.message.chat.id, "📢 Введите текст для рассылки всем пользователям бота:", parse_mode="Markdown")
        bot.answer_callback_query(call.id)
        return

    elif data == "admin_get_db":
        if user_id not in ADMIN_IDS:
            return
        save_data()
        try:
            if os.path.exists(DB_FILE):
                with open(DB_FILE, "rb") as f:
                    bot.send_document(call.message.chat.id, f, caption="📄 Актуальная база данных `bd.txt`", parse_mode="Markdown")
                bot.answer_callback_query(call.id, "✅ База отправлена файлом!")
            else:
                bot.answer_callback_query(call.id, "❌ Файл bd.txt еще не создан!", show_alert=True)
        except Exception:
            try:
                with open(DB_FILE, "r", encoding="utf-8") as f:
                    content = f.read()
                bot.send_message(call.message.chat.id, f"📄 Содержимое `bd.txt`:\n```json\n{content}\n```", parse_mode="Markdown")
                bot.answer_callback_query(call.id, "✅ База отправлена текстом")
            except Exception as ex:
                bot.answer_callback_query(call.id, f"❌ Ошибка: {str(ex)[:50]}", show_alert=True)
        return

    elif data == "admin_stats":
        if user_id not in ADMIN_IDS:
            return
        total_users = len(users)
        total_balance = sum(u["balance"] for u in users.values())
        bot.answer_callback_query(call.id, f"👥 Игроков: {total_users}\n⭐ Балансы игроков: {total_balance}\n💰 В копилке Дома: {owner_vault['balance']} ⭐", show_alert=True)
        return

    elif data == "admin_vault":
        if user_id not in ADMIN_IDS:
            return
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("📥 Забрать себе на баланс", callback_data="admin_withdraw_vault"))
        bot.send_message(
            call.message.chat.id,
            f"💰 **КАБИНЕТ ВЛАДЕЛЬЦА (ДОМ)**\n\n"
            f"Здесь собирается 80% с проигрышей игроков.\n"
            f"Накоплено в сейфе: **{owner_vault['balance']} ⭐**",
            reply_markup=markup,
            parse_mode="Markdown"
        )
        bot.answer_callback_query(call.id)
        return

    elif data == "admin_withdraw_vault":
        if user_id not in ADMIN_IDS:
            return
        earned = owner_vault["balance"]
        if earned <= 0:
            bot.answer_callback_query(call.id, "❌ В сейфе пока пусто!", show_alert=True)
            return
        
        admin_acc = get_user(user_id)
        admin_acc["balance"] += earned
        owner_vault["balance"] = 0
        save_data()
        
        bot.edit_message_text(
            f"✅ Вы успешно забрали **{earned} ⭐** из копилки Дома на свой личный баланс!",
            call.message.chat.id,
            call.message.message_id,
            parse_mode="Markdown"
        )
        bot.answer_callback_query(call.id)
        return

    # 📦 МЕНЮ КЕЙСОВ
    if data == "game_cases":
        bot.send_message(
            call.message.chat.id,
            "📦 **ОТКРЫТИЕ КЕЙСОВ**\n\nВыберите кейс для открытия:",
            reply_markup=cases_keyboard(),
            parse_mode="Markdown"
        )

    # 📦 КЕЙСЫ (Сбалансированные крупные ставки со строгим плюсом владельца)
    elif data.startswith("case_open_"):
        cost = int(data.split("_")[2])
        if user["balance"] < cost:
            bot.answer_callback_query(call.id, f"❌ Недостаточно средств! Нужно {cost} ⭐.", show_alert=True)
            return

        user["balance"] -= cost
        user["games"] += 1

        if cost == 50:
            prizes = [0, 0, 0, 0, 0, 0, 10, 25, 50, 75]
        elif cost == 150:
            prizes = [0, 0, 0, 0, 0, 0, 30, 50, 100, 200]
        else: # 300
            prizes = [0, 0, 0, 0, 0, 0, 50, 100, 200, 400]

        msg = bot.send_message(call.message.chat.id, "📦 Открываем кейс...\n🌀 `[ 🎁 | 🎁 | 🎁 ]`", parse_mode="Markdown")
        
        dummy_items = ["💎", "🔥", "⭐", "🍒", "7️⃣", "💰"]
        for _ in range(4):
            time.sleep(0.4)
            r1, r2, r3 = random.choice(dummy_items), random.choice(dummy_items), random.choice(dummy_items)
            bot.edit_message_text(
                f"📦 Кейс в процессе...\n🌀 `[ {r1} | {r2} | {r3} ]`",
                call.message.chat.id,
                msg.message_id,
                parse_mode="Markdown"
            )

        win = random.choice(prizes)
        user["balance"] += win

        if win > cost:
            user["wins"] += 1
            res_text = f"🎉 **ПОБЕДА!** Вы выиграли **{win} ⭐**!"
        elif win > 0:
            res_text = f"✨ Выпало: **{win} ⭐** (Частичный возврат)"
            loss = cost - win
            if loss > 0:
                add_to_vault(loss)
        else:
            res_text = f"❌ Увы, кейс оказался пустым!"
            add_to_vault(cost)

        save_data()

        bot.edit_message_text(
            f"📦 **ИТОГ ОТКРЫТИЯ КЕЙСА**\n\n"
            f"🎁 Приз: **{win} ⭐**\n\n"
            f"{res_text}\n"
            f"⭐ Баланс: **{user['balance']} Stars**",
            call.message.chat.id,
            msg.message_id,
            parse_mode="Markdown"
        )

    # ⚔️ МЕНЮ PvP
    elif data == "game_pvp_menu":
        bot.send_message(
            call.message.chat.id,
            "⚔️ **ДУЭЛЬ С ИГРОКОМ**\n\nВыберите или введите ставку в звездах:",
            reply_markup=pvp_bets_keyboard(),
            parse_mode="Markdown"
        )

    elif data == "pvp_create_custom":
        user_states[user_id] = {"action": "custom_pvp"}
        bot.send_message(call.message.chat.id, "✍️ **Введите желаемую ставку в звездах:**", parse_mode="Markdown")
        bot.answer_callback_query(call.id)
        return

    elif data.startswith("pvp_create_"):
        bet = int(data.split("_")[2])
        if user["balance"] < bet:
            bot.answer_callback_query(call.id, f"❌ Недостаточно средств! Нужно {bet} ⭐", show_alert=True)
            return

        if bet in matchmaking_queue:
            bot.answer_callback_query(call.id, "⚠️ Лобби с такой ставкой уже ждет игрока!", show_alert=True)
            return

        user["balance"] -= bet
        save_data()
        
        join_markup = types.InlineKeyboardMarkup()
        join_markup.add(types.InlineKeyboardButton("⚔️ Принять бой", callback_data=f"pvp_join_{bet}"))

        msg = bot.send_message(
            call.message.chat.id,
            f"⚔️ **ОТКРЫТАЯ ДУЭЛЬ**\n\n"
            f"👤 Создатель: {call.from_user.first_name}\n"
            f"⭐ Ставка: **{bet} Stars**\n\n"
            f"⏳ Ожидание второго игрока...",
            reply_markup=join_markup,
            parse_mode="Markdown"
        )

        matchmaking_queue[bet] = {
            "user_id": user_id,
            "user_name": call.from_user.first_name,
            "message_id": msg.message_id,
            "chat_id": call.message.chat.id
        }
        bot.answer_callback_query(call.id, "✅ Дуэль создана! Ожидайте противника.")

    elif data.startswith("pvp_join_"):
        bet = int(data.split("_")[2])

        if bet not in matchmaking_queue:
            bot.answer_callback_query(call.id, "❌ Эта дуэль уже неактивна!", show_alert=True)
            return

        creator_data = matchmaking_queue[bet]
        creator_id = creator_data["user_id"]

        if creator_id == user_id:
            bot.answer_callback_query(call.id, "❌ Нельзя играть с самим собой!", show_alert=True)
            return

        if user["balance"] < bet:
            bot.answer_callback_query(call.id, f"❌ Недостаточно средств ({bet} ⭐)", show_alert=True)
            return

        user["balance"] -= bet
        del matchmaking_queue[bet]

        creator_user = get_user(creator_id)
        creator_user["games"] += 1
        user["games"] += 1

        flip = random.choice(["creator", "joiner"])
        total_bank = bet * 2

        if flip == "creator":
            creator_user["balance"] += total_bank
            creator_user["wins"] += 1
            winner_name = creator_data["user_name"]
            add_to_vault(bet)
        else:
            user["balance"] += total_bank
            user["wins"] += 1
            winner_name = call.from_user.first_name
            add_to_vault(bet)

        save_data()

        result_text = (
            f"⚔️ **ИТОГИ ДУЭЛИ (Ставка: {bet} ⭐)**\n\n"
            f"👤 {creator_data['user_name']} vs 👤 {call.from_user.first_name}\n\n"
            f"🏆 Победитель: **{winner_name}**!\n"
            f"⭐ Банк **{total_bank} Stars** зачислен победителю."
        )

        bot.edit_message_text(
            result_text,
            creator_data["chat_id"],
            creator_data["message_id"],
            parse_mode="Markdown"
        )
        bot.answer_callback_query(call.id, f"🎮 Победа за {winner_name}!")

    # 🎰 МЕНЮ СЛОТОВ
    elif data == "game_slots_menu":
        bot.send_message(
            call.message.chat.id,
            "🎰 **СЛОТЫ**\n\nВыберите ставку или укажите свою:",
            reply_markup=slots_bets_keyboard(),
            parse_mode="Markdown"
        )

    elif data == "slots_play_custom":
        user_states[user_id] = {"action": "custom_slots"}
        bot.send_message(call.message.chat.id, "✍️ **Введите желаемую ставку для игры в Слоты:**", parse_mode="Markdown")
        bot.answer_callback_query(call.id)
        return

    elif data.startswith("slots_play_"):
        bet = int(data.split("_")[2])
        process_slots_game(call.message.chat.id, user_id, bet)

    # 🎲 МЕНЮ КОСТЕЙ
    elif data == "game_dice_menu":
        bot.send_message(
            call.message.chat.id,
            "🎲 **КОСТИ**\n\nВыберите ставку или укажите свою:",
            reply_markup=dice_bets_keyboard(),
            parse_mode="Markdown"
        )

    elif data == "dice_play_custom":
        user_states[user_id] = {"action": "custom_dice"}
        bot.send_message(call.message.chat.id, "✍️ **Введите желаемую ставку для игры в Кости:**", parse_mode="Markdown")
        bot.answer_callback_query(call.id)
        return

    elif data.startswith("dice_play_"):
        bet = int(data.split("_")[2])
        process_dice_game(call.message.chat.id, user_id, bet)

    bot.answer_callback_query(call.id)

# --- ЗАПУСК ---
if __name__ == "__main__":
    print("🤖 Dodep Bot успешно запущен на Respegram Bot API.")
    bot.infinity_polling()
