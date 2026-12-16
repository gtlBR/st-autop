# Manual do usuário
1. **Abrir o site** — não há login. Na primeira visita o navegador baixa o Python e as bibliotecas (alguns segundos). Os dados ficam só neste navegador; use **Backup** para guardar uma cópia e **Restaurar** para carregá-la em outro computador. O botão da lixeira apaga tudo.
2. **Empresa** — botão *+ Empresa*: CNPJ do estabelecimento paranaense (valida dígitos), razão social e regime. Cada empresa tem dados isolados.
3. **Importar XML** — envie XMLs ou um ZIP. O sistema valida, rejeita duplicadas, XML inválido, NF-e de outro destinatário e ZIPs suspeitos; registra tudo no histórico. Eventos de cancelamento (110111) marcam a nota como cancelada.
4. **Conferência de notas** — veja notas e itens extraídos (NCM, CEST, CFOP, CST, valores, frete rateado*). Clique em *Apurar ICMS-ST*.
5. **Apuração ICMS-ST** — planilha com filtros (fornecedor, NF, NCM, CEST, status, texto), ordenação por coluna e totais. Clique numa linha para a **memória de cálculo** (valores, fórmulas, parâmetro/versão/vigência, fundamentação, ocorrências, histórico). Exporte **Excel** ou **PDF**.
6. **Cadastro tributário** (admin) — baixe o modelo Excel, preencha com dados conferidos, importe; ou cadastre manualmente. Parâmetros têm vigência e histórico de alterações.
7. **Base legal** — fontes e status de verificação.

## Status
VERDE validado · AMARELO revisar (inclui simulação preliminar e classificação pendente) · VERMELHO inconsistência · CINZA NCM não localizado (não significa “sem ST”) · AZUL ST já destacado.
Ponto ● ao lado do valor = simulação preliminar (não validada, fora do total apurado).
