# Base legal — fontes consultadas, limitações e pendências

Metodologia: nenhum dispositivo, alíquota, MVA, CEST ou NCM foi inventado. Onde o texto oficial não pôde ser lido, isso está registrado aqui e no sistema (aba **Base legal**, tabela `legal_references`).

## Confirmado nesta construção (com a fonte efetivamente lida)
| Item | Situação | Fonte |
|---|---|---|
| Fórmula da MVA ajustada: `[(1+MVA ST original) × (1−ALQ inter) / (1−ALQ intra)] − 1` (art. 1º, §5º, Anexo IX RICMS/PR) | Confirmada em duas Consultas SEFA/PR (nº 6/2025 e nº 19/2022) | legisweb.com.br (reprodução das Consultas) |
| Decreto PR 4.380/2020: dá nova redação ao §5º do art. 28 do Anexo IX, **excluindo SC** da ST de autopeças nas operações para o PR e remetendo ao **art. 11** do Anexo IX; efeitos desde **01/04/2020** | Confirmada (fonte secundária: contabeis.com.br) | https://www.contabeis.com.br/legislacao/5599717/decreto-4380-2020/ |
| SC denunciou os Protocolos ICMS 41/08 e 97/10, efeitos 01/04/2020 | Confirmada na exposição de motivos da SEF/SC (Decreto SC 479/2020) | legislacao.sef.sc.gov.br |
| Consulta SEFA/PR nº 007/2025 (20/03/2025): trecho lido trata de **MVA reduzida (36,56%) vs 71,78%** para atacadista controlada por fabricante de veículos (arts. 28 a 30 do Anexo IX) | Lida parcialmente | sefanet.pr.gov.br (PDF) |

## ⚠️ Divergência com o enunciado do projeto
O enunciado indica que a Consulta SEFA/PR 007/2025 trata de **aquisições de autopeças de Santa Catarina**. O trecho efetivamente lido trata de outro assunto (MVA reduzida para substituto/atacadista de montadora). **Não foi possível confirmar** que ela cubra o cenário SC→PR; a conferência do texto integral é pendência jurídica.

## NÃO confirmado (pendências para validação humana)
1. **Texto do art. 11 do Anexo IX do RICMS/PR** — base da responsabilidade do destinatário paranaense. Não foi lido. Consequências no sistema: a modalidade `DESTINATARIO_MVA_AJUSTADA` implementa apenas a *estrutura geral* de cálculo, e cada parâmetro precisa ser validado por humano antes de gerar resultado definitivo.
2. **Tabela de MVA ST original por item/CEST/NCM (Resolução SEFA 571/2019 e alterações)** e **alíquota interna** aplicável por item — não carregadas. Valores citados em fontes (ex.: 71,78% e 36,56% na Consulta 7/2025; 19,5% em sites de terceiros) **não foram usados**.
3. **Lista de itens/CEST/NCM do Convênio ICMS 142/2018 (Anexo de autopeças)** e correspondência com o Anexo IX — não carregadas.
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
