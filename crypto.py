from typing import Dict, Optional, Tuple
import asyncio
import time
import httpx
from pydantic import BaseModel  # Импортируем базу для создания моделей

class CryptoData(BaseModel):
    usd: float
    usd_market_cap: float
    usd_24h_change: float

CRYPTO_URL = "https://api.coingecko.com/api/v3/simple/price"

price_cache: Dict[str, Tuple[float, CryptoData]] = {}     # {'name' : (time, data(CryptoData))}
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
# -- есть ли монета в твоем словаре кэша
#  ->  Если есть — проверять, прошло меньше 60 секунд или больше?
#  ->  Возвращать данные, если они свежие, или None, если нужно идти в интернет.

    if coin_id in price_cache:
        cached_time, data = price_cache[coin_id]
        if time.time() - cached_time < CACHE_DURATION:
            return data
        else:
            return None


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



async def get_data_from_url(client: httpx.AsyncClient, coin_id : str, include_extended : bool = True):
    params = {
        "ids": coin_id,
        "vs_currencies": "usd",
        "include_market_cap": "true" if include_extended else "false",
        "include_24hr_change": "true" if include_extended else "false"
    }

    await enforce_rate_limit()  # проверка еа частоту запросов (1.5 сек ожидания)
    response = await client.get(CRYPTO_URL, params=params, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()         # Важно! Без этого HTTPStatusError не сработает

    raw_data = response.json()


    coin_info = raw_data.get(coin_id)   # извлечение словаря из словаря

    return CryptoData(**coin_info) if coin_info else None





async def fetch_with_retry(client, coin_id):

    result = get_cached_price(coin_id)
    if result:
        return result

    for attempt in range(MAX_FAILED_REQUESTS):  # 3 attempts
        try:
            result = await get_data_from_url(client, coin_id)
            if result is not None:
                price_cache[coin_id] = (time.time(), result)    # КЛАДЕМ СВЕЖИЙ РЕЗУЛЬТАТ В КЭШ ПЕРЕД ВОЗВРАТОМ
                return result

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                print(f'error: {e}')
                await asyncio.sleep(2 ** attempt)

        except Exception as e:
            print(f'error: {e}')
            await asyncio.sleep(2 ** attempt)




async def get_crypto_price(client, coin_id):
# --Она должна очищать входную строку (убирать пробелы, приводить к нижнему регистру).
# --Проверять, не пустой ли coin_id.
# --Вызывать fetch_with_retry и возвращать красивый словарь с ценой.

    if coin_id is not None:
        coin_id = coin_id.lower().strip()
        result = await fetch_with_retry(client, coin_id)
        return result



async def main():

    async with httpx.AsyncClient() as client:
        request1 = await get_crypto_price(client, "bitcoin")
        request2 = await get_crypto_price(client, "unn")

        print(request1)
        print(request2)

if __name__ == "__main__":
    asyncio.run(main())