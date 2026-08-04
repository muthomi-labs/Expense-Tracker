from datetime import datetime, timezone


def _utcnow():
    """
    Returns a timezone-aware current UTC timestamp. Passed as `default=`
    (not called directly) on every created_at column below, so SQLAlchemy
    invokes it fresh at insert time -- calling it once here would bake in
    the moment this module was imported as the "created at" time for
    every row, forever.
    """
    return datetime.now(timezone.utc)

from extensions import db, bcrypt


class User(db.Model):
    """
    A registered user of the application. Owns Expenses and may own
    private Categories.
    """

    # Explicit __tablename__ rather than relying on SQLAlchemy's default
    # ("user"), since "user" is a reserved word in PostgreSQL. Naming the
    # table "users" from the start avoids a class of quoting bugs that
    # only shows up if this ever migrates off SQLite.
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)

    # Only the hash is ever persisted. There is no "password" column a
    # bug could accidentally serialize back to the client, because the
    # plaintext is never in a column to begin with.
    password_hash = db.Column(db.String(128), nullable=False)

    created_at = db.Column(db.DateTime, default=_utcnow, nullable=False)

    expenses = db.relationship("Expense", back_populates="user")
    categories = db.relationship("Category", back_populates="user")

    def set_password(self, plaintext_password):
        """
        Hash and store a password. Bcrypt includes a random salt per hash
        automatically -- two users with the same password get different
        password_hash values.
        """
        self.password_hash = bcrypt.generate_password_hash(
            plaintext_password
        ).decode("utf-8")

    def check_password(self, plaintext_password):
        """
        Verify a candidate password against the stored hash. Returns
        True/False -- never raises for a "wrong password" case.
        """
        return bcrypt.check_password_hash(self.password_hash, plaintext_password)

    def __repr__(self):
        return f"<User id={self.id} username={self.username!r}>"


class Category(db.Model):
    """
    An expense category. A category with user_id = None is a global
    default, visible to every authenticated user. A category with a
    user_id set is private to that user.
    """

    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    color = db.Column(db.String(7), nullable=True)  # e.g. "#1D9E75"

    # Nullable is the whole mechanism: NULL means "this is a default,"
    # not "ownership is unknown."
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    created_at = db.Column(db.DateTime, default=_utcnow, nullable=False)

    user = db.relationship("User", back_populates="categories")
    # No cascade="all, delete-orphan" here, deliberately. Deleting a
    # category with expenses still attached must go through the
    # reassign-then-delete transaction in routes/categories.py, not a
    # bare db.session.delete().
    expenses = db.relationship("Expense", back_populates="category")

    @property
    def is_default(self):
        """True for global categories seeded by the application, not a user."""
        return self.user_id is None

    def __repr__(self):
        return f"<Category id={self.id} name={self.name!r} default={self.is_default}>"


class Expense(db.Model):
    """A single expense record, owned by exactly one user."""

    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)

    # Numeric(10, 2): exact decimal storage via Python's Decimal type,
    # not float -- avoids binary floating-point drift on currency.
    amount = db.Column(db.Numeric(10, 2), nullable=False)

    date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow, nullable=False)

    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id"), nullable=False
    )
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    category = db.relationship("Category", back_populates="expenses")
    user = db.relationship("User", back_populates="expenses")

    def __repr__(self):
        return f"<Expense id={self.id} title={self.title!r} amount={self.amount}>"
