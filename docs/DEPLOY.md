# Publicação (gratuita)
Arquitetura: site estático no **GitHub Pages** com o backend Python rodando no navegador (Pyodide). Não há servidor, Render, Railway nem banco de dados pago.

## Como o site é publicado
1. A cada push em `main`, o workflow `deploy-pages.yml` roda `scripts/build_site.sh`, que copia `frontend/` e empacota `backend/app` + `backend/config.py` em `py/backend.zip`.
2. O resultado vai para o branch `gh-pages`.
3. No GitHub: *Settings → Pages → Build and deployment → Source: Deploy from a branch → Branch: `gh-pages` / `(root)`* (só uma vez).
4. Endereço: `https://USUARIO.github.io/st-autop/`.

## Custos e limites
- GitHub Pages em repositório público: grátis.
- Pyodide e bibliotecas vêm do CDN jsDelivr e do PyPI, ambos gratuitos; o navegador guarda em cache.
- Os dados ficam no navegador de cada pessoa. Limpar os dados do site no navegador apaga tudo; por isso existe o botão **Backup**.
- Não há usuários nem senhas: cada navegador é um ambiente separado. Para trabalho em equipe com dados compartilhados seria preciso um servidor (o `backend/` continua pronto para isso, mas não é usado no site).
