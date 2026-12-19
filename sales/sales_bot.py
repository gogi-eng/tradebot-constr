#!/usr/bin/env python3
"""Telegram sales bot for Tradebot-constr.

Flow:
  /start -> Buy -> USDT (ERC-20) payment instructions -> buyer submits tx hash
  -> on-chain verification -> license key + zip archive / download link.

Only the Python standard library is required.
"""
from __future__ import annotations

import html
import json
import os
import re
import secrets
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_env(path: Path) -> None:
    """Minimal .env loader (systemd EnvironmentFile also works)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env(ROOT / ".env")

TOKEN = os.getenv("SALES_BOT_TOKEN", "").strip()
PAYMENT_ADDRESS = os.getenv("PAYMENT_ADDRESS", "0x9aef48799ce615976da751a59fcbe3b82da48d24").strip()
PRICE_USDT = float(os.getenv("PRICE_USDT", "2500"))

# Pricing tiers. Each tier has its own price, label and description.
TIERS = {
    "starter": {"price": float(os.getenv("PRICE_STARTER", "49")), "label": "Starter", "desc": "Paper trading + signals"},
    "pro": {"price": float(os.getenv("PRICE_PRO", "499")), "label": "Pro", "desc": "Full source + live trading"},
    "enterprise": {"price": float(os.getenv("PRICE_ENTERPRISE", "2500")), "label": "Enterprise", "desc": "White-label + priority"},
}
TIER_ALIASES = {"buy": "pro"}
NETWORK = os.getenv("PAYMENT_NETWORK", "Ethereum (ERC-20)")
USDT_CONTRACT = os.getenv("USDT_CONTRACT", "0xdAC17F958D2ee523a2206206994597C13D831ec7").strip()
USDT_DECIMALS = int(os.getenv("USDT_DECIMALS", "6"))
ETH_RPC_URL = os.getenv("ETH_RPC_URL", "https://ethereum-rpc.publicnode.com").strip()
MIN_CONFIRMATIONS = int(os.getenv("MIN_CONFIRMATIONS", "6"))
ZIP_PATH = Path(os.getenv("PRODUCT_ZIP_PATH", str(ROOT / "product" / "tradebot-constr.zip")))
DOWNLOAD_URL = os.getenv("PRODUCT_DOWNLOAD_URL", "").strip()
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "").strip()
ADMIN_SECRET = os.getenv("ADMIN_SECRET", "").strip()
SUPPORT_CONTACT = os.getenv("SUPPORT_CONTACT", "").strip()
DB_PATH = Path(os.getenv("SALES_DB", str(ROOT / "sales.db")))

API = f"https://api.telegram.org/bot{TOKEN}"
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
TX_RE = re.compile(r"^0x[a-fA-F0-9]{64}$")

if not TOKEN:
    sys.exit("SALES_BOT_TOKEN is not set")


# --------------------------------------------------------------------- DB
def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                username TEXT,
                status TEXT NOT NULL DEFAULT 'new',
                txid TEXT UNIQUE,
                last_txid TEXT,
                amount REAL NOT NULL,
                license_key TEXT,
                created_at TEXT NOT NULL,
                paid_at TEXT
            )
            """
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )


def get_setting(key: str) -> str:
    with db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else ""


def set_setting(key: str, value: str) -> None:
    with db() as conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_license() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    groups = ["".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3)]
    return "TB-" + "-".join(groups)


def tier_price(tier: str) -> float:
    return TIERS.get(tier, TIERS["pro"])["price"]


def tier_label(tier: str) -> str:
    return TIERS.get(tier, TIERS["pro"])["label"]


def create_order(chat_id: int, username: str, tier: str = "pro") -> sqlite3.Row:
    if tier in TIER_ALIASES:
        tier = TIER_ALIASES[tier]
    if tier not in TIERS:
        tier = "pro"
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO orders(chat_id, username, status, amount, created_at) "
            "VALUES(?, ?, 'new', ?, ?)",
            (str(chat_id), username or "", tier_price(tier), now_iso()),
        )
        order_id = cur.lastrowid
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    return row


def latest_order(chat_id: int) -> sqlite3.Row | None:
    with db() as conn:
        return conn.execute(
            "SELECT * FROM orders WHERE chat_id = ? ORDER BY id DESC LIMIT 1", (str(chat_id),)
        ).fetchone()


def active_order(chat_id: int) -> sqlite3.Row | None:
    with db() as conn:
        return conn.execute(
            "SELECT * FROM orders WHERE chat_id = ? AND status IN ('new','awaiting_tx','pending','failed') "
            "ORDER BY id DESC LIMIT 1",
            (str(chat_id),),
        ).fetchone()


def get_order(order_id: int) -> sqlite3.Row | None:
    with db() as conn:
        return conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()


def update_order(order_id: int, **fields) -> None:
    if not fields:
        return
    cols = ", ".join(f"{key} = ?" for key in fields)
    with db() as conn:
        conn.execute(f"UPDATE orders SET {cols} WHERE id = ?", (*fields.values(), order_id))


# ----------------------------------------------------------------- Telegram
def tg(method: str, payload: dict | None = None, timeout: float = 40.0) -> dict:
    body = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(
        f"{API}/{method}", data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    if not data.get("ok"):
        raise RuntimeError(data.get("description", "telegram error"))
    return data["result"]


def send(chat_id: int | str, text: str, keyboard: list | None = None) -> None:
    payload: dict = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if keyboard:
        payload["reply_markup"] = {"inline_keyboard": keyboard}
    tg("sendMessage", payload)


def answer_callback(callback_id: str, text: str = "") -> None:
    try:
        tg("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})
    except Exception:
        pass


def send_document(chat_id: int | str, path: Path, caption: str) -> None:
    boundary = "----Tradebot" + secrets.token_hex(8)
    chunks: list[bytes] = []

    def field(name: str, value: str) -> None:
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode()
        )

    field("chat_id", str(chat_id))
    field("caption", caption)
    field("parse_mode", "HTML")
    chunks.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; filename=\"{path.name}\"\r\n"
        f"Content-Type: application/zip\r\n\r\n".encode()
        + path.read_bytes()
        + b"\r\n"
    )
    chunks.append(f"--{boundary}--\r\n".encode())
    body = b"".join(chunks)
    req = urllib.request.Request(
        f"{API}/sendDocument",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(req, timeout=120) as response:
        data = json.loads(response.read().decode("utf-8"))
    if not data.get("ok"):
        raise RuntimeError(data.get("description", "sendDocument failed"))


# ------------------------------------------------------------------- RPC
def rpc(method: str, params: list) -> object:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        ETH_RPC_URL, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=25) as response:
        data = json.loads(response.read().decode("utf-8"))
    if data.get("error"):
        raise RuntimeError(str(data["error"]))
    return data.get("result")


def hex_int(value: str | None) -> int:
    if not value or value == "0x":
        return 0
    return int(value, 16)


def verify_payment(txid: str, expected_usdt: float | None = None) -> tuple[str, str]:
    """Return (status, human message); status: paid/pending/wrong/failed/error."""
    price = expected_usdt if expected_usdt is not None else PRICE_USDT
    try:
        receipt = rpc("eth_getTransactionReceipt", [txid])
        if receipt is None:
            return "pending", "Transaction not found yet. If you just sent it, wait a minute and resend the hash."
        if receipt.get("status") != "0x1":
            return "failed", "This transaction failed on-chain. No funds were transferred by the contract."

        expected = int(round(price * (10 ** USDT_DECIMALS)))
        target = PAYMENT_ADDRESS.lower()
        received = 0
        for log in receipt.get("logs") or []:
            if (log.get("address") or "").lower() != USDT_CONTRACT.lower():
                continue
            topics = log.get("topics") or []
            if len(topics) < 3 or (topics[0] or "").lower() != TRANSFER_TOPIC:
                continue
            if ("0x" + topics[2][-40:]).lower() != target:
                continue
            received += hex_int(log.get("data"))

        if received < expected:
            got = received / (10 ** USDT_DECIMALS)
            return (
                "wrong",
                f"Received {got:,.6f} USDT to the payment address, expected {price:,.2f} USDT. "
                "Check the network (ERC-20) and amount.",
            )

        latest = hex_int(str(rpc("eth_blockNumber", [])))
        block = hex_int(receipt.get("blockNumber"))
        confirmations = max(0, latest - block + 1)
        if confirmations < MIN_CONFIRMATIONS:
            return (
                "pending",
                f"Payment found. Confirmations: {confirmations}/{MIN_CONFIRMATIONS}. "
                "Wait a little and resend the same hash.",
            )
        return "paid", f"Payment confirmed ({confirmations} confirmations)."
    except Exception as exc:  # noqa: BLE001
        return "error", f"Could not verify the transaction right now: {exc}"


# ------------------------------------------------------------------ sales
def sales_ready() -> bool:
    return bool(PAYMENT_ADDRESS.startswith("0x") and len(PAYMENT_ADDRESS) == 42) and (
        ZIP_PATH.exists() or bool(DOWNLOAD_URL)
    )


def price_label() -> str:
    return f"{PRICE_USDT:,.0f} USDT"


def payment_text(order_id: int, chat_id: int | str | None = None) -> str:
    order = get_order(order_id)
    amount = order["amount"] if order else PRICE_USDT
    cid = chat_id if chat_id is not None else (order["chat_id"] if order else "0")
    return (
        f"🧾 <b>Order #{order_id}</b>\n\n"
        f"<b>Tradebot-constr</b> — full-stack crypto trading bot platform\n"
        f"{t(cid, 'payment_price')}: <b>{amount:,.2f} USDT</b>\n\n"
        f"{t(cid, 'payment_network')}: <b>{html.escape(NETWORK)}</b>\n"
        f"Token contract: <code>{html.escape(USDT_CONTRACT)}</code>\n"
        f"{t(cid, 'payment_amount')}: <b>{amount:,.2f} USDT</b>\n\n"
        f"{t(cid, 'payment_send')}\n"
        f"<code>{html.escape(PAYMENT_ADDRESS)}</code>\n\n"
        f"⚠️ {t(cid, 'payment_warn')}\n\n"
        f"{t(cid, 'payment_after')}"
    )


def payment_keyboard(order_id: int) -> list:
    return [
        [{"text": "I've paid — send TXID", "callback_data": f"tx:{order_id}"}],
        [{"text": "Cancel", "callback_data": f"cancel:{order_id}"}],
    ]


def deliver(chat_id: int | str, order: sqlite3.Row) -> None:
    key = order["license_key"] or ""
    caption = (
        f"✅ <b>Payment confirmed</b> — order #{order['id']}\n\n"
        f"License key:\n<code>{html.escape(key)}</code>\n\n"
        f"Keep this key: it is your single-user license. "
        f"Resale of the source code is prohibited."
    )
    if ZIP_PATH.exists():
        try:
            send_document(chat_id, ZIP_PATH, caption)
        except Exception as exc:  # noqa: BLE001
            send(chat_id, caption + f"\n\nArchive delivery failed: {html.escape(str(exc))}")
    elif DOWNLOAD_URL:
        send(
            chat_id,
            caption + f"\n\nDownload: <a href=\"{html.escape(DOWNLOAD_URL)}\">{html.escape(DOWNLOAD_URL)}</a>",
        )
    else:
        send(
            chat_id,
            caption + "\n\nThe archive is being prepared. Support will contact you shortly.",
        )


def notify_admin(text: str) -> None:
    admin = ADMIN_CHAT_ID or get_setting("admin_chat")
    if admin:
        try:
            send(admin, text)
        except Exception:
            pass


def is_admin(chat_id: int | str) -> bool:
    admin = ADMIN_CHAT_ID or get_setting("admin_chat")
    return bool(admin) and str(chat_id) == str(admin)


# ------------------------------------------------------------------- i18n
STRINGS = {
    "en": {
        "start_title": "Tradebot-constr",
        "start_sub": "Full-stack crypto trading bot platform for Binance, Bybit and Weex.",
        "start_features": "No-code strategy constructor, backtesting, paper/testnet execution and a leaderboard.",
        "choose_plan": "Choose your plan:",
        "starter_desc": "paper trading + signals",
        "pro_desc": "full source + live trading",
        "enterprise_desc": "white-label + priority",
        "trial_note": "Every tier includes a 7-day paper-trading trial.",
        "risk_note": "This is software infrastructure, not financial advice or a profit guarantee.",
        "lang_btn": "Русский",
        "lang_next": "ru",
        "payment_price": "Price",
        "payment_network": "Network",
        "payment_amount": "Amount",
        "payment_send": "Send exactly this amount to:",
        "payment_warn": "Use the Ethereum (ERC-20) network only. Sending on another network or a different token will result in loss of funds.",
        "payment_after": "After sending, tap the button below and paste the transaction hash.",
    },
    "ru": {
        "start_title": "Tradebot-constr",
        "start_sub": "Готовая платформа торговых ботов для Binance, Bybit и Weex.",
        "start_features": "Конструктор стратегий без кода, бэктест, бумажная/тестовая и живая торговля.",
        "choose_plan": "Выберите тариф:",
        "starter_desc": "бумажная торговля + сигналы",
        "pro_desc": "полный исходный код + живая торговля",
        "enterprise_desc": "white-label + приоритет",
        "trial_note": "Каждый тариф включает 7-дневный пробный период бумажной торговли.",
        "risk_note": "Это программная инфраструктура, а не финансовая рекомендация или гарантия прибыли.",
        "lang_btn": "English",
        "lang_next": "en",
        "payment_price": "Цена",
        "payment_network": "Сеть",
        "payment_amount": "Сумма",
        "payment_send": "Отправьте ровно эту сумму на:",
        "payment_warn": "Используйте только сеть Ethereum (ERC-20). Отправка в другой сети или другого токена приведёт к потере средств.",
        "payment_after": "После отправки нажмите кнопку ниже и вставьте хеш транзакции.",
    },
}


def get_lang(chat_id: int | str) -> str:
    lang = get_setting(f"lang:{chat_id}")
    return lang if lang in STRINGS else "en"


def set_lang(chat_id: int | str, lang: str) -> None:
    if lang in STRINGS:
        set_setting(f"lang:{chat_id}", lang)


def t(chat_id: int | str, key: str) -> str:
    return STRINGS[get_lang(chat_id)].get(key, key)


def start_text(chat_id: int | str) -> str:
    s = TIERS["starter"]["price"]
    p = TIERS["pro"]["price"]
    e = TIERS["enterprise"]["price"]
    return (
        f"👋 <b>{t(chat_id, 'start_title')}</b>\n\n"
        f"{t(chat_id, 'start_sub')}\n"
        f"{t(chat_id, 'start_features')}\n\n"
        f"<b>{t(chat_id, 'choose_plan')}</b>\n"
        f"• Starter — <b>{s:,.0f} USDT</b> ({t(chat_id, 'starter_desc')})\n"
        f"• Pro — <b>{p:,.0f} USDT</b> ({t(chat_id, 'pro_desc')})\n"
        f"• Enterprise — <b>{e:,.0f} USDT+</b> ({t(chat_id, 'enterprise_desc')})\n\n"
        f"{t(chat_id, 'trial_note')}\n"
        f"⚠️ {t(chat_id, 'risk_note')}"
    )


def start_keyboard(chat_id: int | str) -> list:
    return [
        [{"text": f"Starter — {TIERS['starter']['price']:,.0f} USDT", "callback_data": "tier:starter"}],
        [{"text": f"Pro — {TIERS['pro']['price']:,.0f} USDT", "callback_data": "tier:pro"}],
        [{"text": f"Enterprise — {TIERS['enterprise']['price']:,.0f} USDT+", "callback_data": "tier:enterprise"}],
        [{"text": f"🌐 {t(chat_id, 'lang_btn')}", "callback_data": f"lang:{t(chat_id, 'lang_next')}"}],
    ]


def not_ready_text() -> str:
    extra = f"\n\nContact: {html.escape(SUPPORT_CONTACT)}" if SUPPORT_CONTACT else ""
    return (
        "⏳ Checkout is being configured.\n\n"
        "The payment address or product archive is not set yet. Please check back soon."
        + extra
    )


# --------------------------------------------------------------- handlers
def handle_start(chat_id: int) -> None:
    send(chat_id, start_text(chat_id), start_keyboard(chat_id))


def handle_buy(chat_id: int, username: str, tier: str = "pro") -> None:
    if not sales_ready():
        send(chat_id, not_ready_text())
        return
    order = create_order(chat_id, username, tier)
    send(chat_id, payment_text(order["id"], chat_id), payment_keyboard(order["id"]))
    notify_admin(
        f"🆕 New order #{order['id']} from @{html.escape(username or 'unknown')} "
        f"({chat_id}) — {tier_label(tier)} {order['amount']:,.0f} USDT"
    )


def handle_status(chat_id: int) -> None:
    order = latest_order(chat_id)
    if not order:
        send(chat_id, "No orders yet. Tap /buy to start.", start_keyboard(chat_id))
        return
    text = (
        f"Order #{order['id']}\n"
        f"Status: <b>{html.escape(order['status'])}</b>\n"
        f"Amount: {order['amount']:,.2f} USDT\n"
    )
    if order["txid"]:
        text += f"TXID: <code>{html.escape(order['txid'])}</code>\n"
    if order["license_key"]:
        text += f"License: <code>{html.escape(order['license_key'])}</code>\n"
    if order["status"] == "paid":
        text += "\nIf you need the archive again, contact support."
    send(chat_id, text)


def handle_tx(chat_id: int, txid: str) -> None:
    order = active_order(chat_id)
    if not order:
        send(chat_id, "No active order. Tap /buy first.", start_keyboard(chat_id))
        return
    if order["status"] == "paid":
        send(chat_id, "This order is already paid. Use /status to see the license.")
        return
    if not TX_RE.match(txid):
        send(chat_id, "That does not look like an Ethereum transaction hash. Send the full 0x... hash.")
        return

    update_order(order["id"], status="pending", last_txid=txid)
    send(chat_id, "🔎 Checking the transaction on Ethereum…")

    status, message = verify_payment(txid, expected_usdt=order["amount"])
    if status == "paid":
        with db() as conn:
            used = conn.execute(
                "SELECT id FROM orders WHERE txid = ? AND id != ?", (txid, order["id"])
            ).fetchone()
        if used:
            update_order(order["id"], status="failed")
            send(chat_id, "This transaction hash is already used by another order. Contact support.")
            return
        key = new_license()
        update_order(
            order["id"], status="paid", txid=txid, license_key=key, paid_at=now_iso()
        )
        paid_order = get_order(order["id"])
        if paid_order:
            deliver(chat_id, paid_order)
            notify_admin(
                f"💰 Paid order #{paid_order['id']} — @{html.escape(paid_order['username'] or 'unknown')}\n"
                f"TXID: {txid}\nLicense: {key}\nAmount: {paid_order['amount']:,.2f} USDT"
            )
    elif status == "pending":
        send(chat_id, f"⏳ {message}\n\nSend the same transaction hash again in a minute.")
    elif status == "wrong":
        update_order(order["id"], status="failed")
        send(chat_id, f"❌ {message}\n\nIf you already sent funds, contact support with the TXID.")
    else:
        update_order(order["id"], status="failed")
        send(chat_id, f"❌ {message}")


def handle_admin(chat_id: int, text: str) -> None:
    parts = text.split(maxsplit=1)
    if len(parts) < 2 or not ADMIN_SECRET or parts[1].strip() != ADMIN_SECRET:
        send(chat_id, "Not authorized.")
        return
    set_setting("admin_chat", str(chat_id))
    send(chat_id, "✅ Admin chat bound. You will receive order notifications.")


def handle_orders(chat_id: int) -> None:
    if not is_admin(chat_id):
        send(chat_id, "Not authorized.")
        return
    with db() as conn:
        rows = conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 15").fetchall()
    if not rows:
        send(chat_id, "No orders yet.")
        return
    lines = ["<b>Recent orders</b>"]
    for row in rows:
        lines.append(
            f"#{row['id']} · {row['status']} · {row['amount']:,.0f} USDT · "
            f"@{html.escape(row['username'] or 'unknown')} · {html.escape(row['created_at'][:19])}"
        )
    send(chat_id, "\n".join(lines))


def handle_confirm(chat_id: int, text: str) -> None:
    if not is_admin(chat_id):
        send(chat_id, "Not authorized.")
        return
    parts = text.split()
    if len(parts) != 2 or not parts[1].isdigit():
        send(chat_id, "Usage: /confirm <order_id>")
        return
    order = get_order(int(parts[1]))
    if not order:
        send(chat_id, "Order not found.")
        return
    if order["status"] == "paid":
        send(chat_id, "Order is already paid.")
        return
    key = order["license_key"] or new_license()
    update_order(
        order["id"],
        status="paid",
        txid=order["txid"] or f"manual-{order['id']}",
        license_key=key,
        paid_at=now_iso(),
    )
    paid_order = get_order(order["id"])
    if paid_order:
        deliver(paid_order["chat_id"], paid_order)
        send(chat_id, f"Order #{order['id']} marked paid and delivered.")
        notify_admin(f"✅ Manual confirmation: order #{order['id']} delivered.")


def handle_message(message: dict) -> None:
    chat = message.get("chat") or {}
    if chat.get("type") != "private":
        return
    chat_id = chat.get("id")
    if not chat_id:
        return
    username = message.get("from", {}).get("username") or ""
    text = (message.get("text") or "").strip()
    if not text:
        send(chat_id, "Send /start to open the menu.")
        return

    if text.startswith("/start"):
        handle_start(chat_id)
    elif text.startswith("/buy"):
        handle_buy(chat_id, username)
    elif text.startswith("/status"):
        handle_status(chat_id)
    elif text.startswith("/admin"):
        handle_admin(chat_id, text)
    elif text.startswith("/orders"):
        handle_orders(chat_id)
    elif text.startswith("/confirm"):
        handle_confirm(chat_id, text)
    elif text.startswith("/help"):
        support = SUPPORT_CONTACT or "labuh2052@gmail.com"
        send(
            chat_id,
            "Commands:\n/start — menu\n/buy — buy Tradebot-constr\n/status — your latest order\n\n"
            f"Support: {html.escape(support)}\nTelegram: @Taro_quantum_deal_bot",
        )
    elif text.startswith("/"):
        send(chat_id, "Unknown command. Use /start.")
    else:
        order = active_order(chat_id)
        if order and order["status"] in ("new", "awaiting_tx", "pending", "failed"):
            handle_tx(chat_id, text.split()[0])
        else:
            send(chat_id, "Tap /buy to purchase, or /status to check your order.", start_keyboard(chat_id))


def handle_callback(callback: dict) -> None:
    callback_id = callback.get("id", "")
    data = callback.get("data") or ""
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    username = (callback.get("from") or {}).get("username") or ""
    if not chat_id:
        answer_callback(callback_id)
        return

    if data == "buy":
        answer_callback(callback_id)
        handle_buy(chat_id, username, "pro")
    elif data.startswith("lang:"):
        lang = data.split(":", 1)[1]
        set_lang(chat_id, lang)
        answer_callback(callback_id, f"Language: {lang.upper()}")
        handle_start(chat_id)
    elif data.startswith("tier:"):
        tier = data.split(":", 1)[1]
        answer_callback(callback_id, f"{tier_label(tier)} selected")
        handle_buy(chat_id, username, tier)
    elif data.startswith("tx:"):
        order_id = int(data.split(":", 1)[1])
        order = get_order(order_id)
        if not order or order["status"] == "paid":
            answer_callback(callback_id, "Order is not available")
            return
        update_order(order_id, status="awaiting_tx")
        answer_callback(callback_id)
        send(chat_id, f"Send the transaction hash for order #{order_id} (0x…).")
    elif data.startswith("cancel:"):
        order_id = int(data.split(":", 1)[1])
        order = get_order(order_id)
        if order and order["status"] != "paid":
            update_order(order_id, status="canceled")
            answer_callback(callback_id, "Canceled")
            send(chat_id, f"Order #{order_id} canceled.")
        else:
            answer_callback(callback_id)
    else:
        answer_callback(callback_id)


def check() -> None:
    me = tg("getMe")
    latest = hex_int(str(rpc("eth_blockNumber", [])))
    print(f"bot=@{me.get('username')} id={me.get('id')}")
    print(f"rpc_block={latest}")
    print(f"address={PAYMENT_ADDRESS} price={PRICE_USDT:g} USDT network={NETWORK}")
    print(f"ready={sales_ready()} zip={ZIP_PATH.exists()} url={bool(DOWNLOAD_URL)}")


def main() -> None:
    init_db()
    if "--check" in sys.argv:
        check()
        return
    print(f"sales bot started: @{tg('getMe').get('username')}", flush=True)
    print(f"sales_ready={sales_ready()} zip={ZIP_PATH} url={bool(DOWNLOAD_URL)}", flush=True)
    offset = 0
    while True:
        try:
            updates = tg(
                "getUpdates",
                {"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query"]},
            )
            for update in updates or []:
                offset = max(offset, int(update.get("update_id", 0)) + 1)
                try:
                    if "callback_query" in update:
                        handle_callback(update["callback_query"])
                    elif "message" in update:
                        handle_message(update["message"])
                except Exception as exc:  # noqa: BLE001
                    print(f"update error: {exc}", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"polling error: {exc}", flush=True)
            time.sleep(3)


if __name__ == "__main__":
    main()
