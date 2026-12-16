import pytest

from app import create_app
from app.extensions import db
from config import TestConfig


@pytest.fixture()
def app():
    a = create_app(TestConfig)
    with a.app_context():
        db.drop_all()
        db.create_all()
        from app.services.seed import seed_legal_references
        seed_legal_references()
        yield a
        db.session.remove()


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, email="admin@teste.com", pw="senha-forte-123"):
    r = client.post("/api/auth/register", json={"email": email, "name": "Analista Teste", "password": pw})
    assert r.status_code == 201, r.data
    return {"Authorization": "Bearer " + r.get_json()["token"]}


@pytest.fixture()
def auth(client):
    return register(client)


@pytest.fixture()
def company(client, auth):
    r = client.post("/api/companies", json={"cnpj": "11.222.333/0001-81", "razao_social": "EMPRESA TESTE PR LTDA", "regime": "LUCRO_REAL"}, headers=auth)
    assert r.status_code == 201, r.data
    return r.get_json()
