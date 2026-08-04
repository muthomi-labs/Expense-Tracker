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


def test_create_expense_requires_valid_category(client, default_category):
    token = signup_and_get_token(client, username="alice")
    resp = client.post("/expenses", json={
        "title": "Lunch", "amount": "12.50", "date": "2026-08-01", "category_id": 999,
    }, headers=auth_header(token))
    assert resp.status_code == 422


def test_create_and_list_expense(client, default_category):
    token = signup_and_get_token(client, username="alice")
    headers = auth_header(token)
    resp = client.post("/expenses", json={
        "title": "Lunch", "amount": "12.50", "date": "2026-08-01", "category_id": default_category.id,
    }, headers=headers)
    assert resp.status_code == 201
    assert resp.get_json()["amount"] == "12.50"
    assert client.get("/expenses", headers=headers).get_json()["total_items"] == 1


def test_user_cannot_see_another_users_expenses(client, default_category):
    token_a = signup_and_get_token(client, username="alice")
    client.post("/expenses", json={
        "title": "Alice's lunch", "amount": "10.00", "date": "2026-08-01", "category_id": default_category.id,
    }, headers=auth_header(token_a))

    token_b = signup_and_get_token(client, username="bob")
    resp = client.get("/expenses", headers=auth_header(token_b))
    assert resp.get_json()["total_items"] == 0


def test_user_cannot_delete_another_users_expense(client, default_category):
    token_a = signup_and_get_token(client, username="alice")
    created = client.post("/expenses", json={
        "title": "Alice's lunch", "amount": "10.00", "date": "2026-08-01", "category_id": default_category.id,
    }, headers=auth_header(token_a)).get_json()

    token_b = signup_and_get_token(client, username="bob")
    resp = client.delete(f"/expenses/{created['id']}", headers=auth_header(token_b))
    assert resp.status_code == 403


def test_user_cannot_use_another_users_private_category(client):
    token_a = signup_and_get_token(client, username="alice")
    cat = client.post("/categories", json={"name": "Alice private"}, headers=auth_header(token_a)).get_json()

    token_b = signup_and_get_token(client, username="bob")
    resp = client.post("/expenses", json={
        "title": "Sneaky", "amount": "5.00", "date": "2026-08-01", "category_id": cat["id"],
    }, headers=auth_header(token_b))
    assert resp.status_code == 422


def test_mass_assignment_user_id_is_rejected_on_expense_create(client, default_category):
    """
    A client attempting to set user_id directly (rather than letting it
    be derived from the JWT) must not succeed in creating an expense
    owned by someone else. ExpenseCreateSchema doesn't define a user_id
    field, and marshmallow's default unknown=RAISE means this is an
    outright validation rejection, not silent stripping.
    """
    token = signup_and_get_token(client, username="alice")
    resp = client.post("/expenses", json={
        "title": "Sneaky", "amount": "10.00", "date": "2026-08-01",
        "category_id": default_category.id, "user_id": 999,
    }, headers=auth_header(token))
    assert resp.status_code == 422
    assert isinstance(resp.get_json()["errors"], list)


def test_expense_created_with_authenticated_users_id_regardless_of_body(client, default_category):
    """Even without an injected field, confirm the actual mechanism: the
    created expense's user_id always matches the JWT identity."""
    token = signup_and_get_token(client, username="alice")
    resp = client.post("/expenses", json={
        "title": "Lunch", "amount": "10.00", "date": "2026-08-01",
        "category_id": default_category.id,
    }, headers=auth_header(token))
    assert resp.status_code == 201
    assert resp.get_json()["user_id"] == 1  # alice is the first user created in this test


def test_get_expense_by_id_owner_succeeds(client, default_category):
    token = signup_and_get_token(client, username="alice")
    headers = auth_header(token)
    created = client.post("/expenses", json={
        "title": "Lunch", "amount": "10.00", "date": "2026-08-01", "category_id": default_category.id,
    }, headers=headers).get_json()
    resp = client.get(f"/expenses/{created['id']}", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["id"] == created["id"]


def test_get_expense_by_id_non_owner_forbidden(client, default_category):
    token_a = signup_and_get_token(client, username="alice")
    created = client.post("/expenses", json={
        "title": "Lunch", "amount": "10.00", "date": "2026-08-01", "category_id": default_category.id,
    }, headers=auth_header(token_a)).get_json()

    token_b = signup_and_get_token(client, username="bob")
    resp = client.get(f"/expenses/{created['id']}", headers=auth_header(token_b))
    assert resp.status_code == 403


def test_get_expense_by_id_nonexistent_returns_404(client):
    token = signup_and_get_token(client, username="alice")
    resp = client.get("/expenses/99999", headers=auth_header(token))
    assert resp.status_code == 404


def test_user_cannot_update_another_users_expense(client, default_category):
    """IDOR check on PATCH specifically -- not just DELETE."""
    token_a = signup_and_get_token(client, username="alice")
    created = client.post("/expenses", json={
        "title": "Lunch", "amount": "10.00", "date": "2026-08-01", "category_id": default_category.id,
    }, headers=auth_header(token_a)).get_json()

    token_b = signup_and_get_token(client, username="bob")
    resp = client.patch(f"/expenses/{created['id']}", json={"title": "Hacked"}, headers=auth_header(token_b))
    assert resp.status_code == 403
    # Confirm the underlying data was actually untouched, not just that
    # the response code looked right.
    unchanged = client.get(f"/expenses/{created['id']}", headers=auth_header(token_a)).get_json()
    assert unchanged["title"] == "Lunch"


def test_pagination_rejects_or_clamps_invalid_values(client, default_category):
    token = signup_and_get_token(client, username="alice")
    headers = auth_header(token)
    for i in range(3):
        client.post("/expenses", json={
            "title": f"Item {i}", "amount": "1.00", "date": "2026-08-01", "category_id": default_category.id,
        }, headers=headers)

    # Negative page clamps to page 1, not a crash
    resp = client.get("/expenses?page=-1", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["page"] == 1

    # per_page above MAX_PAGE_SIZE (50) clamps rather than returning everything
    resp = client.get("/expenses?per_page=9999", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["per_page"] == 50

    # Non-numeric values fall back to defaults instead of raising a 500
    resp = client.get("/expenses?page=abc&per_page=xyz", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["page"] == 1


def test_pagination_page_beyond_results_returns_empty_list_not_error(client, default_category):
    token = signup_and_get_token(client, username="alice")
    headers = auth_header(token)
    client.post("/expenses", json={
        "title": "Only one", "amount": "1.00", "date": "2026-08-01", "category_id": default_category.id,
    }, headers=headers)

    resp = client.get("/expenses?page=99&per_page=10", headers=headers)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["items"] == []
    assert body["total_items"] == 1


def test_pagination_limits_results(client, default_category):
    token = signup_and_get_token(client, username="alice")
    headers = auth_header(token)
    for i in range(15):
        client.post("/expenses", json={
            "title": f"Item {i}", "amount": "1.00", "date": "2026-08-01", "category_id": default_category.id,
        }, headers=headers)

    body = client.get("/expenses?page=1&per_page=10", headers=headers).get_json()
    assert len(body["items"]) == 10
    assert body["total_items"] == 15
    assert body["total_pages"] == 2
