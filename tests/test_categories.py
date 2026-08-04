import pytest

from extensions import db
from models import Category
from tests.helpers import signup_and_get_token, auth_header


@pytest.fixture
def default_category(app):
    category = Category(name="Food", color="#FF0000", user_id=None)
    db.session.add(category)
    db.session.commit()
    return category


def test_default_category_visible_to_any_authenticated_user(client, default_category):
    token = signup_and_get_token(client, username="alice")
    resp = client.get("/categories", headers=auth_header(token))
    names = [c["name"] for c in resp.get_json()["items"]]
    assert "Food" in names


def test_user_can_create_private_category(client):
    token = signup_and_get_token(client, username="alice")
    resp = client.post("/categories", json={"name": "Side hustle"}, headers=auth_header(token))
    assert resp.status_code == 201
    assert resp.get_json()["is_default"] is False


def test_private_category_not_visible_to_other_users(client):
    token_a = signup_and_get_token(client, username="alice")
    client.post("/categories", json={"name": "Alice only"}, headers=auth_header(token_a))

    token_b = signup_and_get_token(client, username="bob")
    resp = client.get("/categories", headers=auth_header(token_b))
    names = [c["name"] for c in resp.get_json()["items"]]
    assert "Alice only" not in names


def test_user_cannot_delete_another_users_category(client):
    token_a = signup_and_get_token(client, username="alice")
    created = client.post("/categories", json={"name": "Alice only"}, headers=auth_header(token_a)).get_json()

    token_b = signup_and_get_token(client, username="bob")
    resp = client.delete(f"/categories/{created['id']}", headers=auth_header(token_b))
    assert resp.status_code == 403


def test_get_category_by_id_owner_succeeds(client):
    token = signup_and_get_token(client, username="alice")
    headers = auth_header(token)
    created = client.post("/categories", json={"name": "Side hustle"}, headers=headers).get_json()
    resp = client.get(f"/categories/{created['id']}", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["id"] == created["id"]


def test_get_category_by_id_default_accessible_to_anyone(client, default_category):
    token = signup_and_get_token(client, username="alice")
    resp = client.get(f"/categories/{default_category.id}", headers=auth_header(token))
    assert resp.status_code == 200


def test_get_category_by_id_private_non_owner_forbidden(client):
    token_a = signup_and_get_token(client, username="alice")
    created = client.post("/categories", json={"name": "Alice only"}, headers=auth_header(token_a)).get_json()

    token_b = signup_and_get_token(client, username="bob")
    resp = client.get(f"/categories/{created['id']}", headers=auth_header(token_b))
    assert resp.status_code == 403


def test_get_category_by_id_nonexistent_returns_404(client):
    token = signup_and_get_token(client, username="alice")
    resp = client.get("/categories/99999", headers=auth_header(token))
    assert resp.status_code == 404


def test_user_cannot_update_another_users_category(client):
    """IDOR check on PATCH specifically -- not just DELETE."""
    token_a = signup_and_get_token(client, username="alice")
    created = client.post("/categories", json={"name": "Alice only"}, headers=auth_header(token_a)).get_json()

    token_b = signup_and_get_token(client, username="bob")
    resp = client.patch(f"/categories/{created['id']}", json={"name": "Hacked"}, headers=auth_header(token_b))
    assert resp.status_code == 403
    unchanged = client.get(f"/categories/{created['id']}", headers=auth_header(token_a)).get_json()
    assert unchanged["name"] == "Alice only"


def test_user_cannot_update_a_default_category(client, default_category):
    """Defaults (user_id is None) must never satisfy category.user_id ==
    user.id for any real user, so this must always be rejected."""
    token = signup_and_get_token(client, username="alice")
    resp = client.patch(f"/categories/{default_category.id}", json={"name": "Hacked"}, headers=auth_header(token))
    assert resp.status_code == 403


def test_user_cannot_delete_a_default_category(client, default_category):
    token = signup_and_get_token(client, username="alice")
    resp = client.delete(f"/categories/{default_category.id}", headers=auth_header(token))
    assert resp.status_code == 403


def test_category_create_rejects_mass_assignment_of_user_id(client):
    token = signup_and_get_token(client, username="alice")
    resp = client.post("/categories", json={"name": "Test", "user_id": 999}, headers=auth_header(token))
    assert resp.status_code == 422


def test_deleting_category_reassigns_expenses_to_uncategorized(client, default_category):
    uncategorized = Category(name="Uncategorized", user_id=None)
    db.session.add(uncategorized)
    db.session.commit()

    token = signup_and_get_token(client, username="alice")
    headers = auth_header(token)

    custom = client.post("/categories", json={"name": "Temp"}, headers=headers).get_json()
    expense = client.post("/expenses", json={
        "title": "Coffee", "amount": "4.50", "date": "2026-08-01", "category_id": custom["id"],
    }, headers=headers).get_json()

    assert client.delete(f"/categories/{custom['id']}", headers=headers).status_code == 204

    items = client.get("/expenses", headers=headers).get_json()["items"]
    reassigned = next(e for e in items if e["id"] == expense["id"])
    assert reassigned["category_id"] == uncategorized.id
