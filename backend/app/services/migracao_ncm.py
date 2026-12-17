"""Migração do cadastro tributário de "par de UFs" (ex.: SC → PR) para tabela única por NCM/CEST.

Regras:
- Parâmetros iguais do mesmo NCM/CEST e da mesma vigência (que só diferiam pelo par de UFs) viram um só.
- Se houver valores diferentes (MVA, alíquota interna, dedução, base legal, validação), NADA é escolhido em silêncio:
  todos os parâmetros ficam, o conflito vai para o relatório e o motor deixa o item pendente até a revisão.
- A alíquota interestadual cadastrada por linha deixa de existir: passa a vir das UFs e da origem da mercadoria da nota.
- Tudo fica registrado no histórico de cada parâmetro (ação MIGRACAO_NCM).
Roda uma única vez por banco (marcada em app_settings) e não apaga dados que tenham conflito.
"""
from datetime import datetime, timezone

from ..extensions import db
from ..models import AppSetting, TaxClassification, TaxParameter, TaxParameterHistory

CHAVE = "migracao_ncm_v2"
CAMPOS_VALOR = ("mva_original", "mva_ajustada", "aliquota_interna", "usa_mva_ajustada", "ipi_integra_base", "deducao_icms",
                "legal_reference_id", "validado_juridicamente", "modalidade")


def _snap(p):
    return {c.name: (str(getattr(p, c.name)) if getattr(p, c.name) is not None else None) for c in p.__table__.columns}


def valores(p):
    return tuple(str(getattr(p, k)) if getattr(p, k) is not None else None for k in CAMPOS_VALOR)


def _pct(v):
    return None if v is None else f"{float(v) * 100:.4g}%".replace(".", ",")


def _descr(p):
    ufs = f"{p.uf_origem or '?'} → {p.uf_destino or '?'}"
    return (f"{ufs}: MVA {_pct(p.mva_original)}, alíquota interna {_pct(p.aliquota_interna)}, dedução {p.deducao_icms}, "
            f"{'validado' if p.validado_juridicamente else 'não validado'}")


def migrar_para_ncm(force=False):
    if not force and db.session.get(AppSetting, CHAVE) is not None:
        return None
    rel = {"data": datetime.now(timezone.utc).isoformat(), "classificacoes": 0, "parametros_antes": 0, "parametros_depois": 0,
           "duplicados_unificados": 0, "conflitos": [], "interestaduais_removidas": [], "ncm_cest_repetidos": []}
    classes = TaxClassification.query.order_by(TaxClassification.id).all()
    rel["classificacoes"] = len(classes)

    # 1) NCM/CEST cadastrado mais de uma vez: não junta sozinho, só lista para revisão
    vistos = {}
    for c in classes:
        vistos.setdefault((c.ncm, c.cest or ""), []).append(c)
    for (ncm, cest), cs in vistos.items():
        if len(cs) > 1:
            rel["ncm_cest_repetidos"].append({"ncm": ncm, "cest": cest or None, "ids": [c.id for c in cs],
                                              "detalhe": f"NCM {ncm} / CEST {cest or '—'} aparece {len(cs)} vezes no cadastro."})

    # 1b) Mesmo NCM em mais de um CEST: não é duplicidade (o CEST do XML escolhe), mas fica listado para conferência
    por_ncm = {}
    for c in classes:
        por_ncm.setdefault(c.ncm, set()).add(c.cest or "")
    rel["ncm_em_mais_de_um_cest"] = [{"ncm": n, "cests": sorted(x for x in cs if x)} for n, cs in sorted(por_ncm.items()) if len(cs) > 1]

    # 2) Parâmetros do mesmo item e da mesma vigência: iguais viram um, diferentes ficam como conflito
    for c in classes:
        params = list(c.parameters)
        rel["parametros_antes"] += len(params)
        grupos = {}
        for p in params:
            grupos.setdefault((p.vigencia_inicio, p.vigencia_fim), []).append(p)
        for (vi, vf), ps in grupos.items():
            if len(ps) == 1:
                continue
            if len({valores(p) for p in ps}) == 1:
                fica = max(ps, key=lambda p: (p.validado_juridicamente, p.versao, -p.id))
                for p in ps:
                    if p is fica:
                        continue
                    db.session.add(TaxParameterHistory(parameter_id=p.id, action="MIGRACAO_NCM_UNIFICADO",
                                                       snapshot={**_snap(p), "unificado_em": fica.id}))
                    db.session.delete(p)
                    rel["duplicados_unificados"] += 1
            else:
                rel["conflitos"].append({
                    "classificacao_id": c.id, "ncm": c.ncm, "cest": c.cest, "vigencia_inicio": vi.isoformat() if vi else None,
                    "parametros": [p.id for p in ps],
                    "detalhe": f"NCM {c.ncm} / CEST {c.cest or '—'}, vigência desde {vi.strftime('%d/%m/%Y') if vi else '?'}: "
                               + " | ".join(_descr(p) for p in ps)})
                for p in ps:
                    p.observacoes = ("[Conflito na migração por NCM: revisar] " + (p.observacoes or "")).strip()
    db.session.flush()

    # 3) UFs e alíquota interestadual saem do cadastro (passam a vir da nota)
    for p in TaxParameter.query.all():
        mudou = False
        if p.aliquota_interestadual is not None:
            rel["interestaduais_removidas"].append({"ncm": p.classification.ncm, "cest": p.classification.cest,
                                                    "aliquota": _pct(p.aliquota_interestadual), "parametro_id": p.id})
        if p.uf_origem is not None or p.uf_destino is not None or p.aliquota_interestadual is not None:
            db.session.add(TaxParameterHistory(parameter_id=p.id, action="MIGRACAO_NCM", snapshot=_snap(p)))
            p.uf_origem = p.uf_destino = None
            p.aliquota_interestadual = None
            mudou = True
        if mudou:
            p.versao += 1
    rel["parametros_depois"] = TaxParameter.query.count()
    s = db.session.get(AppSetting, CHAVE) or AppSetting(key=CHAVE)
    s.value = rel
    db.session.add(s)
    db.session.commit()
    return rel


def relatorio():
    s = db.session.get(AppSetting, CHAVE)
    return s.value if s else None
