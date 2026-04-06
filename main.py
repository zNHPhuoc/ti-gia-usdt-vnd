import asyncio
import os
import requests
import logging
from telegram import Bot
from telegram.constants import ParseMode
from datetime import datetime
import pytz
import re
from dotenv import load_dotenv

load_dotenv()

# Hàm escape ký tự đặc biệt cho Markdown v2
def escape_markdown_v2(text):
    escape_chars = r'_*[]()~`>#+-=|{}.!'
    return re.sub(f'([{re.escape(escape_chars)}])', r'\\\1', text)

# Cấu hình Bot Telegram
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

# Binance P2P API
BINANCE_P2P_API = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

# Thiết lập logging
logging.basicConfig(level=logging.INFO)

def fetch_p2p_price(trade_type: str):
    """
    Lấy giá P2P USDT/VND từ Binance.
    trade_type = "BUY"  → giá mua USDT (người dùng mua USDT bằng VND)
    trade_type = "SELL" → giá bán USDT (người dùng bán USDT lấy VND)
    """
    payload = {
        "fiat": "VND",
        "page": 1,
        "rows": 1,
        "tradeType": trade_type,
        "asset": "USDT",
        "countries": [],
        "proMerchantAds": False,
        "shieldMerchantAds": False,
        "filterType": "all",
        "periods": [],
        "additionalKycVerifyFilter": 0,
        "publisherType": None,
        "payTypes": [],
        "classifies": ["mass", "profession"]
    }
    response = requests.post(BINANCE_P2P_API, json=payload, headers=HEADERS, timeout=10)
    response.raise_for_status()
    data = response.json()
    if data.get("data") and len(data["data"]) > 0:
        price = float(data["data"][0]["adv"]["price"])
        return int(price) if price == int(price) else price
    return None

async def get_exchange_rate():
    """Lấy tỷ giá USDT/VND từ Binance P2P"""
    try:
        # Chạy các request đồng thời trong thread pool để không block event loop
        loop = asyncio.get_running_loop()
        buy_rate, sell_rate = await asyncio.gather(
            loop.run_in_executor(None, fetch_p2p_price, "BUY"),
            loop.run_in_executor(None, fetch_p2p_price, "SELL"),
        )
        if buy_rate and sell_rate:
            print(f"[Binance P2P] Giá mua USDT: {buy_rate:,} VND | Giá bán USDT: {sell_rate:,} VND")
            return buy_rate, sell_rate
    except Exception as e:
        logging.error(f"Lỗi khi lấy tỷ giá Binance P2P: {e}")
    return None, None

async def send_telegram_message(message):
    """Gửi tin nhắn đến Telegram (async)"""
    try:
        bot = Bot(token=TELEGRAM_BOT_TOKEN)
        await bot.send_message(chat_id=CHAT_ID, text=message, parse_mode=ParseMode.MARKDOWN_V2)
    except Exception as e:
        logging.error(f"Lỗi khi gửi tin nhắn Telegram: {e}")

async def main():
    last_buy_rate = None
    last_sell_rate = None
    logging.info("Bot khởi động, đang theo dõi tỷ giá USDT/VND trên Binance P2P...")
    while True:
        buy_rate, sell_rate = await get_exchange_rate()
        if buy_rate and sell_rate and (last_buy_rate != buy_rate or last_sell_rate != sell_rate):
            # Lấy múi giờ UTC+7 (Asia/Ho_Chi_Minh)
            tz = pytz.timezone("Asia/Ho_Chi_Minh")
            current_time = datetime.now(tz).strftime("%d/%m/%Y %H:%M")

            # Escape dữ liệu để tránh lỗi Markdown v2
            buy_rate_text = escape_markdown_v2(f"{buy_rate:,} VND")
            sell_rate_text = escape_markdown_v2(f"{sell_rate:,} VND")
            time_text = escape_markdown_v2(current_time)

            # Hiển thị chiều thay đổi nếu có dữ liệu cũ
            buy_arrow = ""
            sell_arrow = ""
            if last_buy_rate is not None:
                buy_arrow = " 🔺" if buy_rate > last_buy_rate else " 🔻" if buy_rate < last_buy_rate else ""
                sell_arrow = " 🔺" if sell_rate > last_sell_rate else " 🔻" if sell_rate < last_sell_rate else ""

            message = (
                "💱 *Tỷ giá USDT/VND \\(Binance P2P\\):*\n"
                f"🕐 _Thời gian:_ `{time_text}`\n"
                f"🟢 _Giá mua:_ `{buy_rate_text}`{escape_markdown_v2(buy_arrow)}\n"
                f"🔴 _Giá bán:_ `{sell_rate_text}`{escape_markdown_v2(sell_arrow)}"
            )

            await send_telegram_message(message)
            last_buy_rate = buy_rate
            last_sell_rate = sell_rate

        await asyncio.sleep(60)  # Kiểm tra mỗi phút

if __name__ == "__main__":
    asyncio.run(main())
