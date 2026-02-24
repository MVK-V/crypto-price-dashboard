import random
from typing import TYPE_CHECKING, Callable, Set, Tuple, Type
from dataclasses import dataclass, field

DEFAULT_RETRY_STATUS_CODES: Set[int] = {429, 500, 502, 503, 504}


class RetryConfig:
    """Configuration for retry behavior with exponential backoff.
    Example:
        >>> config = RetryConfig(max_retries=5, base_delay_ms=200)
    """

    max_retries: int = 3  # max attempts
    base_delay_ms: float = 100.0  # Начальная задержка в миллисекундах
    max_delay_ms: float = 30000.0  # max delay (задержка)
    exponential_base: float = 2.0  # = 2 ** attempt1,  2 ** attempt2, 2 ** attempt3
    jitter: bool = True  # добавление случайных колебаний к задержкам

    retry_on_status_codes: Set[int] = field(
        default_factory=lambda: DEFAULT_RETRY_STATUS_CODES.copy()
    )
    ''' field - обёртка программы 
        default_factory - указывает, что значение нужно генерировать заново для каждого объекта.
        lambda - вызов действия после : 
        DEFAULT_RETRY_STATUS_CODES.copy() - создание копии для именно этого проекта

        retry_on_status_codes - создает собственную (независимую от оригинала) копию 
        создание происходит только после вызова класса
        '''

    retry_on_exception_names: Tuple[str, ...] = (
        "TimeoutException",  # Базовый класс для всех таймаутов
        "ConnectError",  # Не удалось установить соединение (мигнул интернет)
        "ReadTimeout",  # Сервер принял запрос, но слишком долго «думает» над ответом
        "ConnectTimeout",  # Сервер не ответил на попытку соединения вовремя
        "RemoteProtocolError",  # Проблемы с HTTP-протоколом (бывает при разрыве сессии)
        "PoolTimeout",  # Если все соединения в пуле заняты (важно для большой нагрузки)
    )  # Exception types are defined as strings to avoid import issues

    # Actual types are resolved at runtime / Фактические типы ошибок определяются во время выполнения

    def should_retry_status(self, status_code: int) -> bool:
        """проверка на ошибку (ОТВЕТ НАМ)
        ->  Это происходит, когда связь УСТАНОВЛЕНА, сервер тебя услышал и прислал официальный ответ."""
        return status_code in self.retry_on_status_codes    # True if error in retry_on_exception_names

    def should_retry_exception(self, exc: Exception) -> bool:
        """проверка на ошибку: (НАШ ЗАПРОС) (для этого смотрим наш список ошибок)
        -> Это происходит ДО того, как сервер вообще узнал о твоем существовании."""
        exc_name = type(exc).__name__  # получение только имени ошибки
        return exc_name in self.retry_on_exception_names  # True if error in {429, 500, 502, 503, 504}


def calculate_backoff_delay(attempt: int, config: RetryConfig) -> float:
    """Calculate delay with exponential backoff and optional jitter.

    The delay follows the formula:
        delay = min(base_delay * (exponential_base ^ attempt), max_delay)

    With jitter enabled, the final delay is multiplied by a random
    factor between 0.5 and 1.0 to prevent thundering herd effects.  / при сбое сервера 1000 ожидающих одновременных  запросов не сломают его еще раз


    Example:
        >>> config = RetryConfig(base_delay_ms=100, exponential_base=2)
        >>> calculate_backoff_delay(0, config)  # ~0.1s
        >>> calculate_backoff_delay(1, config)  # ~0.2s
        >>> calculate_backoff_delay(2, config)  # ~0.4s
    """

    ''' delay_ms - установка паузы +  config.jitter - добавление паузы к delay_ms 
    возвращает время ожидания'''

    delay_ms = min(  # выбрать минимум между логикой 2**0, 2**1, 2**2 - возрастающая пауза  и  максимумом ожидания
        config.base_delay_ms * (config.exponential_base ** attempt),
        config.max_delay_ms,
    )

    if config.jitter:  # к примеру: 210 мск, 395 мск, 180 мск
        # Add jitter: multiply by random factor between 0.5 and 1.0
        # This helps prevent synchronized retry storms
        jitter_factor = 0.5 + (random.random() * 0.5)
        delay_ms *= jitter_factor

    return delay_ms / 1000.0  # Convert to seconds