import random
from typing import Set, Tuple
from dataclasses import field

DEFAULT_RETRY_STATUS_CODES: Set[int] = {429, 500, 502, 503, 504}


class RetryConfig:
    """
    Configuration for exponential backoff and retry behavior.

    Attributes:
        max_retries: Maximum number of allowed retry attempts.
        base_delay_ms: Initial delay before the first retry.
        max_delay_ms: Upper bound for any single delay.
        min_request_interval: Safety cooldown between successful requests.
        cache_duration: TTL (Time To Live) for cached price data in seconds.
        jitter: If True, adds randomness to delays to prevent 'thundering herd' issues.
    """

    max_retries: int = 3
    base_delay_ms: float = 100.0
    max_delay_ms: float = 30000.0
    min_request_interval: float = 5
    cache_duration : int = 60
    exponential_base: float = 2.0
    jitter: bool = True

    retry_on_status_codes: Set[int] = field(
        default_factory=lambda: DEFAULT_RETRY_STATUS_CODES.copy()
    )

    # Network exceptions that are safe to retry
    retry_on_exception_names: Tuple[str, ...] = (
        "TimeoutException",
        "ConnectError",
        "ReadTimeout",
        "ConnectTimeout",
        "RemoteProtocolError",
        "PoolTimeout",
    )



    def should_retry_status(self, status_code: int) -> bool:
        """Determines if the HTTP status code warrants a retry."""

        return status_code in self.retry_on_status_codes    # True if error in retry_on_exception_names

    def should_retry_exception(self, exc: Exception) -> bool:
        """Determines if the raised exception is transient and retryable."""

        exc_name = type(exc).__name__  # получение только имени ошибки
        return exc_name in self.retry_on_exception_names  # True if error in {429, 500, 502, 503, 504}


def calculate_backoff_delay(attempt: int, config: RetryConfig) -> float:
    """
    Calculates the wait time before a retry using exponential backoff.

    Formula:
        delay = min(base_delay * (base^attempt), max_delay)

    If jitter is enabled, the delay is randomized (multiplied by 0.5-1.0)
    to desynchronize multiple clients hitting the server simultaneously.
    """

    delay_ms = min(
        config.base_delay_ms * (config.exponential_base ** attempt),
        config.max_delay_ms,
    )

    if config.jitter:
        jitter_factor = 0.5 + (random.random() * 0.5)
        delay_ms *= jitter_factor

    return delay_ms / 1000.0  # Convert to seconds