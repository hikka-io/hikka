from app.aggregator.utils import send_telegram_notification
from sqlalchemy.exc import DBAPIError


def is_temporary_error(error: Exception) -> bool:
    # Connection, DNS and timeout errors are all OSError
    if isinstance(error, OSError):
        return True

    if isinstance(error, DBAPIError):
        if error.connection_invalidated:
            return True

        # Deadlock and serialization failure go away on their own
        return getattr(error.orig, "sqlstate", None) in ["40P01", "40001"]

    return False


async def send_failure_alert(name: str, target: str, error: Exception):
    # Errors can be long and Telegram messages have size limit
    await send_telegram_notification(
        f"Sync pipeline: {name} failed for {target}\n{repr(error)[:1000]}"
    )
