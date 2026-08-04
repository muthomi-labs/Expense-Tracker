from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from marshmallow import ValidationError

from extensions import db
from models import Expense, Category
from schemas import ExpenseSchema, ExpenseCreateSchema
from utils import errors_response, flatten_errors, get_current_user, paginate

expenses_bp = Blueprint("expenses", __name__)
expense_schema = ExpenseSchema()
expenses_schema = ExpenseSchema(many=True)
expense_create_schema = ExpenseCreateSchema()


def _category_accessible(category, user):
    """A category is usable by this user if it's a global default
    (user_id is None) or if this user owns it -- never someone else's
    private category."""
    return category is not None and (category.user_id is None or category.user_id == user.id)


@expenses_bp.route("/expenses", methods=["GET"])
@jwt_required()
def list_expenses():
    user = get_current_user()
    query = Expense.query.filter_by(user_id=user.id).order_by(Expense.date.desc())
    return paginate(query, expenses_schema)


@expenses_bp.route("/expenses/<int:expense_id>", methods=["GET"])
@jwt_required()
def get_expense(expense_id):
    user = get_current_user()
    expense = db.session.get(Expense, expense_id)
    if expense is None:
        return errors_response(["Expense not found."], 404)
    if expense.user_id != user.id:
        return errors_response(["You do not have permission to view this expense."], 403)
    return jsonify(expense_schema.dump(expense)), 200


@expenses_bp.route("/expenses", methods=["POST"])
@jwt_required()
def create_expense():
    user = get_current_user()
    json_data = request.get_json(silent=True) or {}
    try:
        data = expense_create_schema.load(json_data)
    except ValidationError as err:
        return errors_response(flatten_errors(err.messages), 422)

    category = db.session.get(Category, data["category_id"])
    if not _category_accessible(category, user):
        return errors_response(["Invalid category."], 422)

    expense = Expense(
        title=data["title"],
        amount=data["amount"],
        date=data["date"],
        category_id=category.id,
        user_id=user.id,
    )
    db.session.add(expense)
    db.session.commit()
    return jsonify(expense_schema.dump(expense)), 201


@expenses_bp.route("/expenses/<int:expense_id>", methods=["PATCH"])
@jwt_required()
def update_expense(expense_id):
    user = get_current_user()
    expense = db.session.get(Expense, expense_id)
    if expense is None:
        return errors_response(["Expense not found."], 404)
    if expense.user_id != user.id:
        return errors_response(["You do not have permission to modify this expense."], 403)

    json_data = request.get_json(silent=True) or {}
    try:
        data = expense_create_schema.load(json_data, partial=True)
    except ValidationError as err:
        return errors_response(flatten_errors(err.messages), 422)

    if "category_id" in data:
        category = db.session.get(Category, data["category_id"])
        if not _category_accessible(category, user):
            return errors_response(["Invalid category."], 422)
        expense.category_id = category.id
    if "title" in data:
        expense.title = data["title"]
    if "amount" in data:
        expense.amount = data["amount"]
    if "date" in data:
        expense.date = data["date"]

    db.session.commit()
    return jsonify(expense_schema.dump(expense)), 200


@expenses_bp.route("/expenses/<int:expense_id>", methods=["DELETE"])
@jwt_required()
def delete_expense(expense_id):
    user = get_current_user()
    expense = db.session.get(Expense, expense_id)
    if expense is None:
        return errors_response(["Expense not found."], 404)
    if expense.user_id != user.id:
        return errors_response(["You do not have permission to delete this expense."], 403)

    db.session.delete(expense)
    db.session.commit()
    return "", 204
