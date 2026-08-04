# Expense Tracker API

A secure Flask REST API for tracking personal expenses, built with JWT authentication.
Users can log expenses against global default categories or their own private custom
categories.

## Installation

    pipenv install
    pipenv shell

## Environment configuration

The app reads configuration from environment variables (loaded automatically from a
`.env` file in the project root by Pipenv, if one exists):

| Variable | Required? | Default | Purpose |
|---|---|---|---|
| `SECRET_KEY` | Recommended | `dev-secret-key-change-me` | Flask's session/signing secret |
| `JWT_SECRET_KEY` | Recommended | `dev-jwt-secret-change-me` | Signs and verifies JWTs |
| `DATABASE_URI` | Optional | `sqlite:///app.db` | SQLAlchemy database connection string |

**The default `SECRET_KEY`/`JWT_SECRET_KEY` values are for local development only.**
If this is ever deployed, both must be set to real random secrets via environment
variables — with the insecure defaults left in place, anyone could forge a valid JWT for
any user. See "Known trade-offs & technical debt" below for details.

Note on the database file location: with the default `DATABASE_URI`, Flask-SQLAlchemy
resolves the relative SQLite path against the app's `instance/` folder — the actual file
ends up at `instance/app.db`, not a top-level `app.db`. That folder is gitignored and
created automatically the first time you run a migration; you don't need to create it
yourself.

## Database migrations

    export FLASK_APP=app.py
    flask db init          # only once, ever, per project -- creates migrations/
    flask db migrate -m "initial schema: users, categories, expenses"
    flask db upgrade

If you're cloning this repo with `migrations/` already present (it is, in this repo),
skip `flask db init` and `flask db migrate` — just run `flask db upgrade` to apply the
existing migration to a fresh database.

## Seed data

    python seed.py

Creates:
- 9 default categories (`user_id = NULL`, visible to every user), including a required
  `Uncategorized` fallback category
- 2 demo users (`demo_user` / `DemoPassword123!`, `test_user` / `TestPassword123!`),
  passwords bcrypt-hashed
- 10 demo expenses referencing those real users and categories

Safe to run more than once — categories and users are checked for existence before
insert; expenses are skipped entirely if any already exist, so re-running doesn't create
duplicates.

## Running the app

    flask run

## Running tests

    pytest -v

48 tests covering signup/login/validation, JWT auth (valid/missing/malformed/expired
tokens), password hashing and non-leakage, category default/private ownership, IDOR
cross-user access attempts, mass assignment rejection, category-deletion reassignment,
pagination (including edge cases), and seed script correctness/idempotency.

## API usage

All protected routes require `Authorization: Bearer <token>`, obtained from `/signup` or
`/login`.

    # Sign up
    curl -X POST localhost:5000/signup -H "Content-Type: application/json" \
      -d '{"username":"alice","password":"Password123!","password_confirmation":"Password123!"}'
    # => 201 {"token": "...", "user": {"id": 1, "username": "alice", "created_at": "..."}}

    # Log in
    curl -X POST localhost:5000/login -H "Content-Type: application/json" \
      -d '{"username":"alice","password":"Password123!"}'
    # => 200 {"token": "...", "user": {...}}

    # Authenticated request
    curl localhost:5000/me -H "Authorization: Bearer <token>"

    # Create an expense (category_id must be a default category or one you own)
    curl -X POST localhost:5000/expenses -H "Content-Type: application/json" \
      -H "Authorization: Bearer <token>" \
      -d '{"title":"Coffee","amount":"4.50","date":"2026-08-04","category_id":1}'

    # Paginated listing
    curl "localhost:5000/expenses?page=1&per_page=10" -H "Authorization: Bearer <token>"

Every error response (validation failure, auth failure, ownership violation) uses the
same shape: `{"errors": ["message", ...]}`.

## Endpoints

| Method | Route | Auth required | Description |
|---|---|---|---|
| POST | /signup | No | Create an account |
| POST | /login | No | Get a JWT |
| GET | /me | Yes | Current user info |
| GET | /categories | Yes | List defaults + your private categories (paginated) |
| GET | /categories/<id> | Yes | Get one category (default, or owned by you) |
| POST | /categories | Yes | Create a private category |
| PATCH | /categories/<id> | Yes (owner only) | Update your category |
| DELETE | /categories/<id> | Yes (owner only) | Delete; reassigns its expenses to Uncategorized |
| GET | /expenses | Yes | List your expenses (paginated) |
| GET | /expenses/<id> | Yes (owner only) | Get one expense |
| POST | /expenses | Yes | Create an expense |
| PATCH | /expenses/<id> | Yes (owner only) | Update your expense |
| DELETE | /expenses/<id> | Yes (owner only) | Delete your expense |

## Design decisions

- **Auth method: JWT.** Tokens are issued on signup/login and required via
  `Authorization: Bearer <token>` on every protected route.
- **No `/logout` endpoint.** JWT auth is stateless — the server never holds a session to
  invalidate. Logout is a client-side action (discard the token). This is intentional,
  not an omission.
- **`Category.user_id` is nullable by design.** `NULL` means "global default category,"
  visible and usable by every authenticated user (e.g. Food, Transport, Uncategorized).
  A non-null `user_id` means the category is private, created by and visible only to
  that user. This is the mechanism the whole default/private category system is built on.
- **`Expense.amount` uses `Numeric(10, 2)`, not `Float`.** Floats cannot represent most
  decimal currency values exactly in binary, which causes silent rounding drift on
  aggregation. `Numeric` stores exact decimal values.
- **Deleting a category reassigns its expenses to a default "Uncategorized" category**
  (seeded automatically) rather than deleting those expenses or leaving them orphaned.
  This happens inside a single database transaction so the reassignment and the delete
  either both succeed or both roll back.
- **Ownership violations return `403`; not-found returns `404`.** Applied consistently
  across every resource, including `GET /<resource>/<id>`. See the trade-off note below.

## Known trade-offs & technical debt

Deliberate, documented gaps — not oversights. Recorded here so nothing gets lost between
sessions or mistaken for a bug during review.

1. **Insecure default `SECRET_KEY`/`JWT_SECRET_KEY` fallbacks.** Fine for local dev; if
   this is ever deployed, both must be set via real environment variables, or anyone
   could forge a valid JWT for any user. *Priority: high before any real deployment, not
   required for local use.*

2. **Category name uniqueness is enforced at the application level only**, not a DB
   constraint. `NULL != NULL` in SQL means a naive `UNIQUE(user_id, name)` constraint
   doesn't actually stop duplicate default category names. Mitigated by `seed.py` being
   the only writer of defaults. A stricter fix would be a partial unique index
   (`WHERE user_id IS NULL`) on Postgres/SQLite 3.8+. *Priority: low.*

3. **No JWT refresh token flow.** Access tokens expire (15 min default) with no silent
   renewal — users must re-login. Not required by the rubric or the provided frontend.
   *Priority: low.*

4. **CORS not configured** (no `flask-cors` dependency added). Assumes the React client
   uses a `package.json` `"proxy"` field pointing at this server in development. Verify
   that before your first integration test — if the frontend calls cross-origin instead,
   the browser will block requests. *Priority: verify before integration testing.*

5. **Ownership violations return `403` rather than `404`, which reveals that a resource
   exists even when the requester can't access it** (e.g. a user can tell "expense 47
   belongs to someone else" apart from "expense 47 doesn't exist"). The authorization
   check itself is correctly enforced either way — no data is exposed — but a stricter
   posture would return `404` uniformly for both cases on resources with no legitimate
   public existence (expenses, private categories). Deliberately not changed: `403` is
   applied consistently across every ownership check in this codebase, and switching only
   some of them would be inconsistent. *Priority: low.*

## Demo accounts (after seeding)

- `demo_user` / `DemoPassword123!`
- `test_user` / `TestPassword123!`
