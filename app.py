from flask import Flask, jsonify

from config import Config
from extensions import db, migrate, bcrypt, jwt


def create_app(config_class=Config):
    """
    Application factory: builds and returns a fully configured Flask app.

    A factory (vs a module-level `app = Flask(__name__)`) lets tests spin
    up independent app instances with their own config/database, and
    keeps extension binding (init_app) separate from extension creation
    (see extensions.py) -- which is what breaks the circular import
    between this module and the route/model modules.
    """
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    bcrypt.init_app(app)
    jwt.init_app(app)

    # flask-jwt-extended's default error responses use a different JSON
    # shape ({"msg": "..."}) than the rest of this API ({"errors": [...]}).
    # These handlers keep every failure response consistent.
    @jwt.unauthorized_loader
    def handle_missing_token(reason):
        return jsonify({"errors": [reason]}), 401

    @jwt.invalid_token_loader
    def handle_invalid_token(reason):
        return jsonify({"errors": [reason]}), 401

    @jwt.expired_token_loader
    def handle_expired_token(jwt_header, jwt_payload):
        return jsonify({"errors": ["Token has expired."]}), 401

    # Imported inside the factory, not at module level: these modules
    # import `models`, which imports `db` from extensions. Importing them
    # here (after db.init_app has run) keeps all app wiring readable
    # top-to-bottom in one place.
    from routes.auth import auth_bp
    from routes.categories import categories_bp
    from routes.expenses import expenses_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(categories_bp)
    app.register_blueprint(expenses_bp)

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
