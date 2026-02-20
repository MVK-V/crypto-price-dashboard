from typing import Dict, Optional, Tuple
import asyncio
import time
import httpx





CRYPTO_URL = "https://api.coingecko.com/api/v3/simple/price"

price_cache: Dict[str, Tuple[float, dict]] = {}     # {'name' : (time, data)}
CACHE_DURATION = 60  # 60 seconds cache to respect rate limits
REQUEST_TIMEOUT = 10

last_request_time = 0
MIN_REQUEST_INTERVAL = 1.5
failed_requests = 0
MAX_FAILED_REQUESTS = 3


POPULAR_COINS = [
    {"id": "bitcoin", "name": "Bitcoin", "symbol": "BTC"},
    {"id": "binancecoin", "name": "BNB", "symbol": "BNB"},
    {"id": "litecoin", "name": "Litecoin", "symbol": "LTC"},
    {"id": "ethereum", "name": "Ethereum", "symbol": "ETH"},
    {"id": "dogecoin", "name": "Dogecoin", "symbol": "DOGE"},
    {"id": "ripple", "name": "XRP", "symbol": "XRP"},
    {"id": "cardano", "name": "Cardano", "symbol": "ADA"},
    {"id": "solana", "name": "Solana", "symbol": "SOL"},
    {"id": "polkadot", "name": "Polkadot", "symbol": "DOT"},
    {"id": "chainlink", "name": "Chainlink", "symbol": "LINK"},
]


def get_cached_price(coin_id):
# -- Она должна проверять, есть ли монета в твоем словаре кэша.
#-- Если есть — проверять, прошло меньше 60 секунд или больше?
# -- Возвращать данные, если они свежие, или None, если нужно идти в интернет.

    if coin_id in price_cache:
        cached_time, data = price_cache[coin_id]
        if time.time() - cached_time < CACHE_DURATION:
            return data
        else:
            None


async def enforce_rate_limit():
# -- Используй глобальную переменную для хранения времени последнего запроса.
# -- Вычисли разницу между «сейчас» и «прошлым разом».
# -- Если разница меньше 1.5 сек — заставь программу «поспать» (sleep) остаток времени.

    global last_request_time
    difference_time = time.time() - last_request_time

    if difference_time < MIN_REQUEST_INTERVAL:
        sleep_time = MIN_REQUEST_INTERVAL - difference_time
        await asyncio.sleep(sleep_time)    # «ставит на паузу» только эту задачу, позволяя другим частям программы работать.

    last_request_time = time.time()


async def fetch_with_retry(coin_id):
# -- Сначала проверь кэш (вызови функцию из Этапа 3).
# -- Если кэша нет — примени лимит частоты (Этап 4).
# -- Сделай асинхронный запрос через httpx.
# !--Важно: Оберни запрос в цикл for attempt in range(3),
#       чтобы в случае ошибки (таймаут или сбой интервала) программа подождала пару секунд и
#       попробовала снова.
# --Если ответ успешный — сохрани его в кэш и верни результат.
# --Если ответ 429 (Too Many Requests) — сделай длинную паузу.

    result = get_cached_price(coin_id)
    if result is None:
        await enforce_rate_limit()

