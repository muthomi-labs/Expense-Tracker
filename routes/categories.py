from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from marshmallow import ValidationError
from sqlalchemy import or_

from extensions import db
from models import Category, Expense
from schemas import CategorySchema, CategoryCreateSchema
from utils import errors_response, flatten_errors, get_current_user, paginate

categories_bp = Blueprint("categories", __name__)
category_schema = CategorySchema()
categories_schema = CategorySchema(many=True)
category_create_schema = CategoryCreateSchema()

UNCATEGORIZED_NAME = "Uncategorized"


@categories_bp.route("/categories", methods=["GET"])
@jwt_required()
def list_categories():
    user = get_current_user()
    query = Category.query.filter(
        or_(Category.user_id.is_(None), Category.user_id == user.id)
    ).order_by(Category.name)
    return paginate(query, categories_schema)


@categories_bp.route("/categories/<int:category_id>", methods=["GET"])
@jwt_required()
def get_category(category_id):
    user = get_current_user()
    category = db.session.get(Category, category_id)
    if category is None:
        return errors_response(["Category not found."], 404)
    if not (category.user_id is None or category.user_id == user.id):
        return errors_response(["You do not have permission to view this category."], 403)
    return jsonify(category_schema.dump(category)), 200


@categories_bp.route("/categories", methods=["POST"])
@jwt_required()
def create_category():
    user = get_current_user()
    json_data = request.get_json(silent=True) or {}
    try:
        data = category_create_schema.load(json_data)
    except ValidationError as err:
        return errors_response(flatten_errors(err.messages), 422)

    category = Category(name=data["name"], color=data.get("color"), user_id=user.id)
    db.session.add(category)
    db.session.commit()
    return jsonify(category_schema.dump(category)), 201


@categories_bp.route("/categories/<int:category_id>", methods=["PATCH"])
@jwt_required()
def update_category(category_id):
    user = get_current_user()
    category = db.session.get(Category, category_id)
    if category is None:
        return errors_response(["Category not found."], 404)
    if category.user_id != user.id:
        return errors_response(["You do not have permission to modify this category."], 403)

    json_data = request.get_json(silent=True) or {}
    try:
        data = category_create_schema.load(json_data, partial=True)
    except ValidationError as err:
        return errors_response(flatten_errors(err.messages), 422)

    if "name" in data:
        category.name = data["name"]
    if "color" in data:
        category.color = data["color"]
    db.session.commit()
    return jsonify(category_schema.dump(category)), 200


@categories_bp.route("/categories/<int:category_id>", methods=["DELETE"])
@jwt_required()
def delete_category(category_id):
    user = get_current_user()
    category = db.session.get(Category, category_id)
    if category is None:
        return errors_response(["Category not found."], 404)
    if category.user_id != user.id:
        return errors_response(["You do not have permission to delete this category."], 403)

    fallback = Category.query.filter_by(user_id=None, name=UNCATEGORIZED_NAME).first()
    if fallback is None:
        # Should be structurally impossible if seed.py has run. Surfacing
        # this as a 500 rather than silently deleting the category with
        # orphaned expenses is deliberate.
        return errors_response(["Default 'Uncategorized' category is missing."], 500)

    try:
        # Reassign every affected expense, then delete the category, both
        # inside the same session/transaction -- they succeed or fail
        # together.
        Expense.query.filter_by(category_id=category.id).update({"category_id": fallback.id})
        db.session.delete(category)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return errors_response(["Failed to delete category."], 500)

    return "", 204
