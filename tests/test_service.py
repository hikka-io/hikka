from app.database import sessionmanager
from sqlalchemy import select, func
from app.service import create_log
from app.models import Log
from app import constants


async def count_saved_logs():
    async with sessionmanager.session() as session:
        return await session.scalar(select(func.count(Log.id)))


async def test_create_log_commit(test_session, create_test_user):
    logs_count = await count_saved_logs()

    # Log is saved only together with the caller's commit
    await create_log(test_session, constants.LOG_LOGIN, create_test_user)
    assert await count_saved_logs() == logs_count

    await test_session.commit()
    assert await count_saved_logs() == logs_count + 1
