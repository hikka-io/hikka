from app.common.auth.service import normalize_email
from app.utils import hash_token, new_token, utcnow
from sqlalchemy.ext.asyncio import AsyncSession
from app.sync.pipeline.actions import actions
from app.sync.pipeline import process_logs
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.inspection import inspect
from datetime import datetime, timedelta
from sqlalchemy import select, delete
from app import constants
import aiofiles
import json

from app.models import (
    CommentContainer,
    SystemTimestamp,
    SyncFailure,
    AnimeWatch,
    AuthToken,
    UserOAuth,
    Client,
    Digest,
    User,
)


async def load_json(path):
    async with aiofiles.open(path, mode="r") as file:
        contents = await file.read()
        return json.loads(contents)


async def create_user(
    test_session,
    activated=True,
    username="testuser",
    email="user@mail.com",
    role=constants.ROLE_USER,
):
    now = utcnow()

    if not (
        user := await test_session.scalar(
            select(User).filter(User.username == username)
        )
    ):
        user = User(
            **{
                # Hash for "password"
                "password_hash": "$2b$12$ToufGsZOS/P0SfV.KzJCku/87/7q99Ls6HUZuL0/s2wiXqNJBEoRi",
                "activation_expire": utcnow() + timedelta(hours=3),
                "activation_token": new_token(),
                "email_confirmed": activated,
                "username": username,
                "last_active": now,
                "created": now,
                "email_normalized": normalize_email(email),
                "email": email,
                "role": role,
                "login": now,
            }
        )

        test_session.add(user)
        await test_session.commit()

    return user


async def create_oauth(test_session, user_id):
    now = utcnow()

    oauth = UserOAuth(
        **{
            "oauth_id": "test-id",
            "provider": "google",
            "user_id": user_id,
            "last_used": now,
            "created": now,
        }
    )

    test_session.add(oauth)
    await test_session.commit()

    return oauth


async def create_token(
    test_session,
    email,
    token_secret,
    client: Client = None,
    scope: list = [],
):
    now = utcnow()

    user = await test_session.scalar(select(User).filter(User.email == email))

    token = AuthToken(
        **{
            "expiration": now + timedelta(minutes=30),
            "secret": hash_token(token_secret),
            "created": now,
            "user": user,
            "client": client,
            "scope": scope,
        }
    )

    test_session.add(token)
    await test_session.commit()

    return token


async def create_client(
    session: AsyncSession,
    user: User,
    secret: str,
    name: str = "TestClient",
    description: str = "Test client",
    endpoint: str = "hikka://auth/",
    verified: bool = False,
):
    now = utcnow()
    client = Client(
        **{
            "secret": secret,
            "name": name,
            "description": description,
            "endpoint": endpoint,
            "verified": verified,
            "user": user,
            "created": now,
            "updated": now,
        }
    )

    session.add(client)
    await session.commit()

    return client


def model_to_dict(model: DeclarativeBase) -> dict:
    return {
        col.key: getattr(model, col.key)
        for col in inspect(model).mapper.column_attrs
    }


async def reset_system_timestamp(session: AsyncSession, name: str):
    # Sync job goes through all of its logs again on next run
    await session.execute(
        delete(SystemTimestamp).filter(SystemTimestamp.name == name)
    )

    await session.commit()


async def run_pipeline(session: AsyncSession) -> int:
    # Real pipeline starts after latest log while tests need all of them
    if not await session.scalar(
        select(SystemTimestamp).filter(SystemTimestamp.name == "pipeline")
    ):
        session.add(
            SystemTimestamp(name="pipeline", timestamp=datetime(2000, 1, 1))
        )

        await session.commit()

    processed = await process_logs(session, actions, lag=timedelta(0))

    # Pipeline sets failed actions aside and tests would miss them
    failures = await session.scalars(select(SyncFailure))
    errors = [(failure.action, failure.error) for failure in failures]
    assert errors == [], errors

    return processed


# History row as pipeline writes it, delete rows carry no data
def history_entry(model, user, target, created, before=None, after=None):
    data = {} if after is None else {"before": before or {}, "after": after}

    return model(
        user_id=user.id,
        target_id=target.id,
        created=created,
        updated=created,
        used_logs=[],
        data=data,
    )


def watch(user, anime, status, score=0):
    now = utcnow()

    return AnimeWatch(
        user_id=user.id,
        anime_id=anime.id,
        status=status,
        score=score,
        created=now,
        updated=now,
    )


def read(model, user, content, status, score=0):
    now = utcnow()

    return model(
        user_id=user.id,
        content_id=content.id,
        status=status,
        score=score,
        created=now,
        updated=now,
    )


def year_summary_digest(user, year=2026, private=False):
    now = utcnow()

    return Digest(
        name=f"year-summary-{year}",
        user_id=user.id,
        private=private,
        created=now,
        updated=now,
        data={},
    )


def year_summary_container(user, year=2026):
    now = utcnow()

    return CommentContainer(
        container_type=constants.CONTAINER_YEAR_SUMMARY,
        title=f"Підсумки {year} року / {user.username}",
        name=f"year-summary-{year}",
        data={"username": user.username, "year": year},
        user_id=user.id,
        created=now,
        updated=now,
    )
