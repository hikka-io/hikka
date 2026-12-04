from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import OperationalError
from app.sync.email import send_emails
from app.models import EmailMessage
from types import SimpleNamespace
from unittest.mock import patch
from datetime import timedelta
from app.utils import utcnow
from app import constants


settings = SimpleNamespace(
    mailgun=SimpleNamespace(
        endpoint="https://mailgun.test/messages",
        email_from="Hikka <noreply@hikka.test>",
        token="test-token",
    )
)


class FakeResponse:
    def __init__(self, status):
        self.status = status

    async def text(self):
        return "Invalid address"

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


def mock_mailgun(statuses, posted):
    def post(self, url, **kwargs):
        content = next(
            content for content in statuses if content in kwargs["data"]["html"]
        )

        posted.append(content)
        return FakeResponse(statuses[content])

    return patch("aiohttp.ClientSession.post", new=post)


async def create_emails(test_session, user, contents):
    now = utcnow()

    emails = [
        EmailMessage(
            created=now - timedelta(minutes=len(contents) - index),
            type=constants.EMAIL_ACTIVATION,
            user_id=user.id,
            content=content,
        )
        for index, content in enumerate(contents)
    ]

    test_session.add_all(emails)
    await test_session.commit()

    return emails


async def test_send_emails(test_session, create_test_user):
    emails = await create_emails(
        test_session, create_test_user, ["ok-email", "bad-email", "down-email"]
    )

    statuses = {"ok-email": 200, "bad-email": 400, "down-email": 500}
    posted = []

    with (
        patch("app.sync.email.get_settings", return_value=settings),
        mock_mailgun(statuses, posted),
    ):
        await send_emails()

        # Rejected email isn't tried again while failed one is
        await send_emails()

    assert posted == ["ok-email", "bad-email", "down-email", "down-email"]

    for email in emails:
        await test_session.refresh(email)

    sent, rejected, failed = emails

    assert sent.sent is True
    assert rejected.sent is False
    assert rejected.error == "400: Invalid address"
    assert failed.sent is False
    assert failed.error is None


async def test_send_emails_failed_commit(test_session, create_test_user):
    await create_emails(
        test_session, create_test_user, ["first-email", "second-email"]
    )

    statuses = {"first-email": 200, "second-email": 200}
    posted = []

    async def broken_commit(self):
        raise OperationalError("COMMIT", None, Exception("Connection lost"))

    with (
        patch("app.sync.email.get_settings", return_value=settings),
        patch.object(AsyncSession, "commit", new=broken_commit),
        mock_mailgun(statuses, posted),
    ):
        await send_emails()

    # Batch stops instead of sending emails it can't mark as sent
    assert posted == ["first-email"]
