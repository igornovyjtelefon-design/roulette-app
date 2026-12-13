7import telebot, sqlite3, random, time, json, urllib.parse
from telebot import types

TOKEN = "9068969064:AAFD-gCgUUoFeJvN6K_-CmPGDAqkhUtbU6c" # <--- ВСТАВЬ ТОКЕН
ADMIN_ID = 8430406534
CHANNEL_ID = "@podarki_ruletki"
CHANNEL_URL = "https://t.me/podarki_ruletki"
WEBAPP_URL = "https://igornovyjtelefon-design.github.io/roulette-app/"

bot = telebot.TeleBot(TOKEN)
conn = sqlite3.connect("roulette_bot.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY, username TEXT,
    shards INTEGER DEFAULT 0, tickets INTEGER DEFAULT 0,
    last_free INTEGER DEFAULT 0, referrer_id INTEGER DEFAULT 0,
    ref_rewarded INTEGER DEFAULT 0)""")
conn.commit()

# --- ГЕНЕРАЦИЯ ССЫЛОК НА ОПЛАТУ ---
def get_invoice_link(case_id):
    try:
        prices = [types.LabeledPrice(label=f"Кейс за {case_id}⭐", amount=case_id)]
        # Создаем ссылку на оплату (работает внутри Mini App)
        return bot.create_invoice_link(
            title=f"🎁 Кейс за {case_id} ⭐", 
            description="Открой, чтобы узнать, что внутри!",
            payload=f"case_{case_id}", 
            provider_token="", 
            currency="XTR", 
            prices=prices
        )
    except Exception as e:
        print(f"Ошибка создания ссылки: {e}")
        return ""

def get_main_kb(user, uname):
    # Генерируем ссылки для всех кейсов
    links = {
        "5": get_invoice_link(5),
        "10": get_invoice_link(10),
        "25": get_invoice_link(25),
        "500": get_invoice_link(500)
    }
    links_json = urllib.parse.quote(json.dumps(links))
    
    url = f"{WEBAPP_URL}?uid={user[0]}&name={uname}&shards={user[2]}&tickets={user[3]}&links={links_json}"
    
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("🎰 Открыть Gift Roulette", web_app=types.WebAppInfo(url=url)))
    return kb

def get_user(uid, uname=""):
    cursor.execute("SELECT * FROM users WHERE user_id=?", (uid,))
    u = cursor.fetchone()
    if not u:
        cursor.execute("INSERT INTO users (user_id, username) VALUES (?,?)", (uid, uname))
        conn.commit()
        cursor.execute("SELECT * FROM users WHERE user_id=?", (uid,))
        u = cursor.fetchone()
    return u

def check_sub(uid):
    try:
        m = bot.get_chat_member(CHANNEL_ID, uid)
        return m.status in ["member", "administrator", "creator"]
    except: return False

@bot.message_handler(commands=["start"])
def start(message):
    uid = message.from_user.id
    uname = message.from_user.username or f"id{uid}"
    user = get_user(uid, uname)

    if not check_sub(uid):
        m = types.InlineKeyboardMarkup(row_width=1)
        m.add(types.InlineKeyboardButton("📢 Подписаться", url=CHANNEL_URL),
              types.InlineKeyboardButton("✅ Я подписался", callback_data="check_sub"))
        bot.send_message(message.chat.id, "🔒 <b>Подпишись на канал!</b>", parse_mode="HTML", reply_markup=m)
        return

    bot.send_message(message.chat.id, f"🎰 <b>GIFT ROULETTE</b>\n\n👤 <b>{uname}</b>\n💎 Осколки: <b>{user[2]}</b>", parse_mode="HTML", reply_markup=get_main_kb(user, uname))

@bot.callback_query_handler(func=lambda c: c.data == "check_sub")
def on_check(call):
    if not check_sub(call.from_user.id):
        bot.answer_callback_query(call.id, "❌ Подпишись!", show_alert=True)
        return
    bot.answer_callback_query(call.id, "✅ Готово!")
    bot.delete_message(call.message.chat.id, call.message.message_id)
    start(call.message)

# === ОБРАБОТКА УСПЕШНОЙ ОПЛАТЫ ===
@bot.pre_checkout_query_handler(func=lambda q: True)
def checkout(q): bot.answer_pre_checkout_query(q.id, ok=True)

@bot.message_handler(content_types=["successful_payment"])
def paid(message):
    uid = message.from_user.id
    uname = message.from_user.username or f"id{uid}"
    user = get_user(uid, uname)
    
    case_id = int(message.successful_payment.invoice_payload.split("_")[1])
    
    if case_id == 5:
        roll = random.randint(1, 100)
        if roll <= 70: win, text = "shards", f"💎 <b>{random.randint(5, 15)} осколков</b>"
        elif roll <= 95: win, text = "ticket", "🎟 <b>Билет</b>"
        else: win, text = "gift", "🧸 <b>Подарок 15 ⭐!</b>"
    elif case_id == 10:
        roll = random.randint(1, 100)
        if roll <= 60: win, text = "shards", f"💎 <b>{random.randint(15, 30)} осколков</b>"
        elif roll <= 90: win, text = "ticket", "🎟 <b>2 Билета</b>"
        else: win, text = "gift", "🎁 <b>Подарок 25 ⭐!</b>"
    elif case_id == 25:
        roll = random.randint(1, 100)
        if roll <= 50: win, text = "shards", f"💎 <b>{random.randint(50, 100)} осколков</b>"
        elif roll <= 85: win, text = "ticket", "🎟 <b>5 Билетов</b>"
        else: win, text = "gift", "🏆 <b>Подарок 50 ⭐!</b>"
    else:
        win, text = "gift", "🍾 <b>МЕГА ПОДАРОК (100 ⭐)!</b>"

    if win == "shards":
        s = int(text.split('<b>')[1].split(' ')[0])
        cursor.execute("UPDATE users SET shards=shards+? WHERE user_id=?", (s, uid))
    elif win == "ticket":
        t = 2 if case_id == 10 else 5 if case_id == 25 else 1
        cursor.execute("UPDATE users SET tickets=tickets+? WHERE user_id=?", (t, uid))
    else:
        bot.send_message(ADMIN_ID, f"🔥 <b>ВЫИГРЫШ ИЗ КЕЙСА ЗА {case_id}⭐</b>\n@{uname} (<code>{uid}</code>) выбил: {text}", parse_mode="HTML")
        cursor.execute("UPDATE users SET shards=shards+500 WHERE user_id=?", (uid,)) 

    conn.commit()
    user = get_user(uid, uname)
    bot.send_message(uid, f"✅ Оплата прошла!\n\n🎁 <b>Ты выбил:</b>\n{text}", parse_mode="HTML", reply_markup=get_main_kb(user, uname))

# === СОХРАНЕНИЕ АПГРЕЙДА И РАКЕТКИ ===
@bot.message_handler(content_types=["web_app_data"])
def webapp_data(message):
    uid = message.from_user.id
    uname = message.from_user.username or f"id{uid}"
    user = get_user(uid, uname)
    data = json.loads(message.web_app_data.data)
    action = data.get("action")

    if action == "upgrade":
        item_shards = int(data.get("shards", 0))
        mult = float(data.get("mult", 1.5))
        win = data.get("win", False)
        
        if item_shards > user[2]:
            bot.send_message(uid, "❌ Недостаточно осколков!")
            return
            
        cursor.execute("UPDATE users SET shards=shards-? WHERE user_id=?", (item_shards, uid))
        if win:
            reward = int(item_shards * mult)
            cursor.execute("UPDATE users SET shards=shards+? WHERE user_id=?", (reward, uid))
            bot.send_message(uid, f"🔥 <b>АПГРЕЙД УСПЕШЕН!</b>\nТы поднял {item_shards} 💎 на x{mult} и получил <b>{reward} 💎</b>!", parse_mode="HTML")
        else:
            bot.send_message(uid, f"💀 <b>АПГРЕЙД ПРОВАЛЕН!</b>\nТы потерял {item_shards} 💎.", parse_mode="HTML")
        conn.commit()

    elif action == "rocket":
        bet = int(data.get("bet", 0))
        mult = float(data.get("mult", 1.0))
        win = data.get("win", False)
        
        if bet > user[2]:
            bot.send_message(uid, "❌ Недостаточно осколков!")
            return
            
        cursor.execute("UPDATE users SET shards=shards-? WHERE user_id=?", (bet, uid))
        if win:
            reward = int(bet * mult)
            cursor.execute("UPDATE users SET shards=shards+? WHERE user_id=?", (reward, uid))
            bot.send_message(uid, f"🚀 <b>УСПЕШНЫЙ ЗАБОР!</b>\nТы забрал на x{mult:.2f} и получил <b>{reward} 💎</b>!", parse_mode="HTML")
        else:
            bot.send_message(uid, f"💥 <b>КРАШ!</b>\nРакета взорвалась. Ты потерял {bet} 💎.", parse_mode="HTML")
        conn.commit()

# === АДМИНКА (ВЫДАЧА БАЛАНСА) ===
@bot.message_handler(commands=["admin"])
def admin_panel(message):
    if message.from_user.id != ADMIN_ID: return
    m = types.InlineKeyboardMarkup(row_width=1)
    m.add(types.InlineKeyboardButton("💰 Установить СЕБЕ баланс", callback_data="adm_my_bal"),
          types.InlineKeyboardButton("🎁 Выдать баланс ДРУГОМУ", callback_data="adm_give_bal"))
    bot.send_message(message.chat.id, "👑 <b>Админ-панель</b>", parse_mode="HTML", reply_markup=m)

@bot.callback_query_handler(func=lambda c: c.data.startswith("adm_") and c.from_user.id == ADMIN_ID)
def admin_callbacks(call):
    bot.answer_callback_query(call.id)
    if call.data == "adm_my_bal":
        msg = bot.send_message(ADMIN_ID, "Введи число осколков для СЕБЯ (например: 999999):")
        bot.register_next_step_handler(msg, set_my_balance)
    elif call.data == "adm_give_bal":
        msg = bot.send_message(ADMIN_ID, "Введи ID игрока и сумму через пробел (например: 123456789 5000):")
        bot.register_next_step_handler(msg, give_balance_to_user)

def set_my_balance(message):
    if not message.text.isdigit(): return bot.send_message(ADMIN_ID, "❌ Ошибка. Нужно число.")
    amount = int(message.text)
    cursor.execute("UPDATE users SET shards=? WHERE user_id=?", (amount, ADMIN_ID))
    conn.commit()
    bot.send_message(ADMIN_ID, f"✅ Твой баланс изменен на {amount} 💎")

def give_balance_to_user(message):
    try:
        args = message.text.split()
        target_id = int(args[0])
        amount = int(args[1])
        cursor.execute("UPDATE users SET shards=shards+? WHERE user_id=?", (amount, target_id))
        conn.commit()
        bot.send_message(ADMIN_ID, f"✅ Игроку {target_id} выдано {amount} 💎")
    except:
        bot.send_message(ADMIN_ID, "❌ Ошибка формата. Пример: 123456789 5000")

print("Бот запущен...")
bot.polling(none_stop=True)
