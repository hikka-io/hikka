from client_requests import request_upload
from fastapi import status
from io import BytesIO


async def test_upload_bad_mime(
    client,
    create_test_user,
    get_test_token,
    mock_s3_upload_file,
):
    images = [
        "tests/data/upload/bad_image.jpg",
        "tests/data/upload/test_fake.jpg",
        "tests/data/upload/test.png",
    ]

    for image_path in images:
        with open(image_path, mode="rb") as file:
            response = await request_upload(
                client, "avatar", get_test_token, file
            )

            assert response.status_code == status.HTTP_400_BAD_REQUEST
            assert response.json()["code"] == "upload:bad_mime"


async def test_upload_bad_size(
    client,
    create_test_user,
    get_test_token,
    mock_s3_upload_file,
):
    with open("tests/data/upload/test_bad_size.jpg", mode="rb") as file:
        response = await request_upload(client, "avatar", get_test_token, file)
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["code"] == "upload:bad_size"


async def test_upload_empty_file(
    client,
    create_test_user,
    get_test_token,
    mock_s3_upload_file,
):
    response = await request_upload(
        client, "avatar", get_test_token, BytesIO(b"")
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "upload:bad_size"


async def test_upload_broken_file(
    client,
    create_test_user,
    get_test_token,
    mock_s3_upload_file,
):
    # Beginning of valid JPEG without the rest of the image
    with open("tests/data/upload/test.jpg", mode="rb") as file:
        broken_image = BytesIO(file.read(64))

    response = await request_upload(
        client, "avatar", get_test_token, broken_image
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "upload:bad_mime"


async def test_upload_size_limits(
    client,
    create_test_user,
    get_test_token,
    moderator_token,
    admin_token,
    mock_s3_upload_file,
):
    with open("tests/data/upload/test.jpg", mode="rb") as file:
        image = file.read()

    limit = 2 * 1024 * 1024
    admin_limit = 10 * 1024 * 1024

    # Only admins get higher limit and only for article images
    for token, upload_type, max_size in [
        (get_test_token, "attachment", limit),
        (moderator_token, "attachment", limit),
        (admin_token, "attachment", admin_limit),
        (admin_token, "avatar", limit),
    ]:
        response = await request_upload(
            client, upload_type, token, BytesIO(image.ljust(max_size, b"\0"))
        )

        assert response.status_code == status.HTTP_200_OK

        response = await request_upload(
            client,
            upload_type,
            token,
            BytesIO(image.ljust(max_size + 1, b"\0")),
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["code"] == "upload:bad_size"
