def register_blueprints(app):
    from .auth import bp as auth_bp
    from .companies import bp as comp_bp
    from .invoices import bp as inv_bp
    from .tax import bp as tax_bp
    from .reports_routes import bp as rep_bp
    from .guias import bp as guias_bp
    for b in (auth_bp, comp_bp, inv_bp, tax_bp, rep_bp, guias_bp):
        app.register_blueprint(b)
