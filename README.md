# ST AutoPR — Inteligência Tributária · ICMS-ST Autopeças Paraná

Aplicação web para **importar NF-e (XML/ZIP), enquadrar autopeças, calcular e auditar o ICMS-ST** devido por empresa destinatária no Paraná em compras interestaduais (principalmente de Santa Catarina), com **memória de cálculo por item**, exportação **Excel/PDF** e trilha de auditoria.

> ⚠️ **Leia antes de usar em produção.** O sistema é uma ferramenta de auditoria, **não substitui análise jurídica**. Desde 16/12/2026 o sistema traz uma **base de autopeças SC → PR** (CEST segmento 01, MVA 71,78%, alíquota interna 19,5% desde 13/03/2024), com a fonte de cada linha. Ela entra **pendente de validação** e só gera cálculo definitivo depois que um administrador conferir e clicar em *Validar base de autopeças*. Veja [docs/LEGISLACAO.md](docs/LEGISLACAO.md) (fontes consultadas, limitações e pendências).

## Como funciona o rigor tributário
- Cálculo **definitivo** só ocorre quando: enquadramento `CONFIRMADO` + parâmetro vigente na data de emissão + parâmetro marcado **validado juridicamente** (com referência legal).
- Parâmetro não validado ⇒ **simulação preliminar** (identificada, fora do total apurado).
- NCM não encontrado ⇒ status **CINZA – não localizado** (jamais “não tributado”).
- ST já destacado na NF-e ⇒ **AZUL**: valor devido pelo destinatário zerado para evitar duplicidade; cálculo feito só para conferência.
- Cálculos antigos ficam imutáveis (snapshot do parâmetro na memória); mudar parâmetro exige nova apuração.

## Roda 100% no navegador, sem custo
O site fica no **GitHub Pages** (grátis) e o backend Python roda **dentro do navegador** pelo [Pyodide](https://pyodide.org): o mesmo motor tributário, leitor de XML, auditoria e geradores de Excel/PDF do `backend/`, sem servidor, sem Render e sem banco pago.
- Os XMLs **não saem do computador** de quem usa o site.
- Os dados (empresas, notas, cadastro tributário, apurações) ficam num SQLite guardado no próprio navegador (IndexedDB). Cada pessoa/navegador tem os seus dados. Use **Backup** e **Restaurar** para guardar uma cópia ou levar para outro computador.
- Não há login: quem abre o site trabalha com os dados do próprio navegador.
- A primeira visita baixa o Python e as bibliotecas (alguns segundos); depois o navegador guarda em cache.

## Estrutura
```
backend/   Flask + SQLAlchemy + motor tributário (app/tax_engine) + leitor XML (app/xml_parser) + auditoria + relatórios
frontend/  HTML/CSS/JS (Bootstrap 5, Chart.js) + js/api.js e py/bridge.py (carregam o backend no navegador via Pyodide)
scripts/build_site.sh  monta o site em _site/ (frontend + backend.zip)
docs/      LEGISLACAO, ARQUITETURA, INSTALACAO, DEPLOY, MANUAL_USUARIO
.github/workflows/  publicação no GitHub Pages (branch gh-pages) e CI dos testes
```

## Rodar localmente
```bash
bash scripts/build_site.sh && cd _site && python3 -m http.server 8080   # abra http://localhost:8080
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && python -m pytest -q  # testes
```
Detalhes: [docs/INSTALACAO.md](docs/INSTALACAO.md). Publicação: [docs/DEPLOY.md](docs/DEPLOY.md). Uso: [docs/MANUAL_USUARIO.md](docs/MANUAL_USUARIO.md).

## Estado da entrega
Ver o relatório de entrega em [docs/RELATORIO_ENTREGA.md](docs/RELATORIO_ENTREGA.md).
