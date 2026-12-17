import logging

from flask import Flask, jsonify

from config import Config
from .extensions import cors, db, migrate


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    db.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
                  allow_headers=["Authorization", "Content-Type"], supports_credentials=False)

    from .routes import register_blueprints
    register_blueprints(app)

    @app.after_request
    def secure_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store"
        if app.config["ENV_NAME"] == "production":
            resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return resp

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="Upload excede o limite permitido"), 413

    @app.errorhandler(404)
    def nf(_):
        return jsonify(error="Recurso não encontrado"), 404

    @app.errorhandler(500)
    def err(e):
        app.logger.exception("Erro interno")
        return jsonify(error="Erro interno do servidor"), 500

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    with app.app_context():
        import os
        if not os.environ.get("SKIP_CREATE_ALL") and (app.config.get("TESTING") or app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite")):
            db.create_all()
        from .services.seed import seed_legal_references
        from .services.base_autopecas import seed_base_autopecas
        from .services.migracao_ncm import migrar_para_ncm
        from .services.schema import upgrade_schema
        try:
            upgrade_schema()  # colunas novas em bancos já existentes no navegador (sem migrations no Pyodide)
            seed_legal_references()
            if not app.config.get("TESTING"):
                seed_base_autopecas()
                migrar_para_ncm()  # uma vez por banco: cadastro por par de UFs → tabela única por NCM/CEST
        except Exception:  # tabelas ainda não migradas (primeiro deploy)
            db.session.rollback()
    return app
