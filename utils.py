from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity

from extensions import db
from models import User

DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 50


def errors_response(messages, status_code):
    """Every failure response across the API uses this shape: {"errors": [...]}."""
    return jsonify({"errors": messages}), status_code


def flatten_errors(messages):
    """
    marshmallow's ValidationError.messages is a dict, e.g.
    {"username": ["Field is required."]}. The frontend expects a flat
    list of strings, so this is the single place that conversion happens
    rather than repeating it in every route.
    """
    flat = []
    if isinstance(messages, dict):
        for field_messages in messages.values():
            if isinstance(field_messages, list):
                flat.extend(str(m) for m in field_messages)
            else:
                flat.append(str(field_messages))
    else:
        flat.append(str(messages))
    return flat


def get_current_user():
    """
    flask-jwt-extended requires the JWT 'sub' claim to be a string, so
    login/signup call create_access_token(identity=str(user.id)). That
    means get_jwt_identity() always returns a string here, and we must
    cast back to int before querying an Integer primary key. Forgetting
    this cast is a common, confusing bug: the query silently returns
    None instead of erroring.
    """
    user_id = get_jwt_identity()
    return db.session.get(User, int(user_id))


def paginate(query, schema):
    """Shared pagination for any index route. Reads ?page and ?per_page."""
    try:
        page = max(int(request.args.get("page", 1)), 1)
    except ValueError:
        page = 1
    try:
        per_page = int(request.args.get("per_page", DEFAULT_PAGE_SIZE))
    except ValueError:
        per_page = DEFAULT_PAGE_SIZE
    per_page = max(1, min(per_page, MAX_PAGE_SIZE))

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        "items": schema.dump(pagination.items),
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total_items": pagination.total,
        "total_pages": pagination.pages,
    }), 200
