import re

from flask import Blueprint, current_app, g, jsonify, request
from pydantic import BaseModel, Field, ValidationError, field_validator

from ..extensions import db
from ..models import User
from ..utils.auth import auth_required, make_token

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


class RegisterIn(BaseModel):
    email: str = Field(max_length=160)
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        v = v.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("e-mail inválido")
        return v


@bp.post("/register")
def register():
    first = User.query.count() == 0
    if not first and not current_app.config["ALLOW_REGISTRATION"]:
        return jsonify(error="Cadastro desabilitado"), 403
    try:
        d = RegisterIn(**(request.get_json(silent=True) or {}))
    except ValidationError as e:
        return jsonify(error="Dados inválidos", detalhes=[x["msg"] for x in e.errors()]), 400
    if User.query.filter_by(email=d.email).first():
        return jsonify(error="E-mail já cadastrado"), 409
    u = User(email=d.email, name=d.name, role="admin" if first else "analyst")
    u.set_password(d.password)
    db.session.add(u)
    db.session.commit()
    return jsonify(token=make_token(u), user=_u(u)), 201


@bp.post("/login")
def login():
    d = request.get_json(silent=True) or {}
    u = User.query.filter_by(email=str(d.get("email", "")).strip().lower()).first()
    if not u or not u.active or not u.check_password(str(d.get("password", ""))):
        return jsonify(error="Credenciais inválidas"), 401
    return jsonify(token=make_token(u), user=_u(u))


@bp.get("/me")
@auth_required
def me():
    return jsonify(user=_u(g.user))


def _u(u):
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role}
