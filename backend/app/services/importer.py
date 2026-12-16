"""Importação em lote de XMLs (XML individual, múltiplos, ZIP)."""
from flask import current_app

from ..extensions import db
from ..models import ImportLog, Invoice, InvoiceItem, Product, Supplier
from ..xml_parser import (NFeParseError, ZipLimits, ZipSecurityError, is_event_xml, iter_zip_xml,
                          parse_cancel_event, parse_nfe_xml)


def _limits():
    c = current_app.config
    return ZipLimits(c["MAX_ZIP_FILES"], c["MAX_ZIP_UNCOMPRESSED_MB"] * 1024 * 1024, c["MAX_XML_BYTES"], c["MAX_ZIP_RATIO"])


def _log(company, user, fname, result, msg, chave=None):
    db.session.add(ImportLog(company_id=company.id, user_id=user.id, filename=(fname or "")[:300], result=result,
                             message=(msg or "")[:500], chave=chave))
    return {"arquivo": fname, "resultado": result, "mensagem": msg, "chave": chave}


def _store(company, user, fname, content: bytes):
    if len(content) > current_app.config["MAX_XML_BYTES"]:
        return _log(company, user, fname, "ERRO", "XML excede o tamanho máximo permitido")
    try:
        if is_event_xml(content):
            chave = parse_cancel_event(content)
            if chave:
                inv = Invoice.query.filter_by(company_id=company.id, chave=chave).first()
                if inv:
                    inv.cancelada = True
                return _log(company, user, fname, "CANCELAMENTO", "Evento de cancelamento homologado registrado", chave)
            return _log(company, user, fname, "IGNORADO", "Evento que não é cancelamento")
        d = parse_nfe_xml(content)
    except NFeParseError as e:
        return _log(company, user, fname, "ERRO", str(e))
    if (d["dest_cnpj"] or "") != company.cnpj:
        return _log(company, user, fname, "ERRO", "Destinatário da NF-e diferente da empresa selecionada", d["chave"])
    if Invoice.query.filter_by(company_id=company.id, chave=d["chave"]).first():
        return _log(company, user, fname, "DUPLICADO", "NF-e já importada", d["chave"])
    sup = Supplier.query.filter_by(company_id=company.id, cnpj=d["emit_cnpj"]).first()
    if not sup:
        sup = Supplier(company_id=company.id, cnpj=d["emit_cnpj"], razao_social=d["emit_nome"], uf=d["emit_uf"])
        db.session.add(sup)
        db.session.flush()
    items = d.pop("items")
    inv = Invoice(company_id=company.id, supplier_id=sup.id, **d)
    db.session.add(inv)
    db.session.flush()
    for it in items:
        db.session.add(InvoiceItem(invoice_id=inv.id, company_id=company.id, **it))
        if it["codigo"] and not Product.query.filter_by(company_id=company.id, supplier_cnpj=d["emit_cnpj"], codigo=it["codigo"]).first():
            db.session.add(Product(company_id=company.id, supplier_cnpj=d["emit_cnpj"], codigo=it["codigo"],
                                   descricao=it["descricao"], ncm=it["ncm"], cest=it["cest"]))
    msg = "Importada" + (" (NF-e com protocolo de cancelamento)" if inv.cancelada else "")
    return _log(company, user, fname, "OK", msg, d["chave"])


def import_files(company, user, files):
    """files: lista de (nome, bytes). Retorna lista de resultados por arquivo."""
    results = []
    for name, data in files:
        lname = (name or "").lower()
        try:
            if lname.endswith(".zip"):
                for inner, content in iter_zip_xml(data, _limits()):
                    if content is None:
                        results.append(_log(company, user, f"{name}:{inner}", "IGNORADO", "Arquivo não-XML ignorado"))
                    elif isinstance(content, Exception):
                        results.append(_log(company, user, f"{name}:{inner}", "ERRO", str(content)))
                    else:
                        results.append(_store(company, user, f"{name}:{inner}", content))
                        db.session.flush()
            elif lname.endswith(".xml"):
                results.append(_store(company, user, name, data))
                db.session.flush()
            else:
                results.append(_log(company, user, name, "ERRO", "Extensão não suportada (use .xml ou .zip)"))
        except ZipSecurityError as e:
            results.append(_log(company, user, name, "ERRO", f"ZIP rejeitado: {e}"))
    db.session.commit()
    return results
