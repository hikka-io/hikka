def request_me(client, token):
    return client.get(
        "/user/me",
        headers={"Auth": token},
    )


def request_me_ui(client, token):
    return client.get(
        "/user/me/ui",
        headers={"Auth": token},
    )


def request_user_ui(client, username):
    return client.get(f"/user/{username}/ui")


def request_profile(client, username):
    return client.get(f"/user/{username}")


def request_user_stats(client, username):
    return client.get(f"/user/{username}/stats")


def request_user_activity(client, username):
    return client.get(f"/user/{username}/activity")
