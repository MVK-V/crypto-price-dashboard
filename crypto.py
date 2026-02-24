# TODO: замена print на logging
# TODO: main - что можно изменить? нужно ли обрабатывать другие ошибки внутри ?
# TODO: внедрить calculate_backoff_delay в обработку ошибок
# 24.02 -- внедрили всю логику в класс CryptoService
# 24.02 (2. part) -- внедрение calculate_backoff_delay для обработки ошибок (время обработки и обрабатываемые ошибки)

from typing import Dict, Tuple, Set
import asyncio
import time
import httpx
from pydantic import BaseModel  # Импортируем базу для создания моделей
import config
from dotenv import load_dotenv
import os
from calculate_backoff_delay__ import RetryConfig, calculate_backoff_delay


load_dotenv()   # Загружаем переменные из файла .env в систему
DEFAULT_RETRY_STATUS_CODES: Set[int] = {429, 500, 502, 503, 504}



class CryptoData(BaseModel):
    usd: float
    usd_market_cap: float
    usd_24h_change: float

class CoinNotFoundError(Exception):
    """Выбрасывается, когда API возвращает пустой результат для конкретного ID."""
    def __init__(self, coin_id: str):
        self.coin_id = coin_id
        super().__init__(f"{coin_id} - was not found.")


class CryptoService:
    def __init__(self):

        self.api_url = os.getenv("CRYPTO_URL")
        self.cache_duration = config.CACHE_DURATION
        self.request_timeout = config.REQUEST_TIMEOUT
        self.min_request_interval = config.MIN_REQUEST_INTERVAL
        self.max_retries = config.MAX_RETRIES
        self.config = RetryConfig()

        self._price_cache : Dict[str, Tuple[float, CryptoData]] = {}    # {'name' : (time, data(CryptoData))}
        self._last_request_time = 0.0
        self.last_exception = None  # in self.fetch_with_retry


    def _get_cached_price(self, coin_id):
        '''-> есть ли монета в твоем словаре кэша?
        ->Если есть — проверять, прошло меньше 60 секунд или больше?
        ->Возвращать данные, если они свежие, или None, если нужно идти в интернет.
        '''

        if coin_id in self._price_cache:
            cached_time, data = self._price_cache[coin_id]
            if time.time() - cached_time < self.cache_duration:
                return data

            return None



    async def enforce_rate_limit(self):
        '''интервал между запросами - вычисление 1.5 сек '''

        difference_time = time.time() - self._last_request_time

        if difference_time < self.min_request_interval:
            sleep_time = self.min_request_interval - difference_time
            await asyncio.sleep(sleep_time)    # «ставит на паузу» только эту задачу, позволяя другим частям программы работать.

        self._last_request_time = time.time()



    async def get_data_from_url(self, client: httpx.AsyncClient, coin_id : str, include_extended : bool = True):
        ''' попытка запроса API с возваращением статуса запроса и  конвертированием ответа в
        класс CryptoData'''
        params = {
            "ids": coin_id,
            "vs_currencies": "usd",
            "include_market_cap": "true" if include_extended else "false",
            "include_24hr_change": "true" if include_extended else "false"
        }

        await self.enforce_rate_limit()  # проверка на частоту запросов (1.5 сек ожидания)
        response = await client.get(self.api_url, params=params, timeout=self.request_timeout)
        response.raise_for_status()         # Без этого HTTPStatusError не сработает

        raw_data = response.json()

        if not raw_data or coin_id not in raw_data:     # if this coin not exist
            raise CoinNotFoundError(coin_id)


        coin_info = raw_data.get(coin_id)   # извлечение словаря из словаря

        return CryptoData(**coin_info) if coin_info else None





    async def fetch_with_retry(self, client, coin_id):

        config = self.config
        result = self._get_cached_price(coin_id)
        if result:
            return result

        for attempt in range(config.max_retries):  # 3 attempts

            try:
                result = await self.get_data_from_url(client, coin_id)
                if result is not None:
                    self._price_cache[coin_id] = (time.time(), result)    # КЛАДЕМ СВЕЖИЙ РЕЗУЛЬТАТ В КЭШ ПЕРЕД ВОЗВРАТОМ
                    return result

            except httpx.HTTPStatusError as e:

                if config.should_retry_status(e.response.status_code): # if error in {429, 500 usw}
                    self.last_exception = e
                    print(f"error: {e}")
                    delay = calculate_backoff_delay(attempt, config)
                    await asyncio.sleep(delay)

                else:
                    raise  # Ошибка фатальная (например, 401 или 404)

            except httpx.RequestError as e:
                if config.should_retry_exception(e):  # if error ConnectError usw
                    self.last_exception = e
                    print(f"error: {e}")
                    delay = calculate_backoff_delay(attempt, config)
                    await asyncio.sleep(delay)


        if self.last_exception: # if all attempts were used
            raise self.last_exception

        raise ValueError(f'not awaited error')  # special conditions deseat instead of None



    async def get_crypto_price(self, client, coin_id):
    # получение результата
        if coin_id is not None:
            coin_id = coin_id.lower().strip()
            result = await self.fetch_with_retry(client, coin_id)
            return result



async def main():

    user1 = CryptoService()

    async with httpx.AsyncClient() as client:

        data_list = ['bitcoin', 'unn', 'dogecoin']

        for coin in data_list:

            try:
                result = await user1.get_crypto_price(client, coin)
                print(f"{coin}: {result}")

            except CoinNotFoundError as e:
                print(f"CoinNotFoundError: {e}")

if __name__ == "__main__":
    asyncio.run(main())


