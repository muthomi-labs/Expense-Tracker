def signup(client, username="alice", password="Password123!"):
    return client.post("/signup", json={
        "username": username,
        "password": password,
        "password_confirmation": password,
    })


def signup_and_get_token(client, username="alice", password="Password123!"):
    return signup(client, username, password).get_json()["token"]


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}
