from app.utils import get_settings, paginated_response, pagination
from sqlalchemy.ext.asyncio import AsyncSession
from app.dependencies import get_page, get_size
from .dependencies import validate_backup_token
from fastapi import APIRouter, Request, Depends
from .schemas import ImagesPaginationResponse
from app.database import get_session
from .schemas import EventArgs
from . import service
import aiohttp


router = APIRouter(include_in_schema=False)


@router.post("/event", status_code=202)
async def analytics_event(request: Request, args: EventArgs):
    settings = get_settings()

    data = {"domain": args.d, "name": args.n, "url": args.u}

    # Form data would send missing referrer as text "None"
    if args.r is not None:
        data["referrer"] = args.r

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{settings.backend.plausible}/api/event",
                data=data,
                headers={
                    "User-Agent": request.headers.get("user-agent", "unknown"),
                    "Host": "analytics.hikka.io",
                    "X-Forwarded-Host": request.headers.get(
                        "x-forwarded-host", "hikka.io"
                    ),
                    "X-Forwarded-Proto": request.headers.get(
                        "x-forwarded-proto", "https"
                    ),
                    "X-Forwarded-For": request.headers.get(
                        "cf-connecting-ip",
                        request.headers.get("x-forwarded-for", "127.0.0.1"),
                    ),
                },
            ):
                return {}

    except aiohttp.ClientError:
        return {}


@router.get(
    "/backup/images",
    response_model=ImagesPaginationResponse,
    dependencies=[Depends(validate_backup_token)],
)
async def backup_images(
    session: AsyncSession = Depends(get_session),
    page: int = Depends(get_page),
    size: int = Depends(get_size),
):
    limit, offset = pagination(page, size)
    total = await service.get_images_count(session)
    images = await service.get_images(session, limit, offset)

    return paginated_response(images.all(), total, page, limit)
