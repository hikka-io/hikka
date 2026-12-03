from app.sync.pipeline.retry import retry_failures
from app.sync.reviews import update_review_score
from app.sync.pipeline.actions import actions
from app.database import sessionmanager
from app.models import SyncFailure, Log
from app.utils import get_settings
from sqlalchemy import select
import asyncio

from app.sync.history.generate import (
    generate_favourite_delete,
    generate_watch_delete,
    generate_read_delete,
    generate_favourite,
    generate_watch,
    generate_read,
)

skip_actions = [
    generate_favourite_delete,
    generate_watch_delete,
    generate_read_delete,
    generate_favourite,
    generate_watch,
    generate_read,
    update_review_score,
]


async def retry_pipeline_failures():
    settings = get_settings()

    sessionmanager.init(settings.database.endpoint)

    action_funcs = {func for funcs in actions.values() for func in funcs}
    action_funcs -= set(skip_actions)

    async with sessionmanager.session() as session:
        await retry_failures(session, list(action_funcs))

        # Failures left here need a manual look
        result = await session.execute(
            select(SyncFailure, Log.log_type, Log.created)
            .join(Log, Log.id == SyncFailure.log_id)
            .order_by(Log.created, Log.id)
        )

        for failure, log_type, created in result:
            print(
                f"{failure.action} for {log_type} log {failure.log_id} "
                f"from {created}: {failure.error}"
            )

    await sessionmanager.close()


if __name__ == "__main__":
    asyncio.run(retry_pipeline_failures())
