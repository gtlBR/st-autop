"""Gerador de NF-e FICTÍCIA para testes técnicos (dados de teste — NÃO são notas reais nem cálculos fiscais reais)."""
import io
import zipfile

DEST_CNPJ = "11222333000181"   # CNPJ de teste com DV válido
EMIT_CNPJ = "45997418000153"   # CNPJ de teste com DV válido


def chave_com_dv(base43: str) -> str:
    pesos, soma = 2, 0
    for ch in reversed(base43):
        soma += int(ch) * pesos
        pesos = 2 if pesos == 9 else pesos + 1
    r = soma % 11
    return base43 + str(0 if r in (0, 1) else 11 - r)


def make_chave(n: int, uf="42", aamm="2603", cnpj=EMIT_CNPJ) -> str:
    return chave_com_dv(f"{uf}{aamm}{cnpj}55001{n:09d}1{n:08d}"[:43].ljust(43, "0"))


DEFAULT_ITEM = dict(cprod="P1", xprod="PASTILHA DE FREIO DIANTEIRA", ncm="87083090", cest="0100100", cfop="6102", orig="0", cst="00",
                    vprod="1000.00", vfrete="50.00", vseg="0.00", voutro="0.00", vdesc="0.00", vbc="1050.00", picms="12.00",
                    vicms="126.00", vipi="100.00", vbcst=None, vicmsst=None)


def make_nfe(n=1, items=None, dest=DEST_CNPJ, emit=EMIT_CNPJ, uf_emit="SC", uf_dest="PR", dh="2026-03-10T10:00:00-03:00",
             cstat="100", total_frete=None, extra_before_root="", crt=None):
    items = items or [DEFAULT_ITEM]
    chave = make_chave(n, cnpj=emit)
    dets = ""
    for i, it in enumerate(items, 1):
        it = {**DEFAULT_ITEM, **it}
        st = ""
        if it.get("csosn"):  # emitente do Simples Nacional
            stt = f"<vBCST>{it['vbcst'] or '0'}</vBCST><pICMSST>19.5</pICMSST><vICMSST>{it['vicmsst']}</vICMSST>" if it.get("vicmsst") else ""
            if it.get("vicmsstret"):  # CSOSN 500: ST retido anteriormente
                stt = (f"<vBCSTRet>{it.get('vbcstret') or '0'}</vBCSTRet><pST>{it.get('pst') or '19.50'}</pST>"
                       f"<vICMSSubstituto>0.00</vICMSSubstituto><vICMSSTRet>{it['vicmsstret']}</vICMSSTRet>")
            cst_tag = f"<ICMSSN{it['csosn']}><orig>{it['orig']}</orig><CSOSN>{it['csosn']}</CSOSN>{stt}</ICMSSN{it['csosn']}>"
        elif it.get("vicmsst"):
            cst_tag = f"<ICMS10><orig>{it['orig']}</orig><CST>10</CST><vBC>{it['vbc']}</vBC><pICMS>{it['picms']}</pICMS><vICMS>{it['vicms']}</vICMS><vBCST>{it['vbcst'] or '0'}</vBCST><pICMSST>19.5</pICMSST><vICMSST>{it['vicmsst']}</vICMSST></ICMS10>"
        else:
            cst_tag = f"<ICMS00><orig>{it['orig']}</orig><CST>{it['cst']}</CST><vBC>{it['vbc']}</vBC><pICMS>{it['picms']}</pICMS><vICMS>{it['vicms']}</vICMS></ICMS00>"
        cest = f"<CEST>{it['cest']}</CEST>" if it.get("cest") else ""
        dets += f"""<det nItem="{i}"><prod><cProd>{it['cprod']}</cProd><xProd>{it['xprod']}</xProd><NCM>{it['ncm']}</NCM>{cest}
<CFOP>{it['cfop']}</CFOP><uCom>UN</uCom><qCom>10.0000</qCom><vUnCom>{float(it['vprod'])/10:.10f}</vUnCom><vProd>{it['vprod']}</vProd>
<vFrete>{it['vfrete']}</vFrete><vSeg>{it['vseg']}</vSeg><vDesc>{it['vdesc']}</vDesc><vOutro>{it['voutro']}</vOutro></prod>
<imposto><ICMS>{cst_tag}</ICMS><IPI><cEnq>999</cEnq><IPITrib><CST>50</CST><vBC>1000</vBC><pIPI>10</pIPI><vIPI>{it['vipi']}</vIPI></IPITrib></IPI></imposto></det>"""
    tv = sum(float(({**DEFAULT_ITEM, **it})["vprod"]) for it in items)
    tf = total_frete if total_frete is not None else sum(float(({**DEFAULT_ITEM, **it})["vfrete"]) for it in items)
    tipi = sum(float(({**DEFAULT_ITEM, **it})["vipi"]) for it in items)
    ticms = sum(float(({**DEFAULT_ITEM, **it})["vicms"]) for it in items)
    tst = sum(float(({**DEFAULT_ITEM, **it}).get("vicmsst") or 0) for it in items)
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>{extra_before_root}
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00"><NFe><infNFe Id="NFe{chave}" versao="4.00">
<ide><mod>55</mod><serie>1</serie><nNF>{n}</nNF><dhEmi>{dh}</dhEmi><natOp>VENDA DE MERCADORIA (DADO DE TESTE)</natOp></ide>
<emit><CNPJ>{emit}</CNPJ><xNome>FORNECEDOR TESTE SC LTDA</xNome><enderEmit><UF>{uf_emit}</UF></enderEmit>{f"<CRT>{crt}</CRT>" if crt else ""}</emit>
<dest><CNPJ>{dest}</CNPJ><xNome>EMPRESA TESTE PR LTDA</xNome><enderDest><UF>{uf_dest}</UF></enderDest></dest>
{dets}
<total><ICMSTot><vBC>0</vBC><vICMS>{ticms:.2f}</vICMS><vST>{tst:.2f}</vST><vProd>{tv:.2f}</vProd><vFrete>{tf:.2f}</vFrete><vSeg>0.00</vSeg><vOutro>0.00</vOutro><vIPI>{tipi:.2f}</vIPI><vNF>{tv + tf + tipi:.2f}</vNF></ICMSTot></total>
</infNFe></NFe><protNFe><infProt><cStat>{cstat}</cStat></infProt></protNFe></nfeProc>"""
    return xml.encode()


def make_zip(files: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)
    return b.getvalue()
