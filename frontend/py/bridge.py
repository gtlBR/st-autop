"""Ponte entre o navegador e o backend Flask do ST AutoPR rodando no Pyodide.

O mesmo código do backend (motor tributário, leitor de XML, auditoria, relatórios) roda
dentro do navegador. As chamadas que antes iam para a API no servidor são entregues ao
Flask pelo cliente de teste do Werkzeug, sem rede. Os dados ficam num SQLite gravado no
armazenamento do próprio navegador (IndexedDB).
"""
import io
import os
import sys
import types


def _stub_modules():
    """Flask-Migrate e Flask-CORS só fazem sentido com servidor; aqui viram módulos vazios."""
    if "flask_migrate" not in sys.modules:
        try:
            import flask_migrate  # noqa: F401
        except ImportError:
            m = types.ModuleType("flask_migrate")

            class Migrate:
                def __init__(self, *a, **kw):
                    pass

                def init_app(self, *a, **kw):
                    pass

            m.Migrate = Migrate
            sys.modules["flask_migrate"] = m
    if "flask_cors" not in sys.modules:
        try:
            import flask_cors  # noqa: F401
        except ImportError:
            m = types.ModuleType("flask_cors")

            class CORS:
                def __init__(self, *a, **kw):
                    pass

                def init_app(self, *a, **kw):
                    pass

            m.CORS = CORS
            sys.modules["flask_cors"] = m


_state = {}


def start(db_path: str):
    """Cria o app Flask com SQLite em db_path e garante o usuário local (administrador)."""
    _stub_modules()
    os.environ["DATABASE_URL"] = "sqlite:///" + db_path
    os.environ["APP_ENV"] = "browser"
    os.environ["ALLOW_REGISTRATION"] = "false"
    os.environ["JWT_EXPIRES_HOURS"] = "87600"
    from app import create_app
    from app.extensions import db
    from app.models import User
    from app.utils.auth import make_token

    app = create_app()
    with app.app_context():
        user = User.query.filter_by(email="local@st-autopr.local").first()
        if user is None:
            user = User(email="local@st-autopr.local", name="Usuário local", role="admin")
            # Sem senha: no navegador não há login, os dados são só deste aparelho.
            user.password_hash = "!sem-senha"
            db.session.add(user)
            db.session.commit()
        token = make_token(user)
        info = {"id": user.id, "name": user.name, "role": user.role}
    _state.update(app=app, client=app.test_client(), token=token)
    return info


def request(method: str, path: str, json_body=None, files=None):
    """Executa uma requisição no Flask. files = lista de [campo, nome_arquivo, bytes]."""
    client = _state["client"]
    headers = {"Authorization": "Bearer " + _state["token"]}
    if files:
        data = {}
        for field, name, content in files:
            data.setdefault(str(field), []).append((io.BytesIO(bytes(content)), str(name)))
        resp = client.open(path, method=method, headers=headers, data=data, content_type="multipart/form-data")
    elif json_body is not None:
        resp = client.open(path, method=method, headers=headers, data=json_body, content_type="application/json")
    else:
        resp = client.open(path, method=method, headers=headers)
    disposition = resp.headers.get("Content-Disposition", "")
    return [resp.status_code, resp.headers.get("Content-Type", ""), disposition, resp.get_data()]


def close_db():
    """Fecha as conexões do SQLite (antes de restaurar um backup)."""
    app = _state.get("app")
    if app is not None:
        from app.extensions import db
        with app.app_context():
            db.session.remove()
            db.engine.dispose()
