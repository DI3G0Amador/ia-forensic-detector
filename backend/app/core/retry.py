import asyncio
import logging
import random
from functools import wraps
from typing import Any, Callable

from httpx import HTTPStatusError, RequestError

logger = logging.getLogger(__name__)


def _is_retryable_status(status_code: int) -> bool:
    return status_code in {408, 409, 425, 429} or status_code >= 500


def with_retry(
    max_attempts: int = 3,
    base_wait: float = 0.5,
    max_wait: float = 5.0,
    jitter: bool = True,
    retryable_exceptions: tuple = (
        RequestError,
        HTTPStatusError,
        TimeoutError,
        ConnectionError,
    ),
) -> Callable:
    """
    Decorator que faz retentativas assíncronas com exponential backoff e jitter.
    Focado em resolver falhas transitórias em integrações externas (Asaas, PocketBase).
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            attempt = 1
            while True:
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as e:
                    if isinstance(e, HTTPStatusError) and not _is_retryable_status(
                        e.response.status_code
                    ):
                        raise

                    if attempt >= max_attempts:
                        logger.warning(
                            "[RETRY] Falha definitiva apos %s tentativas chamando %s: %s",
                            max_attempts,
                            func.__name__,
                            e,
                        )
                        raise

                    wait_time = min(max_wait, base_wait * (2 ** (attempt - 1)))
                    jitter_value = random.uniform(0, 0.1 * wait_time) if jitter else 0.0
                    sleep_time = wait_time + jitter_value

                    logger.info(
                        "[RETRY] Tentativa %s/%s de %s falhou. Nova tentativa em %.2fs.",
                        attempt,
                        max_attempts,
                        func.__name__,
                        sleep_time,
                    )
                    await asyncio.sleep(sleep_time)
                    attempt += 1
                except Exception:
                    raise

        return wrapper

    return decorator
