from app.sync.pipeline.runner import process_log
from app.sync.export import queue_export
from sqlalchemy import select, and_, or_
from app.database import sessionmanager
from app.utils import get_settings
from datetime import datetime
from app.models import Log
from app import constants
import asyncio


# Pipeline only handles logs created after an action joins the map
# This runs chosen actions for older logs between since and until
# Set until to when the new action went live so no log is handled twice
backfill_actions = {
    constants.LOG_WATCH_CREATE: [queue_export],
}

since = datetime(2026, 1, 1)
until = datetime(2026, 12, 1)


async def backfill_pipeline():
    settings = get_settings()

    sessionmanager.init(settings.database.endpoint)

    async with sessionmanager.session() as session:
        last_created, last_id = None, None
        processed = 0

        while True:
            query = select(Log).filter(
                Log.log_type.in_(list(backfill_actions)),
                Log.created >= since,
                Log.created < until,
            )

            if last_id:
                query = query.filter(
                    or_(
                        Log.created > last_created,
                        and_(
                            Log.created == last_created,
                            Log.id > last_id,
                        ),
                    )
                )

            logs = await session.scalars(
                query.order_by(Log.created, Log.id).limit(100)
            )

            logs = logs.all()

            if len(logs) == 0:
                break

            for log in logs:
                last_created, last_id = log.created, log.id

                # Failed actions are saved to service_sync_failures
                new_failures = await process_log(session, backfill_actions, log)

                await session.commit()
                processed += 1

                for action, error in new_failures:
                    print(f"{action} failed for log {last_id}: {error!r}")

            print(f"Backfilled {processed} logs")

    await sessionmanager.close()


if __name__ == "__main__":
    asyncio.run(backfill_pipeline())
