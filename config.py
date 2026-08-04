import os


class Config:
    """
    Central application configuration, sourced from environment variables.

    Why environment variables instead of hardcoding values here:
    - Secrets (SECRET_KEY, JWT_SECRET_KEY) must never be committed to
      version control. Once a secret is in git history, it's compromised
      permanently, even if you delete it in a later commit.
    - The same codebase needs different config in dev, test, and production
      (different databases, different debug flags) without code changes.

    Note: we don't need python-dotenv as a dependency to load a .env file.
    Pipenv already does this automatically -- `pipenv shell` and `pipenv run`
    both load a .env file in the project root into the process environment
    before your code even starts.
    """

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-jwt-secret-change-me")

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URI", "sqlite:///app.db"
    )
    # Flask-SQLAlchemy's own change-tracking system, separate from and
    # redundant with SQLAlchemy's built-in unit-of-work tracking. Leaving
    # it enabled costs memory for no benefit we use.
    SQLALCHEMY_TRACK_MODIFICATIONS = False
