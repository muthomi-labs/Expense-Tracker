from tests.helpers import signup, signup_and_get_token, auth_header


def test_signup_creates_user_and_returns_token(client):
    resp = signup(client)
    assert resp.status_code == 201
    body = resp.get_json()
    assert "token" in body
    assert body["user"]["username"] == "alice"
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]


def test_signup_rejects_mismatched_password_confirmation(client):
    resp = client.post("/signup", json={
        "username": "bob", "password": "Password123!", "password_confirmation": "Different123!",
    })
    assert resp.status_code == 422
    assert isinstance(resp.get_json()["errors"], list)


def test_signup_rejects_duplicate_username(client):
    signup(client, username="carol")
    resp = signup(client, username="carol")
    assert resp.status_code == 422


def test_login_with_correct_credentials_returns_token(client):
    signup(client, username="dana", password="Password123!")
    resp = client.post("/login", json={"username": "dana", "password": "Password123!"})
    assert resp.status_code == 200
    assert "token" in resp.get_json()


def test_login_with_wrong_password_returns_401(client):
    signup(client, username="erin", password="Password123!")
    resp = client.post("/login", json={"username": "erin", "password": "WrongPassword"})
    assert resp.status_code == 401


def test_me_requires_authentication(client):
    assert client.get("/me").status_code == 401


def test_me_returns_current_user_with_valid_token(client):
    token = signup_and_get_token(client, username="frank")
    resp = client.get("/me", headers=auth_header(token))
    assert resp.status_code == 200
    assert resp.get_json()["username"] == "frank"


def test_me_with_malformed_token_returns_401(client):
    resp = client.get("/me", headers=auth_header("this-is-not-a-real-jwt"))
    assert resp.status_code == 401
    assert isinstance(resp.get_json()["errors"], list)


def test_me_with_expired_token_returns_401(app, client):
    """
    Construct a token that's already expired (negative expires_delta)
    rather than sleeping through a real expiry window -- deterministic
    and fast, and exercises the same expired_token_loader as a real
    15-minute timeout would.
    """
    from datetime import timedelta
    from flask_jwt_extended import create_access_token
    from models import User

    signup(client, username="expiretest")
    with app.app_context():
        user = User.query.filter_by(username="expiretest").first()
        expired_token = create_access_token(
            identity=str(user.id), expires_delta=timedelta(seconds=-1)
        )

    resp = client.get("/me", headers=auth_header(expired_token))
    assert resp.status_code == 401
    assert "expired" in resp.get_json()["errors"][0].lower()


def test_signup_requires_username(client):
    resp = client.post("/signup", json={
        "password": "Password123!", "password_confirmation": "Password123!",
    })
    assert resp.status_code == 422


def test_login_response_never_contains_password_hash(client):
    signup(client, username="gina", password="Password123!")
    resp = client.post("/login", json={"username": "gina", "password": "Password123!"})
    body = resp.get_json()
    assert "password_hash" not in body["user"]
    assert "password" not in body["user"]


def test_me_response_never_contains_password_hash(client):
    token = signup_and_get_token(client, username="henry")
    resp = client.get("/me", headers=auth_header(token))
    body = resp.get_json()
    assert "password_hash" not in body
    assert "password" not in body


def test_password_is_hashed_not_stored_in_plaintext(app, client):
    from models import User
    signup(client, username="iris", password="Password123!")
    with app.app_context():
        user = User.query.filter_by(username="iris").first()
        assert user.password_hash != "Password123!"
        assert user.password_hash.startswith("$2b$")  # bcrypt hash prefix
        assert user.check_password("Password123!") is True
        assert user.check_password("WrongPassword") is False
