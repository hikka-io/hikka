from sqlalchemy.exc import DBAPIError, TimeoutError as PoolTimeoutError
from app.aggregator.utils import send_crash_notification


def is_temporary_error(error: Exception) -> bool:
    # Connection, DNS and timeout errors are all OSError
    if isinstance(error, OSError):
        return True

    # No free connection in the pool for now
    if isinstance(error, PoolTimeoutError):
        return True

    if isinstance(error, DBAPIError):
        if error.connection_invalidated:
            return True

        # Deadlock, serialization failure, too many connections
        # and server starting or stopping go away on their own
        return getattr(error.orig, "sqlstate", None) in [
            "40P01",
            "40001",
            "53300",
            "57P03",
        ]

    return False


async def send_failure_alert(name: str, target: str, error: Exception):
    # Errors can be long and Telegram messages have size limit
    await send_crash_notification(
        f"Sync pipeline: {name} failed for {target}\n{repr(error)[:1000]}"
    )
