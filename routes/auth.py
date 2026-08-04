from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import User
from schemas import SignupSchema, LoginSchema, UserSchema
from utils import errors_response, flatten_errors, get_current_user

auth_bp = Blueprint("auth", __name__)

signup_schema = SignupSchema()
login_schema = LoginSchema()
user_schema = UserSchema()


@auth_bp.route("/signup", methods=["POST"])
def signup():
    json_data = request.get_json(silent=True) or {}
    try:
        data = signup_schema.load(json_data)
    except ValidationError as err:
        return errors_response(flatten_errors(err.messages), 422)

    if User.query.filter_by(username=data["username"]).first():
        return errors_response(["Username is already taken."], 422)

    user = User(username=data["username"])
    user.set_password(data["password"])
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        # The filter_by check above has a race window: two requests can
        # both pass it before either commits. The database's own
        # unique=True constraint is the real enforcement; this converts
        # that rejection into the same clean 422 the check above returns,
        # instead of an unhandled 500.
        db.session.rollback()
        return errors_response(["Username is already taken."], 422)

    token = create_access_token(identity=str(user.id))
    return jsonify({"token": token, "user": user_schema.dump(user)}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    json_data = request.get_json(silent=True) or {}
    try:
        data = login_schema.load(json_data)
    except ValidationError as err:
        return errors_response(flatten_errors(err.messages), 422)

    user = User.query.filter_by(username=data["username"]).first()
    # Intentionally identical error message whether the username doesn't
    # exist or the password is wrong -- prevents user enumeration via
    # differing error messages.
    if user is None or not user.check_password(data["password"]):
        return errors_response(["Invalid username or password."], 401)

    token = create_access_token(identity=str(user.id))
    return jsonify({"token": token, "user": user_schema.dump(user)}), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    user = get_current_user()
    if user is None:
        return errors_response(["User not found."], 404)
    return jsonify(user_schema.dump(user)), 200
