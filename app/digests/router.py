from sqlalchemy.ext.asyncio import AsyncSession
from app.dependencies import auth_required
from fastapi import APIRouter, Depends
from app.database import get_session
from app.models import Digest, User
from app.service import create_log
from app import constants
from . import service

from .schemas import (
    DigestPrivacyResponse,
    DigestResponse,
    PrivateArgs,
)

from .dependencies import (
    validate_digest_owner,
    validate_digest_info,
    validate_digest,
)

router = APIRouter(prefix="/digests", tags=["Digests"])


@router.get(
    "/{name}/privacy",
    response_model=DigestPrivacyResponse,
    dependencies=[
        Depends(auth_required(scope=[constants.SCOPE_READ_USER_DETAILS]))
    ],
)
async def get_digest_privacy(
    digest: Digest = Depends(validate_digest_owner),
):
    return digest


@router.get("/{username}/{name}/privacy", response_model=DigestPrivacyResponse)
async def get_user_digest_privacy(
    digest: Digest = Depends(validate_digest),
):
    return digest


@router.post(
    "/{name}/privacy",
    response_model=DigestPrivacyResponse,
    dependencies=[
        Depends(auth_required(scope=[constants.SCOPE_UPDATE_USER_DIGESTS]))
    ],
)
async def update_digest_privacy(
    args: PrivateArgs,
    digest: Digest = Depends(validate_digest_owner),
    request_user: User = Depends(auth_required()),
    session: AsyncSession = Depends(get_session),
):
    if digest.private == args.private:
        return digest

    await service.set_privacy(session, digest, args.private)
    await create_log(
        session,
        constants.LOG_ARTIFACT_PRIVACY,
        request_user,
        digest.id,
        {"private": args.private},
    )

    await session.commit()

    return digest


@router.get("/{username}/{name}", response_model=DigestResponse)
async def get_digest(digest: Digest = Depends(validate_digest_info)):
    return digest
