"""Modelos relacionais do ST AutoPR."""
from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db


def _now():
    return datetime.now(timezone.utc)


user_companies = db.Table(
    "user_companies",
    db.Column("user_id", db.Integer, db.ForeignKey("users.id"), primary_key=True),
    db.Column("company_id", db.Integer, db.ForeignKey("companies.id"), primary_key=True),
)


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="analyst")  # admin | analyst
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=_now)
    companies = db.relationship("Company", secondary=user_companies, back_populates="users")

    def set_password(self, pw: str):
        self.password_hash = generate_password_hash(pw, method="pbkdf2:sha256:600000")

    def check_password(self, pw: str) -> bool:
        return check_password_hash(self.password_hash, pw)


class Company(db.Model):
    __tablename__ = "companies"
    id = db.Column(db.Integer, primary_key=True)
    cnpj = db.Column(db.String(14), unique=True, nullable=False, index=True)
    razao_social = db.Column(db.String(200), nullable=False)
    uf = db.Column(db.String(2), nullable=False, default="PR")
    regime = db.Column(db.String(20), nullable=False, default="LUCRO_REAL")  # SIMPLES_NACIONAL | MEI | LUCRO_PRESUMIDO | LUCRO_REAL
    nome_fantasia = db.Column(db.String(200))
    inscricao_estadual = db.Column(db.String(20))
    logradouro = db.Column(db.String(200))
    numero = db.Column(db.String(20))
    complemento = db.Column(db.String(120))
    bairro = db.Column(db.String(120))
    municipio = db.Column(db.String(120))
    cep = db.Column(db.String(8))
    telefone = db.Column(db.String(20))
    email = db.Column(db.String(160))
    situacao_cadastral = db.Column(db.String(60))
    cnae_principal = db.Column(db.String(200))
    porte = db.Column(db.String(60))
    created_at = db.Column(db.DateTime(timezone=True), default=_now)
    users = db.relationship("User", secondary=user_companies, back_populates="companies")


class Supplier(db.Model):
    __tablename__ = "suppliers"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    cnpj = db.Column(db.String(14), nullable=False)
    razao_social = db.Column(db.String(200))
    uf = db.Column(db.String(2))
    __table_args__ = (db.UniqueConstraint("company_id", "cnpj"),)


class Invoice(db.Model):
    __tablename__ = "invoices"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False)
    chave = db.Column(db.String(44), nullable=False)
    numero = db.Column(db.String(12))
    serie = db.Column(db.String(4))
    data_emissao = db.Column(db.Date)
    data_entrada = db.Column(db.Date)
    emit_cnpj = db.Column(db.String(14))
    emit_nome = db.Column(db.String(200))
    emit_uf = db.Column(db.String(2))
    emit_crt = db.Column(db.String(1))  # 1 = Simples Nacional, 2 = Simples (excesso de sublimite), 3 = regime normal
    dest_cnpj = db.Column(db.String(14))
    dest_nome = db.Column(db.String(200))
    dest_uf = db.Column(db.String(2))
    cfop_predominante = db.Column(db.String(4))
    natureza_operacao = db.Column(db.String(200))
    v_prod = db.Column(db.Numeric(18, 2), default=0)
    v_nf = db.Column(db.Numeric(18, 2), default=0)
    v_frete = db.Column(db.Numeric(18, 2), default=0)
    v_seg = db.Column(db.Numeric(18, 2), default=0)
    v_outro = db.Column(db.Numeric(18, 2), default=0)
    v_ipi = db.Column(db.Numeric(18, 2), default=0)
    v_icms = db.Column(db.Numeric(18, 2), default=0)
    v_icms_st = db.Column(db.Numeric(18, 2), default=0)
    protocolo_cstat = db.Column(db.String(4))
    cancelada = db.Column(db.Boolean, default=False, nullable=False)
    status = db.Column(db.String(20), default="IMPORTADA")  # IMPORTADA | APURADA
    xml_sha256 = db.Column(db.String(64))
    created_at = db.Column(db.DateTime(timezone=True), default=_now)
    supplier = db.relationship("Supplier")
    items = db.relationship("InvoiceItem", back_populates="invoice", cascade="all, delete-orphan")
    __table_args__ = (db.UniqueConstraint("company_id", "chave"),)


class InvoiceItem(db.Model):
    __tablename__ = "invoice_items"
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoices.id"), nullable=False, index=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    n_item = db.Column(db.Integer)
    codigo = db.Column(db.String(60))
    descricao = db.Column(db.String(300))
    ncm = db.Column(db.String(8), index=True)
    cest = db.Column(db.String(7))
    cfop = db.Column(db.String(4))
    origem = db.Column(db.String(1))
    cst = db.Column(db.String(3))
    quantidade = db.Column(db.Numeric(18, 4))
    unidade = db.Column(db.String(6))
    v_unit = db.Column(db.Numeric(18, 10))
    v_prod = db.Column(db.Numeric(18, 2), default=0)
    v_desc = db.Column(db.Numeric(18, 2), default=0)
    v_frete = db.Column(db.Numeric(18, 2), default=0)
    v_seg = db.Column(db.Numeric(18, 2), default=0)
    v_outro = db.Column(db.Numeric(18, 2), default=0)
    v_bc_icms = db.Column(db.Numeric(18, 2), default=0)
    p_icms = db.Column(db.Numeric(8, 4), default=0)
    v_icms = db.Column(db.Numeric(18, 2), default=0)
    v_bc_icms_st = db.Column(db.Numeric(18, 2), default=0)
    p_icms_st = db.Column(db.Numeric(8, 4), default=0)
    v_icms_st = db.Column(db.Numeric(18, 2), default=0)
    p_mva_st = db.Column(db.Numeric(10, 4))  # pMVAST informado no XML (quando houver)
    st_retido_anterior = db.Column(db.Boolean, default=False)  # ST lido de vICMSSTRet (CST 60 / CSOSN 500)
    v_ipi = db.Column(db.Numeric(18, 2), default=0)
    frete_rateado = db.Column(db.Boolean, default=False)
    invoice = db.relationship("Invoice", back_populates="items")
    calculations = db.relationship("TaxCalculation", back_populates="item", cascade="all, delete-orphan")


class Product(db.Model):
    """Cadastro de produtos vistos nas importações (por empresa)."""
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    supplier_cnpj = db.Column(db.String(14))
    codigo = db.Column(db.String(60))
    descricao = db.Column(db.String(300))
    ncm = db.Column(db.String(8))
    cest = db.Column(db.String(7))
    __table_args__ = (db.UniqueConstraint("company_id", "supplier_cnpj", "codigo"),)


class LegalReference(db.Model):
    __tablename__ = "legal_references"
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(60), unique=True, nullable=False)
    titulo = db.Column(db.String(250), nullable=False)
    dispositivo = db.Column(db.String(250))
    fonte_url = db.Column(db.String(400))
    vigencia_inicio = db.Column(db.Date)
    vigencia_fim = db.Column(db.Date)
    status_verificacao = db.Column(db.String(30), default="PENDENTE")  # CONFIRMADA | PARCIAL | PENDENTE
    observacao = db.Column(db.Text)


class TaxClassification(db.Model):
    __tablename__ = "tax_classifications"
    id = db.Column(db.Integer, primary_key=True)
    ncm = db.Column(db.String(8), nullable=False, index=True)  # aceita prefixo (ex.: 8708)
    cest = db.Column(db.String(7), index=True)
    descricao_legal = db.Column(db.String(500))
    palavras_chave = db.Column(db.String(500))  # termos (;) que a descrição do item deve conter (ao menos um)
    segmento = db.Column(db.String(80), default="Autopeças")
    item_convenio_142 = db.Column(db.String(30))
    item_anexo_ix = db.Column(db.String(30))
    destinacao = db.Column(db.String(60), default="REVENDA")
    situacao = db.Column(db.String(30), nullable=False, default="PENDENTE")  # CONFIRMADO | PENDENTE | NAO_ENQUADRADO
    excecoes = db.Column(db.Text)
    observacoes = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), default=_now)
    parameters = db.relationship("TaxParameter", back_populates="classification", cascade="all, delete-orphan")


class TaxParameter(db.Model):
    __tablename__ = "tax_parameters"
    id = db.Column(db.Integer, primary_key=True)
    classification_id = db.Column(db.Integer, db.ForeignKey("tax_classifications.id"), nullable=False, index=True)
    # Desde a v2 o cadastro é por NCM/CEST: as UFs vêm da nota no cálculo. As colunas ficam só para o histórico.
    uf_origem = db.Column(db.String(2))
    uf_destino = db.Column(db.String(2))
    mva_original = db.Column(db.Numeric(10, 6))  # fração: 0.7178 = 71,78%
    mva_ajustada = db.Column(db.Numeric(10, 6))  # opcional: valor fixo já publicado
    aliquota_interna = db.Column(db.Numeric(8, 6))
    aliquota_interestadual = db.Column(db.Numeric(8, 6))  # opcional: sobrescreve regra geral
    modalidade = db.Column(db.String(40), nullable=False, default="DESTINATARIO_MVA_AJUSTADA")
    usa_mva_ajustada = db.Column(db.Boolean, default=True)
    ipi_integra_base = db.Column(db.Boolean, default=True)
    deducao_icms = db.Column(db.String(30), default="MENOR_ENTRE_DESTACADO_E_LEGAL")
    legal_reference_id = db.Column(db.Integer, db.ForeignKey("legal_references.id"))
    fundamentacao = db.Column(db.String(500))
    vigencia_inicio = db.Column(db.Date, nullable=False)
    vigencia_fim = db.Column(db.Date)
    validado_juridicamente = db.Column(db.Boolean, default=False, nullable=False)
    versao = db.Column(db.Integer, default=1, nullable=False)
    observacoes = db.Column(db.Text)
    updated_at = db.Column(db.DateTime(timezone=True), default=_now, onupdate=_now)
    classification = db.relationship("TaxClassification", back_populates="parameters")
    legal_reference = db.relationship("LegalReference")


class TaxParameterHistory(db.Model):
    __tablename__ = "tax_parameter_history"
    id = db.Column(db.Integer, primary_key=True)
    parameter_id = db.Column(db.Integer, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(20))
    snapshot = db.Column(db.JSON)
    created_at = db.Column(db.DateTime(timezone=True), default=_now)


class CalculationVersion(db.Model):
    """Versão (snapshot hash) do conjunto de parâmetros utilizado em uma apuração."""
    __tablename__ = "calculation_versions"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    engine_version = db.Column(db.String(20))
    params_hash = db.Column(db.String(64))
    n_items = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime(timezone=True), default=_now)


class TaxCalculation(db.Model):
    __tablename__ = "tax_calculations"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("invoice_items.id"), nullable=False, index=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    version_id = db.Column(db.Integer, db.ForeignKey("calculation_versions.id"))
    is_current = db.Column(db.Boolean, default=True, nullable=False)
    status = db.Column(db.String(10), nullable=False)  # VERDE AMARELO VERMELHO CINZA AZUL
    classificacao = db.Column(db.String(30))  # CONFIRMADO | PENDENTE | NAO_LOCALIZADO | NAO_ENQUADRADO
    modalidade = db.Column(db.String(40))
    definitivo = db.Column(db.Boolean, default=False, nullable=False)
    base_origem = db.Column(db.Numeric(18, 2))
    mva_utilizada = db.Column(db.Numeric(12, 8))
    aliquota_interna = db.Column(db.Numeric(8, 6))
    aliquota_interestadual = db.Column(db.Numeric(8, 6))
    base_st = db.Column(db.Numeric(18, 2))
    icms_proprio = db.Column(db.Numeric(18, 2))
    icms_st = db.Column(db.Numeric(18, 2))
    memoria = db.Column(db.JSON)  # memória de cálculo completa e imutável (snapshot dos parâmetros)
    created_at = db.Column(db.DateTime(timezone=True), default=_now)
    item = db.relationship("InvoiceItem", back_populates="calculations")
    occurrences = db.relationship("AuditOccurrence", back_populates="calculation", cascade="all, delete-orphan")


class AuditOccurrence(db.Model):
    __tablename__ = "audit_occurrences"
    id = db.Column(db.Integer, primary_key=True)
    calculation_id = db.Column(db.Integer, db.ForeignKey("tax_calculations.id"), nullable=False, index=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    codigo = db.Column(db.String(40), nullable=False)
    severidade = db.Column(db.String(10), nullable=False)  # VERMELHO | AMARELO | AZUL | CINZA
    mensagem = db.Column(db.String(500))
    calculation = db.relationship("TaxCalculation", back_populates="occurrences")


class AppSetting(db.Model):
    """Registros internos do sistema (ex.: relatório da migração do cadastro para NCM)."""
    __tablename__ = "app_settings"
    key = db.Column(db.String(60), primary_key=True)
    value = db.Column(db.JSON)
    updated_at = db.Column(db.DateTime(timezone=True), default=_now, onupdate=_now)


class ImportLog(db.Model):
    __tablename__ = "import_logs"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    filename = db.Column(db.String(300))
    result = db.Column(db.String(20))  # OK | DUPLICADO | ERRO | IGNORADO | CANCELAMENTO
    message = db.Column(db.String(500))
    chave = db.Column(db.String(44))
    created_at = db.Column(db.DateTime(timezone=True), default=_now)


class GuiaRegistro(db.Model):
    """Registro LOCAL de uma guia que o próprio usuário gerou no portal oficial (o ST AutoPR não gera guias)."""
    __tablename__ = "guias_registradas"
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, index=True)
    escopo = db.Column(db.String(10), nullable=False)  # PERIODO | OPERACAO
    competencia = db.Column(db.String(7), index=True)  # AAAA-MM (escopo PERIODO)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoices.id", ondelete="CASCADE"), index=True)  # escopo OPERACAO
    nf_numero = db.Column(db.String(12))
    nf_chave = db.Column(db.String(44))
    tipo = db.Column(db.String(6), nullable=False)  # GR-PR | GNRE
    codigo_receita = db.Column(db.String(20))
    numero = db.Column(db.String(60))
    data_emissao = db.Column(db.Date)
    vencimento = db.Column(db.Date)
    valor = db.Column(db.Numeric(18, 2), nullable=False)
    valor_calculado = db.Column(db.Numeric(18, 2))
    valor_alterado = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=_now)
