from typing import Dict, Tuple, Set
import asyncio
import time
import httpx
from pydantic import BaseModel
import config
from dotenv import load_dotenv
import os
from calculate_backoff_delay__ import RetryConfig, calculate_backoff_delay


load_dotenv()
CRYPTO_URL = os.getenv(
    "CRYPTO_URL",
    "https://api.coingecko.com/api/v3/simple/price"
)
DEFAULT_RETRY_STATUS_CODES: Set[int] = {429, 500, 502, 503, 504}


class CryptoData(BaseModel):
    usd: float
    usd_market_cap: float
    usd_24h_change: float


class CoinNotFoundError(Exception):
    """
    create own error
    ->  if result wasn't found
    """
    def __init__(self, coin_id: str):
        self.coin_id = coin_id
        super().__init__(f"{coin_id} - was not found.")


class CryptoService:
    """
        Service for interacting with cryptocurrency APIs.

        Handles rate limiting, response caching, and provides a retry mechanism
        for robust data fetching.
        """
    def __init__(self):

        self.api_url = CRYPTO_URL

        self.min_request_interval = RetryConfig.min_request_interval
        self.cache_duration = RetryConfig.cache_duration
        self.config_ = RetryConfig()

        self.popular_coins = config.POPULAR_COINS

        self.semaphore = asyncio.Semaphore(3)

        self._price_cache : Dict[str, Tuple[float, CryptoData]] = {}    # {name : (time, data(CryptoData))}
        self._last_request_time = 0.0
        self.last_exception = None
        self.buffer = {}


    def _get_cached_price(self, coin_id):
        """
        checking the relevance of data
        if the data was received more than 60 seconds ago  ->  result None
        """

        coin_id = coin_id.lower().strip()

        if coin_id in self._price_cache:
            cached_time, data = self._price_cache[coin_id]
            if time.time() - cached_time < self.cache_duration:
                return data

            return None


    def get_popular_coins(self):
        """
        receiving most popular coins
        """

        for coin in self.popular_coins:
            print(coin['id'])


    async def enforce_rate_limit(self):
        """
        control between requests to avoid bans (must be 1.5 seconds)
        """

        difference_time = time.time() - self._last_request_time

        if difference_time < self.min_request_interval:
            sleep_time = self.min_request_interval - difference_time
            await asyncio.sleep(sleep_time)    # «ставит на паузу» только эту задачу, позволяя другим частям программы работать.

        self._last_request_time = time.time()



    async def get_data_from_url(self, client: httpx.AsyncClient, coin_id : str, include_extended : bool = True):
        """
        Performs a direct asynchronous GET request to the crypto API.

        Args:
            client: The shared HTTPX async client instance.
            coin_id: Unique identifier for the coin (e.g., 'bitcoin').
            include_extended: Whether to include market cap and 24h change.

        Returns:
            CryptoData: Validated Pydantic model containing market information.

        Raises:
            CoinNotFoundError: If the API returns no data for the given coin_id.
            httpx.HTTPStatusError: If the API returns an error status code.
        """
        coin_id = coin_id.lower().strip()

        params = {
            "ids": coin_id,
            "vs_currencies": "usd",
            "include_market_cap": "true" if include_extended else "false",
            "include_24hr_change": "true" if include_extended else "false"
        }

        await self.enforce_rate_limit()
        response = await client.get(self.api_url, params=params, timeout=self.min_request_interval)
        response.raise_for_status()

        raw_data = response.json()

        if not raw_data or coin_id not in raw_data: # if this coin not exist
            raise CoinNotFoundError(coin_id)


        coin_info = raw_data.get(coin_id)

        return CryptoData(**coin_info) if coin_info else None





    async def fetch_with_retry(self, client, coin_id):
        """
                High-level orchestration for fetching cryptocurrency data with multi-layer reliability.

                This method implements the following logic flow:
                1. Cache Check: Attempts to retrieve data from the local memory cache
                   to avoid unnecessary network latency and API costs.
                2. Concurrency Control: Uses an asyncio.Semaphore to limit the number
                   of simultaneous outgoing requests.
                3. Resilience (Retries): If the cache is empty/expired, it initiates
                   up to 3 network attempts.
                4. Intelligent Backoff: If a 429 (Rate Limit) or 5xx (Server Error) occurs,
                   it calculates an exponential delay before the next attempt.
                5. Data Integrity: On success, updates the local cache with a fresh
                   timestamp before returning.

                Args:
                    client (httpx.AsyncClient): The shared asynchronous HTTP client.
                    coin_id (str): The unique identifier of the coin to fetch.

                Returns:
                    CryptoData: A validated object containing current market metrics.

                Raises:
                    CoinNotFoundError: If the coin does not exist in the provider's database.
                    httpx.HTTPStatusError: If all retry attempts fail due to persistent API errors.
                    Exception: For any other unhandled runtime issues.
                """

        coin_id = coin_id.lower().strip()

        retry_config = self.config_
        result = self._get_cached_price(coin_id)
        if result:
            return result

        async with self.semaphore:

            for attempt in range(retry_config.max_retries):  # 3 attempts

                try:
                    result = await self.get_data_from_url(client, coin_id)
                    if result is not None:
                        self._price_cache[coin_id] = (time.time(), result)
                        return result
                    else:
                        raise CoinNotFoundError(coin_id)

                except httpx.HTTPStatusError as e:

                    if retry_config.should_retry_status(e.response.status_code):
                        self.last_exception = e
                        print(f"error: {e}")
                        delay = calculate_backoff_delay(attempt, retry_config)
                        await asyncio.sleep(delay)

                    else:
                        raise

                except httpx.RequestError as e:
                    if retry_config.should_retry_exception(e):
                        self.last_exception = e
                        print(f"error: {e}")
                        delay = calculate_backoff_delay(attempt, retry_config)
                        await asyncio.sleep(delay)


            if self.last_exception: # if all attempts were used
                raise self.last_exception

            raise ValueError(f'not awaited error')  # special conditions deseat instead of None



    async def get_crypto_price(self, client, coin_id):
        """
        receiving of crypto price
        """
        coin_id = coin_id.lower().strip()

        result = await self.fetch_with_retry(client, coin_id)
        return result



