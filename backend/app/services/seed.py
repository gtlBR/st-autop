"""Carga inicial: SOMENTE referências legais e o status real da verificação. Nenhuma MVA/alíquota é semeada."""
from datetime import date

from ..extensions import db
from ..models import LegalReference

REFS = [
    dict(codigo="LC-87-1996", titulo="Lei Complementar nº 87/1996 (Lei Kandir)", dispositivo="art. 9º (substituição tributária)",
         fonte_url="https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp87.htm", status_verificacao="PENDENTE",
         observacao="Citada no escopo do projeto; texto não conferido nesta construção."),
    dict(codigo="RICMS-PR-7871-2017", titulo="Decreto PR nº 7.871/2017 — RICMS/PR", dispositivo="Anexo IX (arts. 1º, 11, 28 a 30)",
         fonte_url="https://www.legislacao.pr.gov.br/", status_verificacao="PARCIAL",
         observacao="Fórmula da MVA ajustada (art. 1º, §5º, Anexo IX) confirmada em Consultas SEFA 6/2025 e 19/2022. TEXTO DO ART. 11 NÃO FOI LIDO — modalidade do destinatário depende de validação humana."),
    dict(codigo="DEC-PR-4380-2020", titulo="Decreto PR nº 4.380/2020", dispositivo="art. 1º (nova redação do §5º do art. 28, Anexo IX)",
         fonte_url="https://www.contabeis.com.br/legislacao/5599717/decreto-4380-2020/", vigencia_inicio=date(2020, 4, 1),
         status_verificacao="CONFIRMADA", observacao="Exclui SC da ST de autopeças nas operações para o PR (art. 28), remetendo ao art. 11 do Anexo IX; efeitos desde 01/04/2020. Fonte secundária (Contábeis); conferir no portal oficial."),
    dict(codigo="PROT-ICMS-41-2008", titulo="Protocolo ICMS 41/2008 (autopeças)", dispositivo="Cláusulas e anexos",
         fonte_url="https://www.confaz.fazenda.gov.br/legislacao/protocolos/2008/pt041_08", status_verificacao="PARCIAL",
         observacao="Denúncia por SC (efeitos 01/04/2020) confirmada em exposição de motivos da SEF/SC (Dec. SC 479/2020)."),
    dict(codigo="CONV-ICMS-142-2018", titulo="Convênio ICMS 142/2018", dispositivo="Regime geral de ST / lista de CEST",
         fonte_url="https://www.confaz.fazenda.gov.br/legislacao/convenios/2018/CV142_18", status_verificacao="PENDENTE",
         observacao="Itens/CEST de autopeças devem ser cadastrados a partir do texto oficial — não carregados automaticamente."),
    dict(codigo="RES-SEFA-571-2019", titulo="Resolução SEFA/PR nº 571/2019", dispositivo="MVA ST original por item",
         fonte_url="https://www.fazenda.pr.gov.br/", status_verificacao="PARCIAL",
         observacao="Tabela de MVA por item/CEST/NCM NÃO foi importada: precisa de carga validada (ver template Excel). Consulta SEFA 7/2025 cita 71,78% (geral) e 36,56% (reduzida p/ atacadista de montadora) para substituto."),
    dict(codigo="CONSULTA-SEFA-7-2025", titulo="Consulta SEFA/PR nº 007/2025", dispositivo="Arts. 28 a 30, Anexo IX",
         fonte_url="https://www.sefanet.pr.gov.br/dados/SEFADOCUMENTOS/116202502025.pdf", vigencia_inicio=date(2025, 3, 20),
         status_verificacao="PARCIAL",
         observacao="Trecho lido trata de MVA reduzida para atacadista controlada por fabricante de veículos (substituto). NÃO foi confirmado que trate de aquisições de autopeças de SC por destinatário paranaense — validar.")
    ,
    dict(codigo="RES-SENADO-13-2012", titulo="Resolução do Senado nº 13/2012", dispositivo="Alíquota interestadual 4% (importados)",
         fonte_url="https://www25.senado.leg.br/web/atividade/legislacao", status_verificacao="PENDENTE",
         observacao="Regra usada pelo motor para alíquota interestadual de mercadoria importada (origem 1, 2, 3, 8)."),
    dict(codigo="RES-SENADO-22-1989", titulo="Resolução do Senado nº 22/1989", dispositivo="Alíquotas interestaduais 7% e 12%",
         fonte_url="https://www25.senado.leg.br/web/atividade/legislacao", status_verificacao="PENDENTE",
         observacao="Regra usada pelo motor: 7% S/SE→N/NE/CO/ES; 12% demais."),
]


def seed_legal_references():
    for r in REFS:
        if not LegalReference.query.filter_by(codigo=r["codigo"]).first():
            db.session.add(LegalReference(**r))
    db.session.commit()
