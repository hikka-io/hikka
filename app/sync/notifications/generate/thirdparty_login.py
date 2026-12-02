from app.models.system.notification import Notification
from sqlalchemy.ext.asyncio import AsyncSession
from app.sync.notifications import service
from app.client.service import get_client
from app.models import Log
from app import constants


async def generate_thirdparty_login(session: AsyncSession, log: Log):
    notification_type = constants.NOTIFICATION_THIRDPARTY_LOGIN

    # Do nothing if client was deleted
    if not (client := await get_client(session, log.target_id)):
        return

    # Do not create notification if we already did that
    if await service.get_notification(
        session, log.user_id, log.id, notification_type
    ):
        return

    notification = Notification(
        **{
            "notification_type": notification_type,
            "log_id": log.id,
            "seen": False,
            "user_id": log.user_id,
            "created": log.created,
            "updated": log.created,
            "data": {
                "client": {
                    "name": client.name,
                    "description": client.description,
                    "reference": client.reference,
                },
                "scope": log.data["scope"],
            },
        }
    )

    session.add(notification)
