from app.models import Notification, Digest, User
from app.utils import get_settings, utcnow
from app.database import sessionmanager
from sqlalchemy import select
from app import constants
import asyncio


async def send_summary_notification():
    settings = get_settings()

    sessionmanager.init(settings.database.endpoint)

    async with sessionmanager.session() as session:
        digest_name = "year-summary-2026"
        update_name = "year_summary_2026"
        title = "Підсумки вашого 2026 на Hikka"
        description = "Дізнайтесь, як пройшов ваш 2026 на Hikka, та поділіться ним з іншими користувачами!"
        link = "https://hikka.io/recap/2026"

        notification_type = constants.NOTIFICATION_HIKKA_UPDATE
        now = utcnow()

        # Users who already have this notification won't get it again
        notified = await session.scalars(
            select(Notification.user_id).filter(
                Notification.notification_type == notification_type,
                Notification.data["update_name"].astext == update_name,
            )
        )

        notified_ids = set(notified)

        users = await session.execute(
            select(User.id, User.ignored_notifications)
            .join(Digest, Digest.user_id == User.id)
            .filter(
                Digest.name == digest_name,
                User.role != constants.ROLE_DELETED,
                User.banned == False,  # noqa: E712
            )
        )

        notifications = [
            Notification(
                notification_type=notification_type,
                user_id=user.id,
                created=now,
                updated=now,
                seen=False,
                data={
                    "update_name": update_name,
                    "description": description,
                    "title": title,
                    "link": link,
                },
            )
            for user in users
            if user.id not in notified_ids
            and notification_type not in user.ignored_notifications
        ]

        session.add_all(notifications)
        await session.commit()

        print(f"Sent {len(notifications)} notifications")

    await sessionmanager.close()


if __name__ == "__main__":
    asyncio.run(send_summary_notification())
