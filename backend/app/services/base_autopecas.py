"""Base inicial de enquadramento de autopeças (CEST segmento 01) e parâmetros SC -> PR.

ORIGEM DE CADA DADO (lido em 16/12/2026; ver docs/LEGISLACAO.md):
- CEST, NCM/SH e descrição: Convênio ICMS 142/2018, Anexo II, segmento 01 (Autopeças). O site do CONFAZ não pôde
  ser lido; a lista foi transcrita do RICMS/MG (Anexo XV, Parte 2, item 1, SEF/MG) e conferida linha a linha com o
  RICMS/PB (Anexo 05, atualizado em 05/02/2025, SEFAZ/PB). As duas fontes oficiais coincidem em todos os itens abaixo.
  Os itens 86.0 e 110.0 aparecem revogados no MG e vigentes no PB: ficaram FORA da base.
  O item 999.0 (residual, sem NCM) ficou FORA: não dá para enquadrar por NCM.
- MVA original 71,78%: Resolução SEFA/PR 571/2019, art. 5º, II (produtos da tabela do art. 28 do Anexo IX do RICMS/PR).
  36,56% (art. 5º, I) vale só para saídas de fabricante de veículos (índice de fidelidade, Lei 6.729/1979, art. 8º)
  ou fabricante com distribuição exclusiva por contrato de fidelidade — não cadastrado como padrão.
- Alíquota interna 19,5%: Lei PR 11.580/1996, art. 14, VIII, redação da Lei 21.850/2023, efeitos desde 13/03/2024.
- Responsabilidade do destinatário paranaense: RICMS/PR, Anexo IX, art. 11 (SC excluída do art. 28 pelo Decreto PR
  4.380/2020, efeitos desde 01/04/2020). MVA ajustada: Anexo IX, art. 1º, §5º.

O QUE NÃO FOI CONFIRMADO (por isso tudo entra como PENDENTE / NÃO VALIDADO):
- O texto oficial da tabela do art. 28 do Anexo IX do RICMS/PR não foi lido: não está confirmado que o PR adota
  exatamente esta lista do Convênio 142/2018.
- Se o destinatário (art. 11) usa a MVA ajustada (adotado por padrão, pois o §4º do art. 11 manda usar a MVA
  original só para remetente do Simples Nacional), se o IPI entra na base e qual ICMS é dedutível.
Com isso o sistema gera SIMULAÇÃO PRELIMINAR; a apuração definitiva exige validação humana (botão "Validar base").
"""
from datetime import date
from decimal import Decimal

from ..extensions import db
from ..models import LegalReference, TaxClassification, TaxParameter

BASE_CODIGO = "BASE-AUTOPECAS-SC-PR-V1"
MARCA = "[Base legal v1]"
FONTE_LISTA = ("CEST/NCM/descrição: Conv. ICMS 142/2018, Anexo II, seg. 01, conferido no RICMS/MG (Anexo XV, Parte 2, item 1) "
               "e no RICMS/PB (Anexo 05, atual. 05/02/2025) em 16/12/2026. PENDENTE: conferir a inclusão do item na tabela "
               "do art. 28 do Anexo IX do RICMS/PR.")
FUNDAMENTACAO = ("MVA original 71,78%: Res. SEFA/PR 571/2019, art. 5º, II. Alíquota interna 19,5%: Lei 11.580/1996, art. 14, VIII "
                 "(Lei 21.850/2023, desde 13/03/2024). Destinatário PR responsável: RICMS/PR Anexo IX, art. 11 (SC fora do art. 28, "
                 "Dec. 4.380/2020). MVA ajustada: Anexo IX, art. 1º, §5º.")
OBS_PARAM = ("Padrão adotado, não validado: MVA ajustada para remetente fora do Simples (art. 11, §4º manda MVA original só "
             "para Simples Nacional); IPI na base; dedução do menor ICMS entre destacado e legal. MVA 36,56% (art. 5º, I) "
             "não cadastrada: só para saídas de fabricante de veículos com índice/contrato de fidelidade.")
MVA_ORIGINAL = Decimal("0.7178")
ALIQ_INTERNA = Decimal("0.195")
VIGENCIA_INICIO = date(2024, 3, 13)

# (item Conv. 142/2018, CEST, NCM/SH (lista), descrição — resumida quando o texto legal é longo)
ITENS = [
    ("1.0", "01.001.00", ["3815.12.10", "3815.12.90"], "Catalisadores em colmeia cerâmica ou metálica para conversão catalítica de gases de escape de veículos e outros catalisadores"),
    ("2.0", "01.002.00", ["3917"], "Tubos e seus acessórios (por exemplo, juntas, cotovelos, flanges, uniões), de plásticos"),
    ("3.0", "01.003.00", ["3918.10.00"], "Protetores de caçamba"),
    ("4.0", "01.004.00", ["3923.30.00"], "Reservatórios de óleo"),
    ("5.0", "01.005.00", ["3926.30.00"], "Frisos, decalques, molduras e acabamentos"),
    ("6.0", "01.006.00", ["4010.3", "5910.00.00"], "Correias de transmissão de borracha vulcanizada, de matérias têxteis, mesmo impregnadas, revestidas ou recobertas (…)"),
    ("7.0", "01.007.00", ["4016.93.00", "4823.90.9"], "Juntas, gaxetas e outros elementos com função semelhante de vedação"),
    ("8.0", "01.008.00", ["4016.10.10"], "Partes de veículos automóveis, tratores e máquinas autopropulsadas"),
    ("9.0", "01.009.00", ["4016.99.90", "5705.00.00"], "Tapetes, revestimentos, mesmo confeccionados, batentes, buchas e coxins"),
    ("10.0", "01.010.00", ["5903.90.00"], "Tecidos impregnados, revestidos, recobertos ou estratificados, com plástico"),
    ("11.0", "01.011.00", ["5909.00.00"], "Mangueiras e tubos semelhantes, de matérias têxteis, mesmo com reforço ou acessórios de outras matérias"),
    ("12.0", "01.012.00", ["6306.1"], "Encerados e toldos"),
    ("13.0", "01.013.00", ["6506.10.00"], "Capacetes e artefatos de uso semelhante, de proteção, para uso em motocicletas, incluídos ciclomotores"),
    ("14.0", "01.014.00", ["6813"], "Guarnições de fricção (por exemplo, placas, rolos, tiras, segmentos, discos, anéis, pastilhas), não montadas, para freios (…)"),
    ("15.0", "01.015.00", ["7007.11.00", "7007.21.00"], "Vidros de dimensões e formatos que permitam aplicação automotiva"),
    ("16.0", "01.016.00", ["7009.10.00"], "Espelhos retrovisores"),
    ("17.0", "01.017.00", ["7014.00.00"], "Lentes de faróis, lanternas e outros utensílios"),
    ("18.0", "01.018.00", ["7311.00.00"], "Cilindro de aço para GNV (gás natural veicular)"),
    ("19.0", "01.019.00", ["7311.00.00"], "Recipientes para gases comprimidos ou liquefeitos, de ferro fundido, ferro ou aço, exceto o descrito no item 18.0"),
    ("20.0", "01.020.00", ["7320"], "Molas e folhas de molas, de ferro ou aço"),
    ("21.0", "01.021.00", ["7325"], "Obras moldadas, de ferro fundido, ferro ou aço, exceto as do código 7325.91.00"),
    ("22.0", "01.022.00", ["7806.00"], "Peso de chumbo para balanceamento de roda"),
    ("23.0", "01.023.00", ["8007.00.90"], "Peso para balanceamento de roda e outros utensílios de estanho"),
    ("24.0", "01.024.00", ["8301.20", "8301.60"], "Fechaduras e partes de fechaduras"),
    ("25.0", "01.025.00", ["8301.70"], "Chaves apresentadas isoladamente"),
    ("26.0", "01.026.00", ["8302.10.00", "8302.30.00"], "Dobradiças, guarnições, ferragens e artigos semelhantes de metais comuns"),
    ("27.0", "01.027.00", ["8310.00"], "Triângulo de segurança"),
    ("28.0", "01.028.00", ["8407.3"], "Motores de pistão alternativo dos tipos utilizados para propulsão de veículos do Capítulo 87"),
    ("29.0", "01.029.00", ["8408.20"], "Motores dos tipos utilizados para propulsão de veículos automotores"),
    ("30.0", "01.030.00", ["8409.9"], "Partes reconhecíveis como exclusiva ou principalmente destinadas aos motores das posições 8407 ou 8408"),
    ("31.0", "01.031.00", ["8412.2"], "Motores hidráulicos"),
    ("32.0", "01.032.00", ["8413.30"], "Bombas para combustíveis, lubrificantes ou líquidos de arrefecimento, próprias para motores de ignição por centelha (…)"),
    ("33.0", "01.033.00", ["8414.10.00"], "Bombas de vácuo"),
    ("34.0", "01.034.00", ["8414.80.1", "8414.80.2"], "Compressores e turbocompressores de ar"),
    ("35.0", "01.035.00", ["8413.91.90", "8414.90.10", "8414.90.3", "8414.90.39"], "Partes das bombas, compressores e turbocompressores dos CEST 01.032.00, 01.033.00 e 01.034.00"),
    ("36.0", "01.036.00", ["8415.20"], "Máquinas e aparelhos de ar condicionado"),
    ("37.0", "01.037.00", ["8421.23.00"], "Aparelhos para filtrar óleos minerais nos motores de ignição por centelha ou por compressão"),
    ("38.0", "01.038.00", ["8421.29.90"], "Filtros a vácuo"),
    ("39.0", "01.039.00", ["8421.9"], "Partes dos aparelhos para filtrar ou depurar líquidos ou gases"),
    ("40.0", "01.040.00", ["8424.10.00"], "Extintores, mesmo carregados"),
    ("41.0", "01.041.00", ["8421.31.00"], "Filtros de entrada de ar para motores de ignição por centelha ou por compressão"),
    ("42.0", "01.042.00", ["8421.32.00"], "Depuradores por conversão catalítica de gases de escape"),
    ("43.0", "01.043.00", ["8425.42.00"], "Macacos"),
    ("44.0", "01.044.00", ["8431.10.10"], "Partes para macacos do CEST 01.043.00"),
    ("45.0", "01.045.00", ["8431.49.2"], "Partes reconhecíveis como exclusiva ou principalmente destinadas às máquinas agrícolas ou rodoviárias (…)"),
    ("45.1", "01.045.01", ["8433.90.90"], "Partes reconhecíveis como exclusiva ou principalmente destinadas às máquinas agrícolas ou rodoviárias (…)"),
    ("46.0", "01.046.00", ["8481.10.00"], "Válvulas redutoras de pressão"),
    ("47.0", "01.047.00", ["8481.2"], "Válvulas para transmissão óleo-hidráulicas ou pneumáticas"),
    ("48.0", "01.048.00", ["8481.80.92"], "Válvulas solenoides"),
    ("49.0", "01.049.00", ["8482"], "Rolamentos"),
    ("50.0", "01.050.00", ["8483"], "Árvores de transmissão (incluídas as árvores de \"cames\" e virabrequins) e manivelas; mancais (…)"),
    ("51.0", "01.051.00", ["8484"], "Juntas metaloplásticas; jogos ou sortidos de juntas de composições diferentes, apresentados em (…)"),
    ("52.0", "01.052.00", ["8505.20"], "Acoplamentos, embreagens, variadores de velocidade e freios, eletromagnéticos"),
    ("53.0", "01.053.00", ["8507.10"], "Acumuladores elétricos de chumbo, do tipo utilizado para o arranque dos motores de pistão, exceto (…)"),
    ("53.1", "01.053.01", ["8507.10.10"], "Acumuladores elétricos de chumbo, do tipo utilizado para o arranque dos motores de pistão e de capacidade inferior ou igual a 20 Ah e tensão inferior ou igual a 12 V"),
    ("54.0", "01.054.00", ["8511"], "Aparelhos e dispositivos elétricos de ignição ou de arranque para motores de ignição por centelha (…)"),
    ("55.0", "01.055.00", ["8512.20", "8512.40", "8512.90.00"], "Aparelhos elétricos de iluminação ou de sinalização (exceto os da posição 8539), limpadores (…)"),
    ("56.0", "01.056.00", ["8517.14.10"], "Telefones móveis do tipo dos utilizados em veículos automóveis"),
    ("57.0", "01.057.00", ["8518"], "Alto-falantes, amplificadores elétricos de audiofrequência e partes"),
    ("58.0", "01.058.00", ["8518.50.00"], "Aparelhos elétricos de amplificação de som para veículos automotores"),
    ("59.0", "01.059.00", ["8519.81"], "Aparelhos de reprodução de som"),
    ("60.0", "01.060.00", ["8525.50.1", "8525.60.10"], "Aparelhos transmissores (emissores) de radiotelefonia ou radiotelegrafia (rádio receptor/transmissor (…)"),
    ("61.0", "01.061.00", ["8527.21.00"], "Aparelhos receptores de radiodifusão que só funcionem com fonte externa de energia combinados com um (…)"),
    ("62.0", "01.062.00", ["8527.29.00"], "Outros aparelhos receptores de radiodifusão que só funcionem com fonte externa de energia, do tipo (…)"),
    ("62.1", "01.062.01", ["8521.90.90"], "Outros aparelhos videofônicos de gravação ou de reprodução, mesmo incorporando um receptor de sinais (…)"),
    ("63.0", "01.063.00", ["8529.10"], "Antenas"),
    ("64.0", "01.064.00", ["8534.00"], "Circuitos impressos"),
    ("65.0", "01.065.00", ["8535.30", "8536.50"], "Interruptores e seccionadores e comutadores"),
    ("66.0", "01.066.00", ["8536.10.00"], "Fusíveis e corta-circuitos de fusíveis"),
    ("67.0", "01.067.00", ["8536.20.00"], "Disjuntores"),
    ("68.0", "01.068.00", ["8536.4"], "Relés"),
    ("69.0", "01.069.00", ["8538"], "Partes reconhecíveis como exclusivas ou principalmente destinadas aos aparelhos dos CEST 01.065.00, (…)"),
    ("70.0", "01.070.00", ["8539.10"], "Faróis e projetores, em unidades seladas"),
    ("71.0", "01.071.00", ["8539.2"], "Lâmpadas e tubos de incandescência, exceto de raios ultravioleta ou infravermelhos"),
    ("72.0", "01.072.00", ["8544.20.00"], "Cabos coaxiais e outros condutores elétricos coaxiais"),
    ("73.0", "01.073.00", ["8544.30.00"], "Jogos de fios para velas de ignição e outros jogos de fios"),
    ("74.0", "01.074.00", ["8707"], "Carroçarias para os veículos automóveis das posições 8701 a 8705, incluídas as cabinas"),
    ("75.0", "01.075.00", ["8708"], "Partes e acessórios dos veículos automóveis das posições 8701 a 8705"),
    ("76.0", "01.076.00", ["8714.1"], "Partes e acessórios de motocicletas (incluídos os ciclomotores)"),
    ("77.0", "01.077.00", ["8716.90.90"], "Engates para reboques e semirreboques"),
    ("78.0", "01.078.00", ["9026.10"], "Medidores de nível; medidores de vazão"),
    ("79.0", "01.079.00", ["9026.20"], "Aparelhos para medida ou controle da pressão"),
    ("80.0", "01.080.00", ["9029"], "Contadores, indicadores de velocidade e tacômetros, suas partes e acessórios"),
    ("81.0", "01.081.00", ["9030.33.21"], "Amperímetros"),
    ("82.0", "01.082.00", ["9031.80.40"], "Aparelhos digitais, de uso em veículos automóveis, para medida e indicação de múltiplas grandezas (…)"),
    ("83.0", "01.083.00", ["9032.89.2"], "Controladores eletrônicos"),
    ("84.0", "01.084.00", ["9104.00.00"], "Relógios para painéis de instrumentos e relógios semelhantes"),
    ("85.0", "01.085.00", ["9401.20.00", "9401.99.00"], "Assentos e partes de assentos"),
    ("87.0", "01.087.00", ["4009"], "Tubos de borracha vulcanizada não endurecida, mesmo providos de seus acessórios"),
    ("88.0", "01.088.00", ["4504.90.00", "6812.99.10"], "Juntas de vedação de cortiça natural e de amianto"),
    ("89.0", "01.089.00", ["4823.40.00"], "Papel-diagrama para tacógrafo, em disco"),
    ("90.0", "01.090.00", ["3919.10", "3919.90", "8708.29.99"], "Fitas, tiras, adesivos, autocolantes, de plástico, refletores, mesmo em rolos; placas metálicas com película (…)"),
    ("91.0", "01.091.00", ["8412.31.10"], "Cilindros pneumáticos"),
    ("92.0", "01.092.00", ["8413.19.00", "8413.50.90", "8413.81.00"], "Bomba elétrica de lavador de para-brisa"),
    ("93.0", "01.093.00", ["8413.60.19", "8413.70.10"], "Bomba de assistência de direção hidráulica"),
    ("94.0", "01.094.00", ["8414.59.10", "8414.59.90"], "Motoventiladores"),
    ("95.0", "01.095.00", ["8421.39.90"], "Filtros de pólen do ar-condicionado"),
    ("96.0", "01.096.00", ["8501.10.19"], "\"Máquina\" de vidro elétrico de porta"),
    ("97.0", "01.097.00", ["8501.31.10"], "Motor de limpador de para-brisa"),
    ("98.0", "01.098.00", ["8504.50.00"], "Bobinas de reatância e de autoindução"),
    ("99.0", "01.099.00", ["8507.20", "8507.30"], "Baterias de chumbo e de níquel-cádmio"),
    ("100.0", "01.100.00", ["8512.30.00"], "Aparelhos de sinalização acústica (buzina)"),
    ("101.0", "01.101.00", ["9032.89.8", "9032.89.9"], "Instrumentos para regulação de grandezas não elétricas"),
    ("102.0", "01.102.00", ["9027.10.00"], "Analisadores de gases ou de fumaça (sonda lambda)"),
    ("103.0", "01.103.00", ["4008.11.00"], "Perfilados de borracha vulcanizada não endurecida"),
    ("104.0", "01.104.00", ["5601.22.19"], "Artefatos de pasta de fibra de uso automotivo"),
    ("105.0", "01.105.00", ["5703.29.00"], "Tapetes/carpetes – náilon"),
    ("106.0", "01.106.00", ["5703.39.00"], "Tapetes de matérias têxteis sintéticas"),
    ("107.0", "01.107.00", ["5911.90.00"], "Forração interior capacete"),
    ("108.0", "01.108.00", ["6903.90.99"], "Outros para-brisas"),
    ("109.0", "01.109.00", ["7007.29.00"], "Moldura com espelho"),
    ("111.0", "01.111.00", ["7315.11.00"], "Corrente transmissão"),
    ("112.0", "01.112.00", ["7315.12.10"], "Outras correntes de transmissão"),
    ("113.0", "01.113.00", ["8418.99.00"], "Condensador tubular metálico"),
    ("114.0", "01.114.00", ["8419.50"], "Trocadores de calor"),
    ("115.0", "01.115.00", ["8424.90.90"], "Partes de aparelhos mecânicos de pulverizar ou dispersar"),
    ("116.0", "01.116.00", ["8425.49.10"], "Macacos manuais para veículos"),
    ("117.0", "01.117.00", ["8431.41.00"], "Caçambas, pás, ganchos e tenazes para máquinas rodoviárias"),
    ("118.0", "01.118.00", ["8501.61.00"], "Geradores de corrente alternada de potência não superior a 75 kva"),
    ("119.0", "01.119.00", ["8531.10.90"], "Aparelhos elétricos para alarme de uso automotivo"),
    ("120.0", "01.120.00", ["9014.10.00"], "Bússolas"),
    ("121.0", "01.121.00", ["9025.19.90"], "Indicadores de temperatura"),
    ("122.0", "01.122.00", ["9025.90.10"], "Partes de indicadores de temperatura"),
    ("123.0", "01.123.00", ["9026.90"], "Partes de aparelhos de medida ou controle"),
    ("124.0", "01.124.00", ["9032.10.10"], "Termostatos"),
    ("125.0", "01.125.00", ["9032.10.90"], "Instrumentos e aparelhos para regulação"),
    ("126.0", "01.126.00", ["9032.20.00"], "Pressostatos"),
    ("127.0", "01.127.00", ["8716.90"], "Peças para reboques e semirreboques, exceto os itens classificados no CEST 01.077.00"),
    ("128.0", "01.128.00", ["7322.90.10"], "Geradores de ar quente a combustível líquido, com capacidade superior ou igual a 1.500 kcal/h (…)"),
]

REFS_BASE = [
    dict(codigo="LEI-PR-21850-2023", titulo="Lei PR nº 21.850/2023", dispositivo="art. 4º (nova redação do art. 14, VIII, da Lei 11.580/1996)",
         fonte_url="https://www.substituicaotributaria.com/SST/substituicao-tributaria/noticia/18/12/2023/parana-majorou-aliquota-geral-do-icms",
         vigencia_inicio=date(2024, 3, 13), status_verificacao="PARCIAL",
         observacao="Alíquota interna geral do PR passa de 19% para 19,5% a partir de 13/03/2024. Lida em reprodução (não no Diário Oficial); a Consulta SEFA 6/2025 (oficial) aplica 19,5%. Antes de 13/03/2024 não há parâmetro cadastrado."),
    dict(codigo=BASE_CODIGO, titulo="Base de autopeças SC → PR (CEST segmento 01) carregada pelo ST AutoPR",
         dispositivo="Conv. ICMS 142/2018, Anexo II, seg. 01 + Res. SEFA 571/2019, art. 5º + RICMS/PR Anexo IX, arts. 1º, §5º, 11 e 28",
         fonte_url="https://www.fazenda.mg.gov.br/empresas/legislacao_tributaria/ricms_2002_seco/anexoxv2002_6.html",
         vigencia_inicio=VIGENCIA_INICIO, status_verificacao="PARCIAL",
         observacao="Lista de CEST/NCM do Conv. 142/2018 conferida em duas reproduções oficiais (RICMS/MG e RICMS/PB, Anexo 05 atual. 05/02/2025). NÃO conferida contra a tabela do art. 28 do Anexo IX do RICMS/PR. Itens 86.0 e 110.0 (divergentes entre as fontes) e 999.0 (residual, sem NCM) ficaram de fora."),
]


def _digits(s):
    return "".join(ch for ch in s if ch.isdigit())


def seed_base_autopecas(force=False):
    """Carrega a base uma única vez por banco (marcada pela referência BASE_CODIGO). Não altera o que o usuário editou."""
    from .seed import REFS
    if not force and LegalReference.query.filter_by(codigo=BASE_CODIGO).first():
        return 0
    for r in REFS_BASE:
        if not LegalReference.query.filter_by(codigo=r["codigo"]).first():
            db.session.add(LegalReference(**r))
    db.session.flush()
    ref_mva = LegalReference.query.filter_by(codigo="RES-SEFA-571-2019").first()
    if ref_mva is None:  # garantido pelo seed das referências; protege contra banco antigo
        ref_mva = LegalReference(**next(r for r in REFS if r["codigo"] == "RES-SEFA-571-2019"))
        db.session.add(ref_mva)
        db.session.flush()
    n = 0
    for item, cest, ncms, desc in ITENS:
        for ncm in ncms:
            c = TaxClassification(ncm=_digits(ncm), cest=_digits(cest), descricao_legal=desc, palavras_chave=None,
                                  segmento="Autopeças", item_convenio_142=f"Anexo II, seg. 01, item {item} (CEST {cest})",
                                  item_anexo_ix="Art. 28 (tabela do RICMS/PR não conferida)", destinacao="REVENDA",
                                  situacao="PENDENTE", observacoes=f"{MARCA} NCM/SH {ncm}. {FONTE_LISTA}")
            c.parameters.append(TaxParameter(
                uf_origem="SC", uf_destino="PR", mva_original=MVA_ORIGINAL, aliquota_interna=ALIQ_INTERNA,
                modalidade="DESTINATARIO_MVA_AJUSTADA", usa_mva_ajustada=True, ipi_integra_base=True,
                deducao_icms="MENOR_ENTRE_DESTACADO_E_LEGAL", legal_reference_id=ref_mva.id, fundamentacao=FUNDAMENTACAO,
                vigencia_inicio=VIGENCIA_INICIO, validado_juridicamente=False, observacoes=f"{MARCA} {OBS_PARAM}"))
            db.session.add(c)
            n += 1
    db.session.commit()
    return n


def base_rows():
    return TaxClassification.query.filter(TaxClassification.observacoes.like(MARCA + "%"))
