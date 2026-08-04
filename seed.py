from faker import Faker

from app import create_app
from extensions import db
from models import User, Category, Expense

fake = Faker()

DEFAULT_CATEGORIES = [
    {"name": "Food", "color": "#FF6B6B"},
    {"name": "Transport", "color": "#4D96FF"},
    {"name": "Housing", "color": "#845EC2"},
    {"name": "Utilities", "color": "#FFC75F"},
    {"name": "Entertainment", "color": "#F9F871"},
    {"name": "Healthcare", "color": "#00C9A7"},
    {"name": "Education", "color": "#0081CF"},
    {"name": "Shopping", "color": "#FF9671"},
    {"name": "Uncategorized", "color": "#808080"},
]


def seed_default_categories():
    for category_data in DEFAULT_CATEGORIES:
        existing = Category.query.filter_by(name=category_data["name"], user_id=None).first()
        if existing:
            continue
        db.session.add(Category(**category_data, user_id=None))
    db.session.commit()


def seed_demo_users():
    demo_users = [
        {"username": "demo_user", "password": "DemoPassword123!"},
        {"username": "test_user", "password": "TestPassword123!"},
    ]
    for user_data in demo_users:
        if User.query.filter_by(username=user_data["username"]).first():
            continue
        user = User(username=user_data["username"])
        user.set_password(user_data["password"])
        db.session.add(user)
    db.session.commit()


def seed_demo_expenses():
    if Expense.query.count() > 0:
        # Deliberately not idempotent per-row (expenses have no natural
        # unique key to dedupe against) -- instead, skip entirely if any
        # expenses already exist, so re-running seed.py doesn't pile up
        # duplicate demo data.
        return

    users = User.query.filter(User.username.in_(["demo_user", "test_user"])).all()
    categories = Category.query.filter_by(user_id=None).all()
    if not users or not categories:
        raise RuntimeError("Demo users and default categories must exist before seeding expenses.")

    for _ in range(10):
        user = fake.random_element(users)
        category = fake.random_element(categories)
        expense = Expense(
            title=fake.sentence(nb_words=3).rstrip("."),
            amount=fake.pydecimal(left_digits=4, right_digits=2, positive=True),
            date=fake.date_between(start_date="-30d", end_date="today"),
            user=user,
            category=category,
        )
        db.session.add(expense)
    db.session.commit()


def seed():
    app = create_app()
    with app.app_context():
        seed_default_categories()
        seed_demo_users()
        seed_demo_expenses()
        print("Database seeded successfully.")


if __name__ == "__main__":
    seed()
