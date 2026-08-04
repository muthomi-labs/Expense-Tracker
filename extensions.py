from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager

# These are intentionally created here, uninitialized, and bound to a
# concrete Flask app later via .init_app() inside the app factory.
# This two-step pattern (instantiate here, bind in create_app) is what
# breaks circular imports: models.py and every route module can
# `from extensions import db` without ever needing to import app.py,
# because this module has zero dependency on app.py.
db = SQLAlchemy()
migrate = Migrate()
bcrypt = Bcrypt()
jwt = JWTManager()
