from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from app.database import sessionmanager
from app.utils import get_settings
from app.models import AuthToken
import asyncio


async def hash_auth_tokens(session: AsyncSession, batch_size: int = 1000):
    # Hashed secrets are 64 hex characters while plaintext ones are 43
    # which also makes running this script again safe
    plaintext = func.length(AuthToken.secret) != 64
    hashed = func.encode(
        func.sha256(func.convert_to(AuthToken.secret, "UTF8")), "hex"
    )

    total = 0

    while True:
        token_ids = await session.scalars(
            select(AuthToken.id).filter(plaintext).limit(batch_size)
        )

        token_ids = token_ids.all()

        if not token_ids:
            break

        # Short batches keep row locks brief while the API is running
        await session.execute(
            update(AuthToken)
            .filter(AuthToken.id.in_(token_ids), plaintext)
            .values(secret=hashed)
            .execution_options(synchronize_session=False)
        )

        await session.commit()

        total += len(token_ids)
        print(f"Hashed {total} auth tokens")

    return total


async def fix_hash_auth_tokens():
    settings = get_settings()

    sessionmanager.init(settings.database.endpoint)

    async with sessionmanager.session() as session:
        await hash_auth_tokens(session)

    await sessionmanager.close()


if __name__ == "__main__":
    asyncio.run(fix_hash_auth_tokens())
