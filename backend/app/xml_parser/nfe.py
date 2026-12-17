"""Leitor seguro de NF-e (modelo 55). Sem XXE: DTD/entidades/rede desabilitados."""
import hashlib
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from lxml import etree

NS = {"n": "http://www.portalfiscal.inf.br/nfe"}
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, dtd_validation=False,
                          huge_tree=False, remove_comments=True, remove_pis=True)
CENT = Decimal("0.01")


class NFeParseError(Exception):
    pass


def _parse(xml_bytes: bytes):
    if b"<!DOCTYPE" in xml_bytes[:4096].upper() or b"<!ENTITY" in xml_bytes.upper():
        raise NFeParseError("XML contém DOCTYPE/ENTITY (bloqueado por segurança)")
    try:
        return etree.fromstring(xml_bytes, _PARSER)
    except etree.XMLSyntaxError as e:
        raise NFeParseError(f"XML malformado: {e}") from e


def _t(node, path, default=None):
    if node is None:
        return default
    r = node.find(path, NS)
    return r.text.strip() if r is not None and r.text else default


def _d(node, path, default="0"):
    v = _t(node, path)
    try:
        return Decimal(v) if v not in (None, "") else Decimal(default)
    except InvalidOperation:
        raise NFeParseError(f"Valor numérico inválido em {path}: {v!r}")


def _date(v):
    if not v:
        return None
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).date() if "T" in v else date.fromisoformat(v)
    except ValueError:
        return None


def valid_chave(chave: str) -> bool:
    """Valida DV (módulo 11) da chave de acesso de 44 dígitos."""
    if not re.fullmatch(r"\d{44}", chave or ""):
        return False
    pesos, soma = 2, 0
    for ch in reversed(chave[:43]):
        soma += int(ch) * pesos
        pesos = 2 if pesos == 9 else pesos + 1
    r = soma % 11
    dv = 0 if r in (0, 1) else 11 - r
    return dv == int(chave[43])


def is_event_xml(xml_bytes: bytes) -> bool:
    try:
        root = _parse(xml_bytes)
    except NFeParseError:
        return False
    return etree.QName(root).localname in ("procEventoNFe", "evento")


def parse_cancel_event(xml_bytes: bytes):
    """Retorna chave se o XML é evento de cancelamento (110111) homologado; senão None."""
    root = _parse(xml_bytes)
    ev = root.find(".//n:infEvento", NS)
    if ev is None or _t(ev, "n:tpEvento") != "110111":
        return None
    ret = root.find(".//n:retEvento/n:infEvento", NS)
    cstat = _t(ret, "n:cStat") if ret is not None else None
    if cstat not in ("135", "136", "155"):
        return None
    return _t(ev, "n:chNFe")


def _ler_st(icms):
    """Lê o ICMS-ST do grupo ICMS do item.
    - CST 10/30/70/90 e CSOSN 201/202/203/900: ST cobrado nesta nota (vBCST, pMVAST, pICMSST, vICMSST).
    - CST 60 e CSOSN 500: ST retido anteriormente, informado em vBCSTRet / pST / vICMSSTRet
      (o grupo pode trazer também vICMSSubstituto). Esses campos são lidos como base, alíquota e valor do ST do item,
      marcados como "retido anteriormente", para que o item seja tratado como ST já recolhido e não como pendente.
    """
    z = Decimal("0")
    if icms is None:
        return {"v_bc_icms_st": z, "p_icms_st": z, "v_icms_st": z, "p_mva_st": None, "st_retido_anterior": False}
    v_st = _d(icms, "n:vICMSST")
    out = {"v_bc_icms_st": _d(icms, "n:vBCST"), "p_icms_st": _d(icms, "n:pICMSST"), "v_icms_st": v_st,
           "p_mva_st": _d(icms, "n:pMVAST") if _t(icms, "n:pMVAST") else None, "st_retido_anterior": False}
    if v_st == 0 and _t(icms, "n:vICMSSTRet") is not None:
        out.update(v_bc_icms_st=_d(icms, "n:vBCSTRet"), p_icms_st=_d(icms, "n:pST"), v_icms_st=_d(icms, "n:vICMSSTRet"),
                   st_retido_anterior=True)
    return out


def parse_nfe_xml(xml_bytes: bytes) -> dict:
    root = _parse(xml_bytes)
    inf = root.find(".//n:infNFe", NS)
    if inf is None:
        raise NFeParseError("Estrutura inválida: infNFe não encontrado (não é uma NF-e)")
    if _t(inf, "n:ide/n:mod") not in (None, "55"):
        raise NFeParseError("Modelo diferente de 55 não suportado")
    chave = (inf.get("Id") or "").replace("NFe", "")
    if not valid_chave(chave):
        raise NFeParseError("Chave de acesso inválida (formato ou dígito verificador)")
    emit, dest = inf.find("n:emit", NS), inf.find("n:dest", NS)
    if emit is None or not _t(emit, "n:CNPJ"):
        raise NFeParseError("Emitente sem CNPJ")
    tot = inf.find("n:total/n:ICMSTot", NS)
    if tot is None:
        raise NFeParseError("Totais (ICMSTot) ausentes")
    cstat = _t(root, ".//n:protNFe/n:infProt/n:cStat")
    dets = inf.findall("n:det", NS)
    if not dets:
        raise NFeParseError("NF-e sem itens")

    inv = {
        "chave": chave,
        "numero": _t(inf, "n:ide/n:nNF"), "serie": _t(inf, "n:ide/n:serie"),
        "data_emissao": _date(_t(inf, "n:ide/n:dhEmi") or _t(inf, "n:ide/n:dEmi")),
        "data_entrada": _date(_t(inf, "n:ide/n:dhSaiEnt") or _t(inf, "n:ide/n:dSaiEnt")),
        "natureza_operacao": _t(inf, "n:ide/n:natOp"),
        "emit_cnpj": _t(emit, "n:CNPJ"), "emit_nome": _t(emit, "n:xNome"), "emit_uf": _t(emit, "n:enderEmit/n:UF"),
        "emit_crt": _t(emit, "n:CRT"),
        "dest_cnpj": _t(dest, "n:CNPJ") or _t(dest, "n:CPF"), "dest_nome": _t(dest, "n:xNome"),
        "dest_uf": _t(dest, "n:enderDest/n:UF"),
        "v_prod": _d(tot, "n:vProd"), "v_nf": _d(tot, "n:vNF"), "v_frete": _d(tot, "n:vFrete"),
        "v_seg": _d(tot, "n:vSeg"), "v_outro": _d(tot, "n:vOutro"), "v_ipi": _d(tot, "n:vIPI"),
        "v_icms": _d(tot, "n:vICMS"), "v_icms_st": _d(tot, "n:vST"),
        "protocolo_cstat": cstat,
        "cancelada": cstat in ("101", "151"),
        "xml_sha256": hashlib.sha256(xml_bytes).hexdigest(),
        "items": [],
    }
    items = []
    for det in dets:
        prod = det.find("n:prod", NS)
        imp = det.find("n:imposto", NS)
        icms_grp = imp.find("n:ICMS", NS) if imp is not None else None
        icms = icms_grp[0] if icms_grp is not None and len(icms_grp) else None
        cst = (_t(icms, "n:CST") or _t(icms, "n:CSOSN")) if icms is not None else None
        orig = _t(icms, "n:orig") if icms is not None else None
        st = _ler_st(icms)
        ipi_v = _d(imp.find("n:IPI/n:IPITrib", NS), "n:vIPI") if imp is not None and imp.find("n:IPI/n:IPITrib", NS) is not None else Decimal("0")
        items.append({
            "n_item": int(det.get("nItem", "0")),
            "codigo": _t(prod, "n:cProd"), "descricao": _t(prod, "n:xProd"),
            "ncm": _t(prod, "n:NCM"), "cest": _t(prod, "n:CEST"), "cfop": _t(prod, "n:CFOP"),
            "origem": orig, "cst": cst,
            "quantidade": _d(prod, "n:qCom"), "unidade": _t(prod, "n:uCom"), "v_unit": _d(prod, "n:vUnCom"),
            "v_prod": _d(prod, "n:vProd"), "v_desc": _d(prod, "n:vDesc"),
            "v_frete": _d(prod, "n:vFrete"), "v_seg": _d(prod, "n:vSeg"), "v_outro": _d(prod, "n:vOutro"),
            "v_bc_icms": _d(icms, "n:vBC") if icms is not None else Decimal("0"),
            "p_icms": _d(icms, "n:pICMS") if icms is not None else Decimal("0"),
            "v_icms": _d(icms, "n:vICMS") if icms is not None else Decimal("0"),
            **st,
            "v_ipi": ipi_v, "frete_rateado": False,
        })
    # Rateio proporcional de frete/seguro/outras despesas quando só informados no total
    for fld, tot_key in (("v_frete", "v_frete"), ("v_seg", "v_seg"), ("v_outro", "v_outro")):
        if inv[tot_key] > 0 and sum(i[fld] for i in items) == 0:
            base = sum(i["v_prod"] for i in items) or Decimal("1")
            alloc = [(inv[tot_key] * i["v_prod"] / base).quantize(CENT, ROUND_HALF_UP) for i in items]
            alloc[-1] += inv[tot_key] - sum(alloc)  # resíduo no último item
            for it, a in zip(items, alloc):
                it[fld], it["frete_rateado"] = a, True
    inv["items"] = items
    cfops = [i["cfop"] for i in items if i["cfop"]]
    inv["cfop_predominante"] = max(set(cfops), key=cfops.count) if cfops else None
    return inv
