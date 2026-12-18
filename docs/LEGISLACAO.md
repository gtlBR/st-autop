# Base legal — fontes consultadas, limitações e pendências

Metodologia: nenhum dispositivo, alíquota, MVA, CEST ou NCM foi inventado. Onde o texto oficial não pôde ser lido, isso está registrado aqui e no sistema (aba **Base legal**, tabela `legal_references`).

## Confirmado nesta construção (com a fonte efetivamente lida)
| Item | Situação | Fonte |
|---|---|---|
| Fórmula da MVA ajustada: `[(1+MVA ST original) × (1−ALQ inter) / (1−ALQ intra)] − 1` (art. 1º, §5º, Anexo IX RICMS/PR) | Confirmada em duas Consultas SEFA/PR (nº 6/2025 e nº 19/2022) | legisweb.com.br (reprodução das Consultas) |
| Decreto PR 4.380/2020: dá nova redação ao §5º do art. 28 do Anexo IX, **excluindo SC** da ST de autopeças nas operações para o PR e remetendo ao **art. 11** do Anexo IX; efeitos desde **01/04/2020** | Confirmada (fonte secundária: contabeis.com.br) | https://www.contabeis.com.br/legislacao/5599717/decreto-4380-2020/ |
| SC denunciou os Protocolos ICMS 41/08 e 97/10, efeitos 01/04/2020 | Confirmada na exposição de motivos da SEF/SC (Decreto SC 479/2020) | legislacao.sef.sc.gov.br |
| Consulta SEFA/PR nº 007/2025 (20/03/2025): trecho lido trata de **MVA reduzida (36,56%) vs 71,78%** para atacadista controlada por fabricante de veículos (arts. 28 a 30 do Anexo IX) | Lida parcialmente | sefanet.pr.gov.br (PDF) |

## Base de autopeças SC → PR já carregada (16/12/2026)
O sistema carrega sozinho, uma vez por navegador, **154 linhas** de enquadramento (129 itens do CEST segmento 01; uma linha por NCM/SH), cada uma com um parâmetro (MVA 71,78%, alíquota interna 19,5%). Até 16/12 o parâmetro era SC → PR; desde 17/12 vale para qualquer origem, e a alíquota interestadual vem da nota. Código: `backend/app/services/base_autopecas.py`.

| Dado | Valor | Fonte | Vigência | Situação |
|---|---|---|---|---|
| CEST, NCM/SH e descrição | Itens 1.0 a 128.0 do segmento 01 | Convênio ICMS 142/2018, Anexo II, seg. 01. O site do CONFAZ não abriu; a lista foi transcrita do RICMS/MG (Anexo XV, Parte 2, item 1, SEF/MG) e conferida item a item com o RICMS/PB (Anexo 05, atualizado em 05/02/2025, SEFAZ/PB). As duas coincidem. | Conforme o convênio | Conferida em duas fontes oficiais; **não** conferida contra a tabela do art. 28 do Anexo IX do RICMS/PR |
| MVA original | 71,78% | Res. SEFA/PR 571/2019, art. 5º, II (PDF da SEFA/PR, DOE 10.470 de 04/07/2019) | Desde 04/07/2019 | Confirmada |
| MVA reduzida | 36,56% (não cadastrada) | Res. SEFA/PR 571/2019, art. 5º, I: só saídas de fabricante de veículos (índice de fidelidade, Lei 6.729/1979, art. 8º) ou de fabricante com distribuição exclusiva por contrato de fidelidade | — | Confirmada; fora do padrão |
| Alíquota interna | 19,5% | Lei 11.580/1996, art. 14, VIII, redação da Lei 21.850/2023 (art. 4º); aplicada na Consulta SEFA 6/2025 | Desde 13/03/2024 | Lida em reprodução; sem parâmetro antes de 13/03/2024 |
| Alíquota interestadual | Calculada pelas UFs da nota (SC → PR: 12%, 4% importados) | Res. Senado 22/1989 e 13/2012 (regra do motor) | — | Texto não conferido |
| Responsável | Destinatário paranaense | RICMS/PR Anexo IX, art. 11; SC excluída do art. 28 pelo Decreto PR 4.380/2020 (efeitos 01/04/2020) após denunciar os Protocolos 41/2008 e 97/2010 | Desde 01/04/2020 | Art. 11 lido em reprodução (tributa.net) |
| MVA ajustada | `[(1+MVA)×(1−ALQ inter)/(1−ALQ intra)]−1` = 87,7843% com 12% | RICMS/PR Anexo IX, art. 1º, §5º (Consultas SEFA 6/2025 e 19/2022) | — | Fórmula confirmada; uso pelo destinatário é interpretação (ver abaixo) |

Fora da base: item **86.0** (acendedores, 9613.80.00) e item **110.0** (corrente de transmissão, 7314.50.00) aparecem revogados no MG e vigentes no PB; item **999.0** (residual, sem NCM) não dá para enquadrar por NCM.

Tudo entra como **PENDENTE / não validado**, e o sistema gera **simulação preliminar**. O botão *Validar base de autopeças* (Cadastro tributário, só administrador) marca a base como confirmada e validada depois da sua conferência, com registro no histórico de cada parâmetro.

Como o produto é identificado (desde 16/12/2026): pelo **NCM**. Se o CEST do XML divergir do cadastro ou faltar, o ICMS-ST é calculado mesmo assim e a linha do produto mostra o aviso. CST/CSOSN que indica ST cobrada (10, 30, 70, 201, 202, 203) sem valor de ICMS-ST na nota também gera aviso, sem impedir o cálculo. O resultado aparece **por nota** (tela Apuração e aba "ICMS-ST por nota" do Excel), porque o recolhimento é feito nota a nota.

Interpretações adotadas como padrão (não são afirmação jurídica):
- O destinatário usa a **MVA ajustada** quando o remetente de SC não é do Simples Nacional, porque o §4º do art. 11 manda usar a MVA original (interna) só para remetente do Simples. Quando o XML traz **CSOSN** (remetente do Simples Nacional), o sistema usa automaticamente a MVA original, sem ajuste (art. 11, §4º, lido em reprodução), e avisa na linha. A dedução segue o critério cadastrado; sem ICMS destacado, nada é deduzido. **Conferir** esse critério para remetentes do Simples.
- IPI entra na base; dedução do **menor** ICMS entre o destacado e o legal (12% da operação).

## Cadastro por NCM e regras assumidas (17/12/2026)
Desde 17/12/2026 o cadastro tributário tem **uma linha por NCM/CEST**, sem par de UFs. As 154 linhas SC → PR foram migradas uma vez por navegador (`backend/app/services/migracao_ncm.py`): UFs e alíquota interestadual saíram de cada linha, nenhum NCM ficou duplicado e o relatório da migração aparece no topo do Cadastro tributário. Decisões que o sistema passou a seguir e que **precisam da sua validação**:

1. **Alíquota interestadual vem da nota, nunca do cadastro.** UF de origem = emitente do XML; UF de destino = destinatário do XML ou, sem ele, a UF da empresa. 7% quando a origem é S/SE (menos ES) e o destino é N/NE/CO ou ES; 12% nos demais casos; 4% quando a origem da mercadoria é 1, 2, 3 ou 8 (Res. Senado 22/1989 e 13/2012, texto não conferido). Para destino PR, SC e SP dão 12%, então SP → PR e SC → PR dão o mesmo valor.
2. **Operação interna** (origem = destino): MVA original, alíquota "interestadual" = alíquota interna, ou seja, sem ajuste.
3. **MVA ajustada** com a fórmula do art. 1º, §5º, Anexo IX, só quando a interestadual é diferente da interna; a memória de cálculo mostra qual MVA foi usada, a fórmula com os números e de onde veio cada alíquota.
4. **Remetente do Simples** (CSOSN no item ou CRT = 1 no emitente): MVA original (art. 11, §4º, lido em reprodução). Crédito do ICMS próprio: com o critério padrão "menor entre destacado e legal", se a nota não destaca ICMS a dedução é **zero** (conservador, recolhe mais). Se o senhor entender que cabe deduzir 12% da operação, mude o critério do parâmetro para "ICMS legal". A memória de cálculo explica isso no item.
5. **Qual linha vale:** a que bate NCM **e** CEST tem prioridade; depois a de NCM mais longo (8 dígitos vence 8708, que vence 87). Duas linhas vigentes na mesma data com valores diferentes são **conflito**: o item fica pendente, sem valor, até o senhor escolher.
6. **ST já retido:** CSOSN 500 e CST 60 com `vICMSSTRet` são lidos como retidos anteriormente (base = `vBCSTRet`, alíquota = `pST`, valor = `vICMSSTRet`), status azul, sem cálculo e sem pendência. CSOSN 201/202/203 e CST 10/30/70 com ICMS-ST destacado ficam como "já destacado"; sem destaque, o sistema calcula se houver cadastro e avisa na linha.
7. **Pendências:** item sem NCM cadastrado, sem MVA/alíquota vigente ou com conflito fica pendente e **nenhum valor é mostrado**. Item com cadastro não validado é calculado como **prévia** e marcado assim. Excel e PDF trazem no topo, em vermelho, quantos itens estão pendentes e por quê. A contagem é por item, não por nota.
8. A regra de destinatário (art. 11) continua sendo a do PR: se a UF de destino da nota não for PR, a linha recebe aviso de UF de destino, porque o módulo foi feito para o PR.
9. MVA ajustada com 6 casas decimais na fração (sem mudança).

Consulta de CNPJ e CEP no cadastro da empresa: feita **no navegador**, só com o número digitado, em BrasilAPI e, se falhar, Minha Receita; o CEP vai ao ViaCEP. A ReceitaWS não foi usada porque não permite chamada direta do navegador (sem servidor não há como contornar). Nenhum dado de XML sai do navegador.

## Guia de ICMS-ST (GR-PR/GNRE): o que o sistema faz e o que assumiu (17/12/2026)
O ST AutoPR **não gera guia**, código de barras, linha digitável ou Pix e **não acessa o portal**. O botão "Dados digitáveis" (antes "Emitir guia") só organiza os dados para você conferir e digitar/colar no portal oficial, que abre em outra aba sem nenhum dado. O registro da guia que você gerou fica só neste navegador (incluído no Backup).

- **Quando o botão fica disponível:** só com valor definitivo, ou seja, todos os itens da nota (ou de todas as notas do período) calculados com cadastro validado. Com prévia ou pendência, o sistema mostra o motivo e um resumo marcado "prévia, não usar para recolhimento". Nota com ST destacado ou retido no XML aparece como "nada a recolher".
- **Período:** competência = mês da data de entrada da NF-e; quando o XML não traz a entrada, mês da emissão. **Assumido, validar.**
- **Códigos de receita sugeridos (editáveis, nenhum confirmado para o ICMS-ST devido pelo destinatário paranaense):**
  - GR-PR mensal: **101-5** "Regime Mensal de Apuração - EFD/ICMS, GIA-ST ou DeSTDA" (lista da página Instruções de preenchimento da GR-PR, SEFA/PR).
  - GR-PR por operação: **122-8** "Recolhimento Antecipado - Entradas de Outros Estados" (mesma lista). É código de antecipação; não confirmamos que serve para ICMS-ST.
  - GNRE por apuração: **100048** (10004-8) "ICMS Substituição Tributária por Apuração"; GNRE por operação: **100099** (10009-9) "ICMS Substituição Tributária por Operação" (tabela nacional da GNRE, conforme portal da SEFAZ/RJ).
  - A última escolha de cada empresa fica lembrada.
- **Vencimento sugerido (editável, não é prazo legal confirmado):** por operação, a data de hoje; mensal, dia 9 do mês seguinte à competência (dia usado pelo Convênio ICMS 81/1993 para o substituto remetente, não confirmado para o destinatário); se essa data já passou, hoje.
- **Portais:** GR-PR em https://emitirgrpr.sefa.pr.gov.br/arrecadacao/emitir/guiatela e GNRE na página da Fazenda PR https://www.fazenda.pr.gov.br/Pagina/Emissao-da-guia-nacional-de-recolhimento-de-tributos-estaduais-GNRE, que leva ao Portal Nacional da GNRE (endereços indicados pelo usuário em 17/12/2026).
- **Versão de demonstração (17/12/2026):** cada abertura da janela "Dados digitáveis" com valor definitivo conta 1 uso; a prévia e o "Por que não?" não contam. Depois de 3 usos no dia, a janela dá lugar à tela "ST AutoPR Pro (DEMONSTRAÇÃO)". O botão "Imprimir guia" (PRO) leva à mesma tela. O contador fica só neste navegador (localStorage), zera à meia-noite do computador ou pelo botão "Zerar contador da demonstração". A tela não tem preço, campos de pagamento nem coleta de dados, e o botão Assinar fica desativado.
- **Teste grátis e opinião (18/12/2026):** faixa "TESTE GRÁTIS" no topo de todas as telas, selo na barra lateral, janela de boas-vindas na primeira visita de cada navegador e aviso "VERSÃO DE TESTE GRÁTIS, valores em validação" no PDF e no Excel. O botão "Dar opinião" (na faixa e no canto da tela) abre uma janela que leva a um formulário externo com nome, WhatsApp, empresa e o que a pessoa achou; nada dos dados do app é enviado. O link do formulário fica em `frontend/js/teste.js` (constante `FORMULARIO_OPINIAO`); vazio, o botão mostra "Formulário em preparação".
- **Valor:** vem do cálculo; alterar exige confirmação e o registro guarda o calculado e o informado. A apuração mostra "guia registrada" ou "sem guia registrada" e avisa quando o total registrado difere do calculado.

## ⚠️ Divergência com o enunciado do projeto
O enunciado indica que a Consulta SEFA/PR 007/2025 trata de **aquisições de autopeças de Santa Catarina**. O trecho efetivamente lido trata de outro assunto (MVA reduzida para substituto/atacadista de montadora). **Não foi possível confirmar** que ela cubra o cenário SC→PR; a conferência do texto integral é pendência jurídica.

## NÃO confirmado (pendências para validação humana)
1. **Texto do art. 11 do Anexo IX do RICMS/PR** — base da responsabilidade do destinatário paranaense. Não foi lido. Consequências no sistema: a modalidade `DESTINATARIO_MVA_AJUSTADA` implementa apenas a *estrutura geral* de cálculo, e cada parâmetro precisa ser validado por humano antes de gerar resultado definitivo.
2. **Texto oficial da tabela do art. 28 do Anexo IX do RICMS/PR**: não lido (o sistema de legislação da SEFA/PR não abriu para leitura automática). Falta confirmar que o PR adota todos os itens do Convênio 142/2018 carregados na base.
3. **Alíquota interna antes de 13/03/2024** (19% desde 13/03/2023, Lei 21.308/2022; 18% antes): não cadastrada, porque o texto não foi lido. Notas com emissão anterior ficam sem parâmetro.
4. Se a **MVA ajustada** se aplica no caso do destinatário (art. 11) ou se usa-se a MVA original; se o **IPI** integra a base; qual **ICMS é dedutível** (destacado, legal ou o menor) — são *flags do parâmetro*, não regras fixas no código. O padrão (`MENOR_ENTRE_DESTACADO_E_LEGAL`, IPI integra, MVA ajustada) é conservador e **não é afirmação jurídica**.
5. **Arredondamento da MVA ajustada**: o motor usa 6 casas decimais na fração (4 em %) e ROUND_HALF_UP em centavos. Confirmar se a legislação/SEFA exige outra precisão.
6. **Prazos de recolhimento, GNRE/guia e tratamento de crédito** — fora do escopo desta versão.
7. Resoluções do Senado 22/1989 e 13/2012 (alíquotas interestaduais 7%/12% e 4% para importados) usadas na regra geral de alíquota interestadual — texto não conferido nesta construção.
8. Identificação de NF-e **cancelada**: apenas por evento 110111 homologado ou `cStat` 101/151 no XML; não há consulta à SEFAZ.

## Como alimentar o sistema com segurança
1. Baixar o modelo (Cadastro tributário → *Modelo Excel*).
2. Preencher a partir do texto oficial; informar `REFERENCIA_LEGAL` (código da aba Base legal) e `FUNDAMENTACAO`.
3. Marcar `VALIDADO_JURIDICAMENTE=SIM` somente após revisão humana (exige referência legal).
4. Reapurar; resultados anteriores permanecem no histórico.

## Testes pendentes de validação jurídica
`test_art11_destinatario_sc_pr_resultado_oficial` e `test_mva_por_cest_resolucao_571` estão marcados como *skip* até haver texto legal e resultado esperado confirmados. Os demais testes usam **parâmetros fictícios de teste técnico** (ex.: MVA 40%, alíquota interna 20%) para verificar a aritmética do motor — **não são cálculos fiscais reais**.
