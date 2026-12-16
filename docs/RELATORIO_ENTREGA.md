# Relatório de entrega (16/12/2026)

## Desenvolvido e testado
- Backend Flask completo (auth JWT, empresas isoladas, importação XML/ZIP segura, cadastro tributário com vigência/histórico, motor ICMS-ST, auditoria com 5 status, dashboard, Excel e PDF), migrations Alembic.
- Frontend (Bootstrap 5 + Chart.js): login, dashboard, importação, conferência, planilha com filtros/ordenação/memória de cálculo, cadastro tributário, base legal. Verificado em Chrome real contra a API local (ícones não carregaram só por bloqueio de CDN no sandbox).
- 52 testes automatizados passando; 2 marcados como pendentes de validação jurídica.

## NÃO publicado
- Repositório GitHub, GitHub Pages e Render **não foram criados**: a criação do repositório foi bloqueada pelo modo automático. Não há URLs publicadas.

## Depende de validação humana / credenciais
- Base de autopeças SC → PR carregada em 16/12/2026, pendente de validação — ver LEGISLACAO.md.
- Texto do art. 11 do Anexo IX e Consulta SEFA 007/2025 (o trecho lido não trata de SC→PR).
- Conta Render e variáveis (`CORS_ORIGINS`, `API_URL`).

## Atualização 16/12/2026 — versão gratuita no GitHub Pages
- Removido o Render: o backend Python passou a rodar no navegador (Pyodide), com SQLite no IndexedDB. Sem servidor e sem custo.
- Sem login (cada navegador tem seus dados); botões de Backup, Restaurar e Apagar dados.
- Mudança no backend: `pandas` passou a ser importado só na importação de Excel (para não pesar o carregamento no navegador). Os 52 testes continuam passando.
- O fluxo completo (empresa, importação de XML e ZIP, apuração, Excel, PDF, importação do modelo Excel) foi testado no Pyodide 0.27.7.
- Pendências jurídicas continuam as mesmas (base de autopeças pendente de validação; tabela do art. 28 do Anexo IX não conferida; ver LEGISLACAO.md).
