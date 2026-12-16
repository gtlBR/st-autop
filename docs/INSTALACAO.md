# Instalação local
Requisitos: Python 3.12+ (testado também em 3.13).
```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # opcional; ou exporte as variáveis abaixo
python run.py          # SQLite: backend/instance ou ./st_autopr_dev.db
python -m pytest -q
```
Site (backend rodando no navegador): `bash scripts/build_site.sh && cd _site && python3 -m http.server 8080` e abra http://localhost:8080. Precisa de internet para baixar o Pyodide e as bibliotecas na primeira vez.

Variáveis: `SECRET_KEY` (obrigatória em produção), `DATABASE_URL`, `CORS_ORIGINS`, `ALLOW_REGISTRATION`, `MAX_UPLOAD_MB`, `MAX_XML_KB`, `MAX_ZIP_FILES`, `MAX_ZIP_UNCOMPRESSED_MB`, `MAX_ZIP_RATIO`, `JWT_EXPIRES_HOURS`, `APP_ENV=production`.

PostgreSQL local: `DATABASE_URL=postgresql://user:pass@localhost/stautopr FLASK_APP=run.py flask db upgrade`.
