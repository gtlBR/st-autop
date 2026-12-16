# Arquitetura

- **Frontend estático** (GitHub Pages): HTML + Bootstrap 5 + Chart.js. Todo dado dinâmico é escapado (`esc()`), CSP no `index.html`.
- **Backend no navegador**: `frontend/js/api.js` carrega o Pyodide (Python em WebAssembly), instala as dependências puras do PyPI, abre `py/backend.zip` (o código de `backend/`) e chama o Flask pelo cliente de teste do Werkzeug (`frontend/py/bridge.py`), sem rede. O banco é SQLite gravado no IndexedDB do navegador. Um usuário local administrador é criado automaticamente (sem senha). Flask-Migrate e Flask-CORS são substituídos por módulos vazios no navegador. O pandas só é baixado quando se importa a planilha do cadastro tributário.
- **Backend Flask** (código-fonte em `backend/`, também roda como servidor se um dia for preciso): blueprints `auth`, `companies`, `invoices`, `tax`, `reports`. Autenticação JWT Bearer (sem cookies ⇒ sem CSRF clássico). SQLAlchemy (SQLite em dev, PostgreSQL em produção), Flask-Migrate.
- **Motor tributário** `app/tax_engine/engine.py`: puro Python/Decimal, sem Flask/DB. Funções independentes: `classify_item` (enquadramento + vigência), `calculate_item` (base, MVA, dedução, memória), `mva_ajustada`, `aliquota_interestadual_legal`.
- **Leitor XML** `app/xml_parser`: lxml com entidades/DTD/rede desabilitados + bloqueio de DOCTYPE/ENTITY; valida chave (módulo 11); ZIP em memória com limites (nº de arquivos, bytes, razão de compressão).
- **Auditoria** `app/validators/audit.py`: gera ocorrências e status VERDE/AMARELO/VERMELHO/CINZA/AZUL.
- **Relatórios** `app/reports`: Excel (openpyxl, com proteção contra injeção de fórmula) e PDF (ReportLab).

## Modelo de dados
`users`, `companies` (N:N via `user_companies`), `suppliers`, `invoices`, `invoice_items`, `products`, `tax_classifications` (NCM/CEST/descrição/situação), `tax_parameters` (MVA, alíquotas, flags, vigência, validação, versão), `tax_parameter_history`, `legal_references`, `calculation_versions` (hash dos parâmetros), `tax_calculations` (memória JSON imutável, `is_current`), `audit_occurrences`, `import_logs`.

## Decisões
- **Parâmetros fora do código**: o código só contém a *estrutura* do cálculo; percentuais vêm do cadastro com vigência e flag de validação jurídica.
- **Imutabilidade**: cada apuração gera novos `tax_calculations`; anteriores ficam `is_current=false`. A memória guarda os parâmetros usados.
- **Isolamento por empresa**: toda rota `/api/companies/<id>/…` passa por `company_required`; consultas filtram por `company_id`.
- **ST destacado**: não é somado como devido pelo destinatário (evita duplicidade).
- **Extensibilidade**: `uf_origem/uf_destino` e `modalidade` no parâmetro permitem outros estados/segmentos; `legal_references` e `calculation_versions` suportam novas regras; parser isolado permite CT-e/SPED.

## Segurança implementada
Hash PBKDF2-SHA256 (600k), JWT 8h, ORM parametrizado (SQL injection), escape no frontend (XSS), CORS por lista, limite de upload (50 MB), limites de XML/ZIP, headers de segurança, HSTS em produção, validação Pydantic, logs de importação, nenhum certificado/senha de cliente armazenado, nenhum XML enviado a serviços externos.
Não implementado: rate-limit de login, MFA, antivírus de upload (ver DEPLOY.md para recomendações).
