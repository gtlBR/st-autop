import re

from flask import Blueprint, g, jsonify, request
from typing import Optional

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


UFS = {"AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN",
       "RS", "RO", "RR", "SC", "SP", "SE", "TO"}
REGIMES = {"SIMPLES_NACIONAL": "Simples Nacional", "MEI": "MEI", "LUCRO_PRESUMIDO": "Lucro Presumido", "LUCRO_REAL": "Lucro Real"}
CAMPOS_TEXTO = ("nome_fantasia", "inscricao_estadual", "logradouro", "numero", "complemento", "bairro", "municipio",
                "situacao_cadastral", "cnae_principal", "porte")


class CompanyIn(BaseModel):
    cnpj: str
    razao_social: str = Field(min_length=2, max_length=200)
    regime: str = "LUCRO_REAL"
    uf: str = "PR"
    nome_fantasia: Optional[str] = Field(default=None, max_length=200)
    inscricao_estadual: Optional[str] = Field(default=None, max_length=20)
    logradouro: Optional[str] = Field(default=None, max_length=200)
    numero: Optional[str] = Field(default=None, max_length=20)
    complemento: Optional[str] = Field(default=None, max_length=120)
    bairro: Optional[str] = Field(default=None, max_length=120)
    municipio: Optional[str] = Field(default=None, max_length=120)
    cep: Optional[str] = None
    telefone: Optional[str] = None
    email: Optional[str] = Field(default=None, max_length=160)
    situacao_cadastral: Optional[str] = Field(default=None, max_length=60)
    cnae_principal: Optional[str] = Field(default=None, max_length=200)
    porte: Optional[str] = Field(default=None, max_length=60)

    @field_validator("cnpj")
    @classmethod
    def _c(cls, v):
        v = re.sub(r"\D", "", v)
        if not valid_cnpj(v):
            raise ValueError("CNPJ inválido (confira os dígitos verificadores)")
        return v

    @field_validator("regime")
    @classmethod
    def _r(cls, v):
        if v not in REGIMES:
            raise ValueError("Regime deve ser Simples Nacional, MEI, Lucro Presumido ou Lucro Real")
        return v

    @field_validator("uf")
    @classmethod
    def _uf(cls, v):
        v = (v or "").strip().upper()
        if v not in UFS:
            raise ValueError("UF inválida")
        return v

    @field_validator("cep")
    @classmethod
    def _cep(cls, v):
        v = re.sub(r"\D", "", v or "")
        if v and len(v) != 8:
            raise ValueError("CEP deve ter 8 dígitos")
        return v or None

    @field_validator("telefone")
    @classmethod
    def _tel(cls, v):
        v = re.sub(r"\D", "", v or "")
        if v and len(v) not in (10, 11):
            raise ValueError("Telefone deve ter DDD + 8 ou 9 dígitos")
        return v or None

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        v = (v or "").strip()
        if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("E-mail inválido")
        return v or None

    @field_validator(*CAMPOS_TEXTO)
    @classmethod
    def _txt(cls, v):
        v = (v or "").strip()
        return v or None


def ser(c):
    d = {"id": c.id, "cnpj": c.cnpj, "razao_social": c.razao_social, "uf": c.uf, "regime": c.regime,
         "regime_nome": REGIMES.get(c.regime, c.regime), "cep": c.cep, "telefone": c.telefone, "email": c.email}
    d.update({k: getattr(c, k) for k in CAMPOS_TEXTO})
    return d


def _aplicar(c, d: CompanyIn):
    c.razao_social, c.regime, c.uf = d.razao_social.strip(), d.regime, d.uf
    for k in CAMPOS_TEXTO + ("cep", "telefone", "email"):
        setattr(c, k, getattr(d, k))


def _erro(e: ValidationError):
    campos = {}
    for x in e.errors():
        campo = x["loc"][0] if x.get("loc") else "geral"
        campos[campo] = x["msg"].replace("Value error, ", "")
    return jsonify(error="Dados inválidos", detalhes=list(campos.values()), campos=campos), 400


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
        return _erro(e)
    c = Company.query.filter_by(cnpj=d.cnpj).first()
    if c:
        if c in g.user.companies:
            return jsonify(error="Empresa já vinculada ao usuário"), 409
        return jsonify(error="CNPJ já cadastrado por outro usuário"), 409  # não vaza dados da empresa
    c = Company(cnpj=d.cnpj)
    _aplicar(c, d)
    c.users.append(g.user)
    db.session.add(c)
    db.session.commit()
    return jsonify(ser(c)), 201


@bp.get("/<int:company_id>")
@company_required
def get_company(company_id):
    return jsonify(ser(g.company))


@bp.put("/<int:company_id>")
@company_required
def update_company(company_id):
    body = request.get_json(silent=True) or {}
    body["cnpj"] = g.company.cnpj  # o CNPJ identifica a empresa e não muda
    try:
        d = CompanyIn(**body)
    except ValidationError as e:
        return _erro(e)
    _aplicar(g.company, d)
    db.session.commit()
    return jsonify(ser(g.company))
