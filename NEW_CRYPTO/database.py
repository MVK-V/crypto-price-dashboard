"""класс DatabaseManager :
__init__    ->  создание места хранения
init_db     ->  создание таблицы HOT/COLD - структура
update_hot_price    ->  обновление или добавление цены в HOT
add_history_point   ->  добавление данных в COLD

"""

import aiosqlite
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class DatabaseManager:
    def __init__(self, db_path: str = "crypto_data.db"):
        self.db_path = db_path


    async def init_db(self):
        """Создает файл БД и таблицы, если их еще нет."""

        async with aiosqlite.connect(self.db_path) as db:

            # Таблица HOT / создание структуры
            await db.execute("""
                CREATE TABLE IF NOT EXISTS hot_prices (
                    coin_id TEXT,
                    source TEXT, -- 'coingecko' или 'binance'
                    price REAL NOT NULL,
                    last_updated DATETIME NOT NULL,
                    PRIMARY KEY (coin_id, source)
                ) 
            """)     # <<<  bitcoin	  coingecko	   64250.5	  2026-02-25 14:00


            # Таблица COLD / создание структуры
            await db.execute("""
                CREATE TABLE IF NOT EXISTS cold_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    coin_id TEXT NOT NULL,
                    source TEXT NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume REAL NOT NULL,
                    timestamp DATETIME NOT NULL
                )
            """)    # <<<   1	bitcoin	  coingecko	   64250.5	  2026-02-25 14:00:00
            await db.commit()   # сохранение записей на диске (подтверждение операции)




    async def update_hot_price(self, coin_id: str, source: str, price: float):
        """Обновляет или вставляет текущую цену (UPSERT)."""

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO hot_prices (coin_id, source, price, last_updated)
                VALUES (?, ?, ?)
                ON CONFLICT(coin_id, source) DO UPDATE SET
                    price = excluded.price,
                    last_updated = excluded.last_updated
            """, (coin_id, source, price, now))     # если coin_id уже есть - данные для него обновляются на актуальные
            await db.commit()



    async def add_ohlcv_point(self, coin_id: str, source: str, ohlcv: dict):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO cold_history (coin_id, source, open, high, low, close, volume, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                coin_id,
                source,
                ohlcv['open'],
                ohlcv['high'],
                ohlcv['low'],
                ohlcv['close'],
                ohlcv['volume'],
                now
            ))
            await db.commit()