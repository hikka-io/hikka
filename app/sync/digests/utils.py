from datetime import datetime, timezone, date
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.utils import utcnow, chunkify
from app.models import Digest
import json


# Naive datetimes are UTC, whatever time zone script runs in
class DateTimeEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return int(obj.replace(tzinfo=timezone.utc).timestamp())
        elif isinstance(obj, date):
            midnight = datetime.combine(obj, datetime.min.time(), timezone.utc)
            return int(midnight.timestamp())
        return super().default(obj)


async def save_digests(session: AsyncSession, name: str, digests: dict):
    now = utcnow()

    values = [
        {
            "name": name,
            "user_id": user_id,
            "created": now,
            "updated": now,
            "data": data,
        }
        for user_id, data in digests.items()
    ]

    for values_chunk in chunkify(values, 100):
        await session.execute(
            insert(Digest)
            .values(values_chunk)
            .on_conflict_do_update(
                index_elements=[Digest.user_id, Digest.name],
                set_={
                    "updated": insert(Digest).excluded.updated,
                    "data": insert(Digest).excluded.data,
                },
            )
        )
