"""Autenticação JWT (Bearer) e controle de acesso por empresa."""
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import current_app, g, jsonify, request

from ..extensions import db


def make_token(user) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=current_app.config["JWT_EXPIRES_HOURS"])
    return jwt.encode({"sub": str(user.id), "exp": exp}, current_app.config["SECRET_KEY"], algorithm="HS256")


def auth_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        from ..models import User
        h = request.headers.get("Authorization", "")
        if not h.startswith("Bearer "):
            return jsonify(error="Não autenticado"), 401
        try:
            data = jwt.decode(h[7:], current_app.config["SECRET_KEY"], algorithms=["HS256"])
            user = db.session.get(User, int(data["sub"]))
        except Exception:
            return jsonify(error="Token inválido ou expirado"), 401
        if not user or not user.active:
            return jsonify(error="Usuário inativo"), 401
        g.user = user
        return fn(*a, **kw)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    @auth_required
    def wrapper(*a, **kw):
        if g.user.role != "admin":
            return jsonify(error="Requer perfil administrador"), 403
        return fn(*a, **kw)
    return wrapper


def company_required(fn):
    """Garante que o usuário pertence à empresa da rota (isolamento de dados)."""
    @wraps(fn)
    @auth_required
    def wrapper(company_id, *a, **kw):
        from ..models import Company
        c = db.session.get(Company, company_id)
        if not c or c not in g.user.companies:
            return jsonify(error="Empresa não encontrada"), 404
        g.company = c
        return fn(company_id, *a, **kw)
    return wrapper
