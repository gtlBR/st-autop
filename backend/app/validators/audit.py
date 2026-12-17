"""Auditoria fiscal por item. Retorna (status, [ocorrencias])."""
from decimal import Decimal

TOL = Decimal("0.05")
STATUS_ORDER = ["VERMELHO", "AZUL", "AMARELO", "CINZA", "VERDE"]  # prioridade de exibição
CFOP_COMPRA_INTERESTADUAL_REVENDA = {"6102", "6403", "6404", "6101", "6401", "6405", "6106", "6108", "6401", "6910", "6949", "6152", "6403"}
CST_COM_ST = {"10", "30", "70", "201", "202", "203", "900", "60", "500"}
CST_COBRA_ST = {"10", "30", "70", "201", "202", "203"}          # indicam ICMS-ST cobrado nesta operação
CST_ST_ANTERIOR = {"60", "500"}                                  # ST já retido anteriormente


def audit_item(item, cls: dict, calc: dict, cfg=None):
    occ = []

    def add(code, sev, msg):
        occ.append({"codigo": code, "severidade": sev, "mensagem": msg})

    ncm = item.ncm or ""
    st_dest = Decimal(item.v_icms_st or 0)
    if item.uf_destino != "PR":
        add("UF_DESTINO", "VERMELHO", f"UF do destinatário ({item.uf_destino}) diferente de PR — fora do escopo do módulo.")
    if item.cfop and not item.cfop.startswith("6") and item.uf_origem != item.uf_destino:
        add("CFOP_INCOMPATIVEL", "VERMELHO", f"CFOP {item.cfop} incompatível com operação interestadual.")
    elif item.cfop and item.cfop.startswith("6") and item.cfop not in CFOP_COMPRA_INTERESTADUAL_REVENDA:
        add("CFOP_REVISAR", "AMARELO", f"CFOP {item.cfop} fora da lista usual de venda para revenda — revisar a natureza da operação.")
    if cls.get("cest_ausente"):
        add("CEST_AUSENTE", "AMARELO", next((a for a in cls.get("avisos", []) if "ausente" in a), "CEST ausente no XML."))
    if cls.get("divergencia_cest"):
        add("NCM_CEST_DIVERGENTE", "VERMELHO", next((a for a in cls.get("avisos", []) if "diverge" in a),
                                                    "CEST do XML diverge do cadastro para este NCM."))
    for m in cls.get("motivos", []):
        if "Descrição" in m:
            add("DESCRICAO_INCOMPATIVEL", "AMARELO", m)

    c = cls["classificacao"]
    if c == "NAO_LOCALIZADO":
        add("NCM_NAO_LOCALIZADO", "CINZA", f"NCM {ncm or '—'} sem cadastro tributário: item pendente, nenhum valor calculado "
            "(não implica ausência de ST). Cadastre o NCM para calcular.")
    elif c == "PENDENTE":
        add("CLASSIFICACAO_PENDENTE", "AMARELO", "CLASSIFICAÇÃO PENDENTE DE VALIDAÇÃO. " + " ".join(cls.get("motivos", [])))
    elif c == "NAO_ENQUADRADO":
        add("NAO_ENQUADRADO", "VERDE", "Cadastrado como não sujeito à ST.")

    tipo = "CSOSN" if (item.cst or "") and len(item.cst) == 3 else "CST"
    sujeito = bool(cls.get("rule")) and c in ("CONFIRMADO", "PENDENTE")
    retido_ant = bool(getattr(item, "st_retido_anterior", False))
    if st_dest > 0 and retido_ant:
        add("ST_RETIDO_ANTERIOR", "AZUL",
            f"ICMS-ST retido anteriormente informado no XML ({tipo} {item.cst}): valor {st_dest}, lido de vICMSSTRet. "
            "Nada a recolher pelo destinatário nesta entrada; guardar o XML como comprovante.")
        if Decimal(item.v_bc_icms_st or 0) <= 0:
            add("BASE_ST_INCONSISTENTE", "AMARELO", "O XML informa o ICMS-ST retido anteriormente, mas não a base (vBCSTRet).")
    elif st_dest > 0:
        add("ST_DESTACADO", "AZUL", f"ICMS-ST destacado ({st_dest}) — validar retenção, base e recolhimento; evitar duplicidade.")
        if item.cst and item.cst not in CST_COM_ST:
            add("CST_INCOMPATIVEL", "VERMELHO", f"{tipo} {item.cst} incompatível com ICMS-ST destacado.")
        if item.v_bc_icms_st in (None, 0) or Decimal(item.v_bc_icms_st or 0) <= 0:
            add("BASE_ST_INCONSISTENTE", "VERMELHO", "ICMS-ST destacado sem base de cálculo ST.")
    elif item.cst in CST_COBRA_ST:
        if calc.get("calculado"):
            fim = (f"O ICMS-ST foi calculado pelo NCM ({calc['icms_st']}), como devido pelo destinatário"
                   + ("." if calc.get("definitivo") else ", como prévia ainda não validada."))
        else:
            fim = "O ICMS-ST não foi calculado: falta cadastro ou parâmetro para este NCM."
        add("CST_INCOMPATIVEL", "VERMELHO",
            f"{tipo} {item.cst} indica ICMS-ST cobrado na nota, mas a nota não traz valor de ICMS-ST. " + fim)
    if item.cst in CST_ST_ANTERIOR and st_dest <= 0:
        add("CST60_ENTRADA", "AMARELO",
            f"{tipo} {item.cst} indica ICMS-ST retido anteriormente, mas o XML não traz o valor retido (vICMSSTRet): "
            "confirmar a retenção com o fornecedor antes de recolher qualquer valor.")
    if sujeito and tipo == "CSOSN" and calc.get("calculado") and st_dest <= 0:
        add("REMETENTE_SIMPLES", "VERDE",
            "Remetente do Simples Nacional: usada a MVA original (sem ajuste). A dedução segue o critério cadastrado (menor entre o ICMS destacado e o legal); sem ICMS destacado, nada é deduzido. Conferir.")

    if cls.get("rule") and cls["classificacao"] != "NAO_LOCALIZADO" and st_dest == 0 and calc.get("calculado"):
        add("ST_SEM_RETENCAO", "AMARELO" if not calc["definitivo"] else "VERDE",
            "Produto sujeito à ST sem retenção na NF-e: apurar responsabilidade do destinatário.")
    # Alíquota interestadual divergente da legal
    if calc.get("calculado") and item.p_icms and Decimal(item.p_icms) > 0:
        legal = Decimal(calc["aliq_inter"]) * 100
        if abs(Decimal(item.p_icms) - legal) > Decimal("0.0001"):
            add("ALIQUOTA_DIVERGENTE", "VERMELHO", f"Alíquota de ICMS na NF-e ({item.p_icms}%) difere da legal esperada ({legal}%).")
    if calc.get("calculado") and st_dest == 0 and Decimal(item.v_icms or 0) > 0 and Decimal(item.v_bc_icms or 0) > 0:
        esp = Decimal(item.v_bc_icms) * Decimal(item.p_icms) / 100
        if abs(esp - Decimal(item.v_icms)) > TOL:
            add("BASE_ICMS_INCONSISTENTE", "VERMELHO", "ICMS destacado não confere com base × alíquota.")
    if st_dest > 0 and not retido_ant and calc.get("memoria"):
        dif = abs(Decimal(calc["memoria"]["icms_st"]) - st_dest)
        if dif > TOL:
            add("ST_DIVERGENTE", "VERMELHO", f"ICMS-ST destacado ({st_dest}) diverge do calculado ({calc['memoria']['icms_st']}).")

    sevs = {o["severidade"] for o in occ}
    for s in STATUS_ORDER:
        if s in sevs:
            status = s
            break
    else:
        status = "VERDE" if calc.get("definitivo") else "AMARELO"
    if status == "VERDE" and not calc.get("definitivo") and c != "NAO_ENQUADRADO":
        status = "AMARELO"
    if st_dest > 0 and status in ("AMARELO", "CINZA"):
        status = "AZUL"  # ST já destacado/retido: nada a recolher, mesmo sem cadastro do NCM
    occ = [o for o in occ if o["severidade"] != "VERDE" or o["codigo"] in ("ST_SEM_RETENCAO", "REMETENTE_SIMPLES")]
    return status, occ
