from marshmallow import Schema, fields, validate, validates_schema, ValidationError


class UserSchema(Schema):
    """Serializes a User for responses. password_hash is never a field
    here -- it structurally cannot leak, because it was never listed."""
    id = fields.Int(dump_only=True)
    username = fields.Str(dump_only=True)
    created_at = fields.DateTime(dump_only=True)


class SignupSchema(Schema):
    username = fields.Str(required=True, validate=validate.Length(min=3, max=80))
    password = fields.Str(required=True, load_only=True, validate=validate.Length(min=8))
    password_confirmation = fields.Str(required=True, load_only=True)

    @validates_schema
    def validate_passwords_match(self, data, **kwargs):
        if data.get("password") != data.get("password_confirmation"):
            raise ValidationError({"password_confirmation": ["Passwords do not match."]})


class LoginSchema(Schema):
    username = fields.Str(required=True)
    password = fields.Str(required=True, load_only=True)


class CategorySchema(Schema):
    id = fields.Int(dump_only=True)
    name = fields.Str(dump_only=True)
    color = fields.Str(dump_only=True, allow_none=True)
    user_id = fields.Int(dump_only=True, allow_none=True)
    is_default = fields.Method("get_is_default", dump_only=True)
    created_at = fields.DateTime(dump_only=True)

    def get_is_default(self, obj):
        return obj.user_id is None


class CategoryCreateSchema(Schema):
    name = fields.Str(required=True, validate=validate.Length(min=1, max=50))
    color = fields.Str(
        required=False,
        allow_none=True,
        validate=validate.Regexp(
            r"^#[0-9A-Fa-f]{6}$", error="color must be a hex code like #1D9E75"
        ),
    )


class ExpenseSchema(Schema):
    id = fields.Int(dump_only=True)
    title = fields.Str(dump_only=True)
    amount = fields.Decimal(as_string=True, dump_only=True)
    date = fields.Date(dump_only=True)
    category_id = fields.Int(dump_only=True)
    user_id = fields.Int(dump_only=True)
    created_at = fields.DateTime(dump_only=True)


class ExpenseCreateSchema(Schema):
    title = fields.Str(required=True, validate=validate.Length(min=1, max=120))
    amount = fields.Decimal(required=True, places=2, validate=validate.Range(min=0.01))
    date = fields.Date(required=True)
    category_id = fields.Int(required=True)
