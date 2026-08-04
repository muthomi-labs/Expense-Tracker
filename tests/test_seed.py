from models import User, Category, Expense
from seed import seed_default_categories, seed_demo_users, seed_demo_expenses, DEFAULT_CATEGORIES


def test_seed_creates_all_three_models(app):
    with app.app_context():
        seed_default_categories()
        seed_demo_users()
        seed_demo_expenses()

        assert User.query.count() == 2
        assert Category.query.count() == len(DEFAULT_CATEGORIES)
        assert Expense.query.count() == 10


def test_seed_default_categories_have_null_user_id(app):
    with app.app_context():
        seed_default_categories()
        for category in Category.query.all():
            assert category.user_id is None
            assert category.is_default is True


def test_seed_uncategorized_category_exists(app):
    with app.app_context():
        seed_default_categories()
        fallback = Category.query.filter_by(name="Uncategorized", user_id=None).first()
        assert fallback is not None


def test_seed_demo_user_passwords_are_hashed(app):
    with app.app_context():
        seed_demo_users()
        demo = User.query.filter_by(username="demo_user").first()
        assert demo.password_hash != "DemoPassword123!"
        assert demo.check_password("DemoPassword123!") is True


def test_seed_categories_is_idempotent(app):
    """Running the seed twice must not create duplicate default categories."""
    with app.app_context():
        seed_default_categories()
        first_count = Category.query.count()
        seed_default_categories()
        second_count = Category.query.count()
        assert first_count == second_count == len(DEFAULT_CATEGORIES)


def test_seed_users_is_idempotent(app):
    with app.app_context():
        seed_demo_users()
        first_count = User.query.count()
        seed_demo_users()
        second_count = User.query.count()
        assert first_count == second_count == 2


def test_seed_expenses_reference_real_users_and_categories(app):
    with app.app_context():
        seed_default_categories()
        seed_demo_users()
        seed_demo_expenses()

        valid_user_ids = {u.id for u in User.query.all()}
        valid_category_ids = {c.id for c in Category.query.all()}
        for expense in Expense.query.all():
            assert expense.user_id in valid_user_ids
            assert expense.category_id in valid_category_ids


def test_seed_expenses_raises_if_run_before_dependencies(app):
    """seed_demo_expenses requires users and categories to already exist."""
    import pytest
    with app.app_context():
        with pytest.raises(RuntimeError):
            seed_demo_expenses()
