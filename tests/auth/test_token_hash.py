from docs.scripts.fix_hash_auth_tokens import hash_auth_tokens
from client_requests import request_login, request_me
from app.utils import hash_token, new_token, utcnow
from app.models import AuthToken
from datetime import timedelta
from sqlalchemy import select
from fastapi import status


async def test_token_hash(client, create_test_user, test_session):
    response = await request_login(client, "user@mail.com", "password")

    assert response.status_code == status.HTTP_200_OK
    secret = response.json()["secret"]

    # Only hash of new token is stored and plaintext still works
    stored = await test_session.scalar(
        select(AuthToken.secret).filter(
            AuthToken.user_id == create_test_user.id
        )
    )

    assert stored == hash_token(secret)

    response = await request_me(client, secret)
    assert response.status_code == status.HTTP_200_OK


async def test_token_hash_script(client, create_test_user, test_session):
    plaintext = new_token()
    now = utcnow()

    # Token saved before hashing was introduced
    test_session.add(
        AuthToken(
            expiration=now + timedelta(days=30),
            user_id=create_test_user.id,
            secret=plaintext,
            created=now,
        )
    )

    await test_session.commit()

    # Lookup only matches hashed secrets
    response = await request_me(client, plaintext)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "auth:invalid_token"

    # Script hashes plaintext secrets once and token works again
    assert await hash_auth_tokens(test_session, batch_size=1) == 1
    assert await hash_auth_tokens(test_session) == 0

    stored = await test_session.scalar(
        select(AuthToken.secret).filter(
            AuthToken.user_id == create_test_user.id
        )
    )

    assert stored == hash_token(plaintext)

    response = await request_me(client, plaintext)
    assert response.status_code == status.HTTP_200_OK
