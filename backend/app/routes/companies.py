import re

from flask import Blueprint, g, jsonify, request
from pydantic import BaseModel, Field, ValidationError, field_validator

from ..extensions import db
from ..models import Company
from ..utils.auth import auth_required, company_required

bp = Blueprint("companies", __name__, url_prefix="/api/companies")


def valid_cnpj(c: str) -> bool:
    if not re.fullmatch(r"\d{14}", c) or len(set(c)) == 1:
        return False
    def dv(base):
        pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] if len(base) == 12 else [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        r = sum(int(a) * b for a, b in zip(base, pesos)) % 11
        return "0" if r < 2 else str(11 - r)
    return c[12] == dv(c[:12]) and c[13] == dv(c[:13])


class CompanyIn(BaseModel):
    cnpj: str
    razao_social: str = Field(min_length=2, max_length=200)
    regime: str = "LUCRO_REAL"

    @field_validator("cnpj")
    @classmethod
    def _c(cls, v):
        v = re.sub(r"\D", "", v)
        if not valid_cnpj(v):
            raise ValueError("CNPJ inválido")
        return v

    @field_validator("regime")
    @classmethod
    def _r(cls, v):
        if v not in ("LUCRO_REAL", "LUCRO_PRESUMIDO"):
            raise ValueError("regime deve ser LUCRO_REAL ou LUCRO_PRESUMIDO")
        return v


def ser(c):
    return {"id": c.id, "cnpj": c.cnpj, "razao_social": c.razao_social, "uf": c.uf, "regime": c.regime}


@bp.get("")
@auth_required
def list_companies():
    return jsonify([ser(c) for c in g.user.companies])


@bp.post("")
@auth_required
def create_company():
    try:
        d = CompanyIn(**(request.get_json(silent=True) or {}))
    except ValidationError as e:
        return jsonify(error="Dados inválidos", detalhes=[x["msg"] for x in e.errors()]), 400
    c = Company.query.filter_by(cnpj=d.cnpj).first()
    if c:
        if c in g.user.companies:
            return jsonify(error="Empresa já vinculada ao usuário"), 409
        return jsonify(error="CNPJ já cadastrado por outro usuário"), 409  # não vaza dados da empresa
    c = Company(cnpj=d.cnpj, razao_social=d.razao_social, regime=d.regime, uf="PR")
    c.users.append(g.user)
    db.session.add(c)
    db.session.commit()
    return jsonify(ser(c)), 201


@bp.get("/<int:company_id>")
@company_required
def get_company(company_id):
    return jsonify(ser(g.company))
