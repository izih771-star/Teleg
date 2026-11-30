import hashlib
import hmac
import json
import os
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import telebot
from telebot import apihelper, types

# --- НАСТРОЙКИ КАСТОМНОГО СЕРВЕРА RESPEGRAM ---
BOT_TOKEN = os.getenv("BOT_TOKEN", "1780243809:WA7Sin6Sx9oz8CLpAyeYbST2P40kUaE-PmL")
apihelper.API_URL = os.getenv("BOT_API_URL", "https://api.respegram.ru/bot{0}/{1}")
apihelper.FILE_URL = os.getenv("BOT_FILE_URL", "https://api.respegram.ru/file/bot{0}/{1}")

SECRET_KEY = os.getenv("APP_SECRET", "change-this-secret-key")
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://example.com/miniapp.html")
API_PUBLIC_URL = os.getenv("API_PUBLIC_URL", "https://your-api-domain.example")
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8080"))
DB_FILE = os.getenv("DB_FILE", "wallet_data.json")

TON_RATE_USD = 5.20
STAR_RATE_USD = 0.015

bot = telebot.TeleBot(BOT_TOKEN)
db_lock = threading.Lock()


def now_ts() -> int:
    return int(time.time())


def default_user(uid: int, name: str = "Пользователь") -> dict:
    return {
        "uid": int(uid),
        "name": name or "Пользователь",
        "balance": 0,
        "ton": 0.0,
        "usd": 0.0,
        "history": [],
    }


def load_db() -> dict:
    if not os.path.exists(DB_FILE):
        return {"users": {}, "withdrawals": []}
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, dict):
                return {"users": {}, "withdrawals": []}
            data.setdefault("users", {})
            data.setdefault("withdrawals", [])
            return data
    except Exception:
        return {"users": {}, "withdrawals": []}


def save_db(data: dict) -> None:
    tmp = DB_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DB_FILE)


def get_or_create_user(data: dict, uid: int, name: str | None = None) -> dict:
    key = str(int(uid))
    users = data["users"]
    if key not in users:
        users[key] = default_user(int(uid), name or "Пользователь")
    elif name:
        users[key]["name"] = name
    return users[key]


def sign_uid(uid: int) -> str:
    return hmac.new(
        SECRET_KEY.encode("utf-8"),
        str(int(uid)).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_sig(uid: int, sig: str | None) -> bool:
    if not uid or not sig:
        return False
    expected = sign_uid(uid)
    return hmac.compare_digest(expected, sig)


def add_history(user: dict, text: str) -> None:
    user["history"].insert(0, {"text": text, "t": now_ts()})
    user["history"] = user["history"][:100]


def format_me(user: dict) -> dict:
    ton = round(float(user.get("ton", 0.0)), 4)
    usd = round(float(user.get("usd", 0.0)), 2)
    bal = int(user.get("balance", 0))
    ton_usd = round(ton * TON_RATE_USD, 2)
    return {
        "uid": int(user["uid"]),
        "name": user.get("name", "Пользователь"),
        "balance": bal,
        "ton": f"{ton:.3f}",
        "usd": f"{usd:.2f}",
        "ton_usd": f"{ton_usd:.2f}",
        "rate": TON_RATE_USD,
        "history": user.get("history", []),
    }


def to_usd(cur: str, amt: float) -> float:
    if cur == "usd":
        return amt
    if cur == "ton":
        return amt * TON_RATE_USD
    if cur == "stars":
        return amt * STAR_RATE_USD
    raise ValueError("Неизвестная валюта")


def from_usd(cur: str, usd_val: float) -> float:
    if cur == "usd":
        return usd_val
    if cur == "ton":
        return usd_val / TON_RATE_USD
    if cur == "stars":
        return usd_val / STAR_RATE_USD
    raise ValueError("Неизвестная валюта")


def build_webapp_url(uid: int, name: str) -> str:
    sig = sign_uid(uid)
    qs = urllib.parse.urlencode({
        "uid": int(uid),
        "sig": sig,
        "name": name or "Пользователь",
        "api": API_PUBLIC_URL,
    })
    sep = "&" if "?" in WEBAPP_URL else "?"
    return f"{WEBAPP_URL}{sep}{qs}"


@bot.message_handler(commands=["start"])
def cmd_start(message):
    uid = message.from_user.id
    full_name = (
        f"{message.from_user.first_name or ''} {message.from_user.last_name or ''}".strip()
        or message.from_user.username
        or "Пользователь"
    )
    with db_lock:
        data = load_db()
        get_or_create_user(data, uid, full_name)
        save_db(data)

    url = build_webapp_url(uid, full_name)
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("Открыть кошелёк", web_app=types.WebAppInfo(url=url)))
    bot.send_message(
        message.chat.id,
        f"Привет, {full_name}!\nВаш ID: <code>{uid}</code>\n\nНажмите кнопку ниже, чтобы открыть кошелёк, обмен и биржу.",
        parse_mode="HTML",
        reply_markup=kb,
    )


@bot.message_handler(commands=["addbal"])
def cmd_addbal(message):
    if message.from_user.id not in ADMIN_IDS:
        return
    parts = message.text.strip().split()
    if len(parts) < 4:
        bot.reply_to(message, "Формат: /addbal <uid> <stars|ton|usd> <сумма>")
        return
    try:
        target_uid = int(parts[1])
        cur = parts[2].lower()
        amt = float(parts[3])
    except ValueError:
        bot.reply_to(message, "Проверьте аргументы.")
        return

    if cur not in {"stars", "ton", "usd"}:
        bot.reply_to(message, "Валюта: stars, ton или usd.")
        return

    with db_lock:
        data = load_db()
        u = get_or_create_user(data, target_uid)
        if cur == "stars":
            u["balance"] = int(u.get("balance", 0)) + int(round(amt))
            add_history(u, f"Начислено администратором: {int(round(amt))} ⭐")
        elif cur == "ton":
            u["ton"] = float(u.get("ton", 0.0)) + amt
            add_history(u, f"Начислено администратором: +{amt:.3f} TON")
        elif cur == "usd":
            u["usd"] = float(u.get("usd", 0.0)) + amt
            add_history(u, f"Начислено администратором: +${amt:.2f} USD")
        save_db(data)

    bot.reply_to(message, f"Баланс пользователя {target_uid} обновлён.")


class WalletApiHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _set_cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, payload: dict, status: int = 200):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._set_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        return json.loads(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self._set_cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/me":
            qs = urllib.parse.parse_qs(parsed.query)
            try:
                uid = int((qs.get("uid") or ["0"])[0])
            except ValueError:
                uid = 0
            sig = (qs.get("sig") or [""])[0]
            if not verify_sig(uid, sig):
                return self._send_json({"error": "Неверная подпись"}, status=401)
            with db_lock:
                data = load_db()
                u = get_or_create_user(data, uid)
                save_db(data)
                return self._send_json(format_me(u))
        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        try:
            body = self._read_json()
        except Exception:
            return self._send_json({"error": "Некорректный JSON"}, status=400)

        try:
            uid = int(body.get("uid", 0))
        except (TypeError, ValueError):
            uid = 0
        sig = body.get("sig")
        if not verify_sig(uid, sig):
            return self._send_json({"error": "Неверная подпись"}, status=401)

        path = parsed.path

        with db_lock:
            data = load_db()
            u = get_or_create_user(data, uid)

            if path == "/api/transfer":
                try:
                    to_uid = int(body.get("to", 0))
                    amt = float(body.get("amount", 0))
                except (TypeError, ValueError):
                    return self._send_json({"error": "Неверные данные"})
                cur = str(body.get("currency", "stars")).lower()
                if to_uid <= 0 or to_uid == uid:
                    return self._send_json({"error": "Укажите корректный ID получателя"})
                if amt <= 0:
                    return self._send_json({"error": "Сумма должна быть больше 0"})
                if cur not in {"stars", "ton", "usd"}:
                    return self._send_json({"error": "Неизвестная валюта"})

                target = get_or_create_user(data, to_uid)

                if cur == "stars":
                    iamt = int(round(amt))
                    if iamt <= 0 or int(u.get("balance", 0)) < iamt:
                        return self._send_json({"error": "Недостаточно Stars"})
                    u["balance"] = int(u["balance"]) - iamt
                    target["balance"] = int(target.get("balance", 0)) + iamt
                    add_history(u, f"Перевод {iamt} ⭐ → ID {to_uid}")
                    add_history(target, f"Получено {iamt} ⭐ от ID {uid}")
                elif cur == "ton":
                    if float(u.get("ton", 0.0)) < amt:
                        return self._send_json({"error": "Недостаточно TON"})
                    u["ton"] = round(float(u["ton"]) - amt, 6)
                    target["ton"] = round(float(target.get("ton", 0.0)) + amt, 6)
                    add_history(u, f"Перевод {amt:.3f} TON → ID {to_uid}")
                    add_history(target, f"Получено {amt:.3f} TON от ID {uid}")
                elif cur == "usd":
                    if float(u.get("usd", 0.0)) < amt:
                        return self._send_json({"error": "Недостаточно USD"})
                    u["usd"] = round(float(u["usd"]) - amt, 4)
                    target["usd"] = round(float(target.get("usd", 0.0)) + amt, 4)
                    add_history(u, f"Перевод ${amt:.2f} USD → ID {to_uid}")
                    add_history(target, f"Получено ${amt:.2f} USD от ID {uid}")

                save_db(data)
                return self._send_json({"ok": True})

            if path == "/api/withdraw":
                try:
                    amt = int(round(float(body.get("amount", 0))))
                except (TypeError, ValueError):
                    amt = 0
                if amt <= 0:
                    return self._send_json({"error": "Введите сумму"})
                if int(u.get("balance", 0)) < amt:
                    return self._send_json({"error": "Недостаточно Stars"})
                u["balance"] = int(u["balance"]) - amt
                req_id = int(time.time() * 1000)
                data["withdrawals"].append({
                    "id": req_id,
                    "uid": uid,
                    "name": u.get("name", ""),
                    "amount": amt,
                    "t": now_ts(),
                    "status": "pending",
                })
                add_history(u, f"Заявка на вывод {amt} ⭐ (#{req_id})")
                save_db(data)

                for admin_id in ADMIN_IDS:
                    try:
                        bot.send_message(
                            admin_id,
                            f"📤 Новая заявка на вывод #{req_id}\nПользователь: {u.get('name')} (<code>{uid}</code>)\nСумма: <b>{amt} ⭐</b>",
                            parse_mode="HTML",
                        )
                    except Exception:
                        pass

                return self._send_json({"ok": True})

            if path == "/api/swap":
                f_cur = str(body.get("from", "")).lower()
                t_cur = str(body.get("to", "")).lower()
                try:
                    amt = float(body.get("amount", 0))
                except (TypeError, ValueError):
                    amt = 0.0
                if f_cur not in {"stars", "ton", "usd"} or t_cur not in {"stars", "ton", "usd"} or f_cur == t_cur:
                    return self._send_json({"error": "Выберите разные валюты"})
                if amt <= 0:
                    return self._send_json({"error": "Введите сумму"})

                if f_cur == "stars":
                    iamt = int(round(amt))
                    if iamt <= 0 or int(u.get("balance", 0)) < iamt:
                        return self._send_json({"error": "Недостаточно Stars"})
                    u["balance"] = int(u["balance"]) - iamt
                    usd_eq = to_usd("stars", iamt)
                    spent_label = f"{iamt} ⭐"
                elif f_cur == "ton":
                    if float(u.get("ton", 0.0)) < amt:
                        return self._send_json({"error": "Недостаточно TON"})
                    u["ton"] = round(float(u["ton"]) - amt, 6)
                    usd_eq = to_usd("ton", amt)
                    spent_label = f"{amt:.3f} TON"
                else:
                    if float(u.get("usd", 0.0)) < amt:
                        return self._send_json({"error": "Недостаточно USD"})
                    u["usd"] = round(float(u["usd"]) - amt, 4)
                    usd_eq = to_usd("usd", amt)
                    spent_label = f"${amt:.2f} USD"

                got_raw = from_usd(t_cur, usd_eq)
                if t_cur == "stars":
                    got_stars = int(round(got_raw))
                    u["balance"] = int(u.get("balance", 0)) + got_stars
                    got_label = f"{got_stars} ⭐"
                elif t_cur == "ton":
                    u["ton"] = round(float(u.get("ton", 0.0)) + got_raw, 6)
                    got_label = f"{got_raw:.4f} TON"
                else:
                    u["usd"] = round(float(u.get("usd", 0.0)) + got_raw, 4)
                    got_label = f"${got_raw:.2f} USD"

                add_history(u, f"Обмен {spent_label} → {got_label}")
                save_db(data)
                return self._send_json({"ok": True})

            if path == "/api/trade":
                side = str(body.get("side", "buy")).lower()
                try:
                    amt = float(body.get("amount", 0))
                except (TypeError, ValueError):
                    amt = 0.0
                if amt <= 0:
                    return self._send_json({"error": "Введите сумму"})

                if side == "buy":
                    if float(u.get("usd", 0.0)) < amt:
                        return self._send_json({"error": "Недостаточно USD"})
                    got_ton = amt / TON_RATE_USD
                    u["usd"] = round(float(u["usd"]) - amt, 4)
                    u["ton"] = round(float(u.get("ton", 0.0)) + got_ton, 6)
                    add_history(u, f"Покупка {got_ton:.3f} TON за ${amt:.2f} USD")
                elif side == "sell":
                    if float(u.get("ton", 0.0)) < amt:
                        return self._send_json({"error": "Недостаточно TON"})
                    got_usd = amt * TON_RATE_USD
                    u["ton"] = round(float(u["ton"]) - amt, 6)
                    u["usd"] = round(float(u.get("usd", 0.0)) + got_usd, 4)
                    add_history(u, f"Продажа {amt:.3f} TON за ${got_usd:.2f} USD")
                else:
                    return self._send_json({"error": "Неверная сторона сделки"})

                save_db(data)
                return self._send_json({"ok": True})

            return self._send_json({"error": "Not found"}, status=404)


def run_api():
    server = ThreadingHTTPServer((HOST, PORT), WalletApiHandler)
    server.serve_forever()


if __name__ == "__main__":
    if not BOT_TOKEN or BOT_TOKEN == "PASTE_YOUR_BOT_TOKEN_HERE":
        raise SystemExit("Укажите BOT_TOKEN в переменных окружения или в bot_cryptobot.py")
    threading.Thread(target=run_api, daemon=True).start()
    bot.infinity_polling(skip_pending=True)
