const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (v) => (v === null || v === undefined ? "—" : Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }));
const pct = (v) => (v === null || v === undefined ? "—" : (Number(v) * 100).toLocaleString("pt-BR", { maximumFractionDigits: 4 }) + "%");
const fdate = (d) => (d ? d.split("-").reverse().join("/") : "—");
const badge = (s) => `<span class="st st-${esc(s)}">${esc(s === "NAO_APURADO" ? "NÃO APURADO" : s)}</span>`;
const STATUS_HELP = { VERDE: "Validado e calculado", AMARELO: "Revisão necessária", VERMELHO: "Inconsistência fiscal", CINZA: "Não localizado na tabela", AZUL: "ICMS-ST já destacado" };
let charts = [];
const mkChart = (id, cfg) => { const el = document.getElementById(id); if (!el) return; const c = new Chart(el, cfg); charts.push(c); };
const palette = ["#4B1D7A", "#8a4fc7", "#c9b3e3", "#198754", "#f0ad00", "#dc3545", "#0d6efd", "#6c757d"];
const STATUS_COLOR = { VERDE: "#198754", AMARELO: "#f0ad00", VERMELHO: "#dc3545", CINZA: "#9aa0a6", AZUL: "#0d6efd" };

const Views = {
  async dashboard(el, cid) {
    charts.forEach((c) => c.destroy()); charts = [];
    el.innerHTML = '<div class="text-muted">Carregando…</div>';
    const d = await API.req(`/api/companies/${cid}/dashboard`);
    const kpi = (l, v, i) => `<div class="col-6 col-xl-3"><div class="card-kpi"><i class="bi ${i} ico"></i><div class="lbl">${l}</div><div class="val">${v}</div></div></div>`;
    el.innerHTML = `<h4 class="mb-3 text-brand fw-bold">Dashboard</h4><div class="row g-3 mb-3">
      ${kpi("Notas importadas", d.notas_importadas, "bi-file-earmark-text")}${kpi("Itens analisados", d.itens_analisados + " / " + d.itens_total, "bi-list-check")}
      ${kpi("ICMS-ST calculado (definitivo)", money(d.icms_st_calculado), "bi-cash-coin")}${kpi("ICMS-ST preliminar (não validado)", money(d.icms_st_preliminar), "bi-hourglass-split")}
      ${kpi("Produtos sujeitos à ST", d.produtos_sujeitos_st, "bi-box-seam")}${kpi("Sem enquadramento", d.sem_enquadramento, "bi-question-circle")}
      ${kpi("Inconsistências", d.inconsistencias, "bi-exclamation-octagon")}${kpi("Pendentes de revisão", d.pendentes_revisao, "bi-eye")}</div>
      <div class="row g-3 mb-3"><div class="col-lg-6"><div class="panel"><h6>ICMS-ST por período (definitivo)</h6><canvas id="c1" height="200"></canvas></div></div>
      <div class="col-lg-6"><div class="panel"><h6>ICMS-ST por fornecedor (definitivo)</h6><canvas id="c2" height="200"></canvas></div></div>
      <div class="col-lg-6"><div class="panel"><h6>Notas importadas por período</h6><canvas id="c3" height="200"></canvas></div></div>
      <div class="col-lg-6"><div class="panel"><h6>Itens por situação tributária</h6><canvas id="c4" height="200"></canvas></div></div></div>
      <div class="panel"><h6>Últimas apurações</h6>${d.ultimas_apuracoes.length ? `<table class="table table-sm"><thead><tr><th>Versão</th><th>Data</th><th>Itens</th></tr></thead><tbody>${d.ultimas_apuracoes.map((a) => `<tr><td>#${a.versao}</td><td>${new Date(a.data).toLocaleString("pt-BR")}</td><td>${a.itens}</td></tr>`).join("")}</tbody></table>` : '<div class="text-muted">Nenhuma apuração realizada.</div>'}</div>`;
    mkChart("c1", { type: "bar", data: { labels: d.st_por_periodo.map((x) => x.periodo), datasets: [{ label: "R$", data: d.st_por_periodo.map((x) => x.valor), backgroundColor: "#4B1D7A" }] }, options: { plugins: { legend: { display: false } } } });
    mkChart("c2", { type: "bar", data: { labels: d.st_por_fornecedor.map((x) => x.fornecedor), datasets: [{ label: "R$", data: d.st_por_fornecedor.map((x) => x.valor), backgroundColor: "#8a4fc7" }] }, options: { indexAxis: "y", plugins: { legend: { display: false } } } });
    mkChart("c3", { type: "line", data: { labels: d.notas_por_periodo.map((x) => x.periodo), datasets: [{ label: "Notas", data: d.notas_por_periodo.map((x) => x.qtd), borderColor: "#4B1D7A", tension: .3 }] }, options: { plugins: { legend: { display: false } } } });
    const ks = Object.keys(d.por_status);
    mkChart("c4", { type: "doughnut", data: { labels: ks.map((k) => `${k} — ${STATUS_HELP[k] || ""}`), datasets: [{ data: ks.map((k) => d.por_status[k]), backgroundColor: ks.map((k) => STATUS_COLOR[k] || "#999") }] } });
  },

  async importar(el, cid) {
    el.innerHTML = `<h4 class="mb-3 text-brand fw-bold">Importar XML</h4>
      <div class="panel mb-3"><div class="dropzone" id="dz"><i class="bi bi-cloud-arrow-up fs-1 text-brand"></i><div class="fw-semibold">Arraste XMLs ou um ZIP com várias NF-e, ou clique para selecionar</div>
      <div class="small text-muted">Aceita .xml e .zip. Limites e validações de segurança aplicados (XXE, ZIP bomb, tamanho). Os arquivos são processados apenas neste sistema.</div>
      <input type="file" id="fi" multiple accept=".xml,.zip" class="d-none"></div>
      <div class="mt-3 d-flex gap-2"><button class="btn btn-brand" id="btn-up" disabled><i class="bi bi-upload"></i> Enviar <span id="nsel"></span></button></div></div>
      <div id="imp-result"></div><div class="panel mt-3"><h6>Histórico de importações</h6><div id="logs"></div></div>`;
    const fi = el.querySelector("#fi"), dz = el.querySelector("#dz"); let files = [];
    const setFiles = (fl) => { files = [...fl]; const ns = el.querySelector("#nsel"); if (ns) ns.textContent = files.length ? `(${files.length})` : ""; el.querySelector("#btn-up").disabled = !files.length; };
    dz.onclick = () => fi.click(); fi.onchange = () => setFiles(fi.files);
    dz.ondragover = (e) => { e.preventDefault(); dz.classList.add("drag"); }; dz.ondragleave = () => dz.classList.remove("drag");
    dz.ondrop = (e) => { e.preventDefault(); dz.classList.remove("drag"); setFiles(e.dataTransfer.files); };
    const loadLogs = async () => {
      const l = await API.req(`/api/companies/${cid}/import-logs`);
      el.querySelector("#logs").innerHTML = l.length ? `<div class="table-wrap"><table class="table table-sm"><thead><tr><th>Data</th><th>Arquivo</th><th>Resultado</th><th>Mensagem</th></tr></thead><tbody>${l.map((x) => `<tr><td>${new Date(x.data).toLocaleString("pt-BR")}</td><td>${esc(x.arquivo)}</td><td><span class="st st-${{ OK: "VERDE", DUPLICADO: "AMARELO", ERRO: "VERMELHO", CANCELAMENTO: "AZUL", IGNORADO: "CINZA" }[x.resultado] || "CINZA"}">${esc(x.resultado)}</span></td><td>${esc(x.mensagem)}</td></tr>`).join("")}</tbody></table></div>` : '<div class="text-muted">Sem importações.</div>';
    };
    el.querySelector("#btn-up").onclick = async () => {
      const fd = new FormData(); files.forEach((f) => fd.append("files", f));
      const b = el.querySelector("#btn-up"); b.disabled = true; b.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Processando…';
      try {
        const r = await API.req(`/api/companies/${cid}/import`, { method: "POST", body: fd });
        el.querySelector("#imp-result").innerHTML = `<div class="alert alert-info">${Object.entries(r.resumo).map(([k, v]) => `<b>${esc(k)}</b>: ${v}`).join(" · ")} — <a href="#notas" class="alert-link">conferir notas</a></div>`;
        b.innerHTML = '<i class="bi bi-upload"></i> Enviar <span id="nsel"></span>'; setFiles([]); fi.value = ""; loadLogs();
      } catch (e) { App.toast(e.message, "danger"); b.innerHTML = '<i class="bi bi-upload"></i> Enviar <span id="nsel"></span>'; b.disabled = !files.length; }
    };
    loadLogs();
  },

  async notas(el, cid) {
    const inv = await API.req(`/api/companies/${cid}/invoices`);
    el.innerHTML = `<div class="d-flex flex-wrap align-items-center mb-3 gap-2"><h4 class="text-brand fw-bold mb-0">Conferência das notas importadas</h4>
      <button class="btn btn-brand ms-auto" id="btn-apurar"><i class="bi bi-calculator"></i> Apurar ICMS-ST</button></div>
      <div class="panel"><div class="table-wrap"><table class="table table-hover table-sm"><thead><tr><th>NF</th><th>Fornecedor</th><th>UF</th><th>Emissão</th><th class="text-end">Produtos</th><th class="text-end">ICMS</th><th class="text-end">ICMS-ST destacado</th><th class="text-end">ICMS-ST apurado</th><th>Itens</th><th>Situação</th><th></th></tr></thead>
      <tbody>${inv.map((i) => `<tr><td>${esc(i.numero)}/${esc(i.serie)}</td><td>${esc(i.fornecedor)}</td><td>${esc(i.uf)}</td><td>${fdate(i.data)}</td><td class="text-end">${money(i.v_prod)}</td><td class="text-end">${money(i.v_icms)}</td><td class="text-end">${money(i.v_icms_st)}</td><td class="text-end fw-semibold">${i.icms_st_apurado === null || i.icms_st_apurado === undefined ? "—" : money(i.icms_st_apurado) + (i.icms_st_definitivo ? "" : ' <span title="Simulação preliminar" class="text-warning">●</span>')}</td><td>${i.itens}</td><td>${i.cancelada ? badge("VERMELHO").replace("VERMELHO", "CANCELADA") : esc(i.status)}</td><td class="text-nowrap"><button class="btn btn-sm btn-outline-brand" data-id="${i.id}">Itens</button> <button class="btn btn-sm btn-outline-danger" data-del="${i.id}" data-nf="${esc(i.numero)}" data-forn="${esc(i.fornecedor)}" title="Excluir esta nota"><i class="bi bi-trash"></i></button></td></tr>`).join("") || '<tr><td colspan="11" class="text-muted">Nenhuma nota importada.</td></tr>'}</tbody></table></div></div>`;
    el.querySelectorAll("button[data-id]").forEach((b) => (b.onclick = async () => {
      const d = await API.req(`/api/companies/${cid}/invoices/${b.dataset.id}`);
      App.modal(`NF ${esc(d.numero)} — ${esc(d.emitente)} (${esc(d.emit_uf)})`, `<div class="small mb-2 mono">Chave: ${esc(d.chave)}<br>Natureza: ${esc(d.natureza)} · Emissão ${fdate(d.data_emissao)} · Protocolo cStat ${esc(d.protocolo)}</div>
        <div class="table-wrap"><table class="table table-sm"><thead><tr><th>#</th><th>Código</th><th>Descrição</th><th>NCM</th><th>CEST</th><th>CFOP</th><th>CST</th><th>Qtd</th><th>Valor</th><th>Frete</th><th>IPI</th><th>ICMS</th><th>ICMS-ST</th></tr></thead><tbody>
        ${d.itens.map((x) => `<tr><td>${x.n_item}</td><td>${esc(x.codigo)}</td><td>${esc(x.descricao)}</td><td>${esc(x.ncm)}</td><td>${esc(x.cest || "—")}</td><td>${esc(x.cfop)}</td><td>${esc(x.cst)}</td><td>${x.quantidade}</td><td>${money(x.v_prod)}</td><td>${money(x.v_frete)}${x.frete_rateado ? " *" : ""}</td><td>${money(x.v_ipi)}</td><td>${money(x.v_icms)}</td><td>${money(x.v_icms_st)}</td></tr>`).join("")}</tbody></table></div><div class="small text-muted">* frete rateado proporcionalmente ao valor dos produtos.</div>`);
    }));
    el.querySelectorAll("button[data-del]").forEach((b) => (b.onclick = async () => {
      if (!confirm(`Excluir a NF ${b.dataset.nf} de ${b.dataset.forn}?\n\nOs itens e os cálculos desta nota saem do sistema neste navegador. Para trazê-la de volta, envie o XML de novo.`)) return;
      try { await API.req(`/api/companies/${cid}/invoices/${b.dataset.del}`, { method: "DELETE" }); App.toast(`NF ${b.dataset.nf} excluída`); Views.notas(el, cid); }
      catch (e) { App.toast(e.message, "danger"); }
    }));
    el.querySelector("#btn-apurar").onclick = async (ev) => {
      const b = ev.currentTarget; b.disabled = true; b.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Apurando…';
      try { const r = await API.req(`/api/companies/${cid}/apuracao`, { method: "POST", body: {} }); App.toast(`Apuração concluída: ${r.itens_apurados} itens em ${r.notas} notas`); location.hash = "#apuracao"; }
      catch (e) { App.toast(e.message, "danger"); b.disabled = false; }
    };
  },

  async apuracao(el, cid) {
    const st = { page: 1, size: 50, sort: "data", dir: "asc", f: {} };
    el.innerHTML = `<div class="d-flex flex-wrap align-items-center mb-3 gap-2"><h4 class="text-brand fw-bold mb-0">Planilha de apuração</h4>
      <div class="ms-auto d-flex gap-2"><button class="btn btn-outline-brand btn-sm" id="x-xlsx"><i class="bi bi-file-earmark-excel"></i> Excel</button><button class="btn btn-outline-brand btn-sm" id="x-pdf"><i class="bi bi-file-earmark-pdf"></i> PDF</button></div></div>
      <div class="panel mb-3"><div class="row g-2">
        <div class="col-6 col-md-3"><input class="form-control form-control-sm" id="f-fornecedor" placeholder="Fornecedor / CNPJ"></div>
        <div class="col-6 col-md-2"><input class="form-control form-control-sm" id="f-nf" placeholder="NF"></div>
        <div class="col-6 col-md-2"><input class="form-control form-control-sm" id="f-ncm" placeholder="NCM"></div>
        <div class="col-6 col-md-2"><input class="form-control form-control-sm" id="f-cest" placeholder="CEST"></div>
        <div class="col-6 col-md-3"><select class="form-select form-select-sm" id="f-status"><option value="">Todos os status</option>${["VERDE", "AMARELO", "VERMELHO", "CINZA", "AZUL"].map((s) => `<option value="${s}">${s} — ${STATUS_HELP[s]}</option>`).join("")}</select></div>
        <div class="col-12 col-md-6"><input class="form-control form-control-sm" id="f-q" placeholder="Pesquisar produto / código"></div>
        <div class="col-12 col-md-2"><button class="btn btn-brand btn-sm w-100" id="f-go"><i class="bi bi-search"></i> Filtrar</button></div></div></div>
      <div class="panel mb-3"><div class="d-flex align-items-center mb-2"><h6 class="mb-0">ICMS-ST por nota</h6><span class="small text-muted ms-2">o recolhimento é feito nota a nota; clique na nota para ver os itens</span></div><div class="table-wrap" id="pornota"></div></div>
      <div class="row g-2 mb-3" id="totais"></div><div class="panel"><div class="table-wrap"><table class="table table-hover table-sm mb-0"><thead><tr id="thead"></tr></thead><tbody id="tbody"></tbody></table></div>
      <div class="d-flex justify-content-between align-items-center mt-2"><div class="small text-muted" id="pginfo"></div><div class="btn-group btn-group-sm"><button class="btn btn-outline-secondary" id="pg-prev">‹</button><button class="btn btn-outline-secondary" id="pg-next">›</button></div></div></div>`;
    const cols = [["nf", "NF"], ["fornecedor", "Fornecedor"], ["data", "Data"], ["produto", "Produto"], ["ncm", "NCM"], ["cest", "CEST"], ["cfop", "CFOP"], ["cst", "CST"], ["valor_produto", "Valor produto"], ["mva", "MVA"], ["aliquota_interna", "Alq. interna"], ["base_st", "Base ST"], ["icms_proprio", "ICMS próprio"], ["icms_st", "ICMS-ST"], ["status", "Status"]];
    el.querySelector("#thead").innerHTML = cols.map(([k, l]) => `<th data-k="${k}">${l} <i class="bi bi-arrow-down-up small"></i></th>`).join("");
    const qs = () => new URLSearchParams({ ...st.f, sort: st.sort, dir: st.dir, page: st.page, size: st.size }).toString();
    const load = async () => {
      const r = await API.req(`/api/companies/${cid}/items?${qs()}`);
      el.querySelector("#tbody").innerHTML = r.itens.map((i) => `<tr style="cursor:pointer" data-id="${i.item_id}"><td>${esc(i.nf)}</td><td>${esc(i.fornecedor)}</td><td>${fdate(i.data)}</td><td style="min-width:320px">${esc(i.produto)}${(i.avisos || []).map((a) => `<div class="small ${a.severidade === "VERMELHO" ? "text-danger" : a.severidade === "AMARELO" ? "text-warning-emphasis" : "text-muted"}"><i class="bi ${a.severidade === "VERMELHO" ? "bi-exclamation-triangle-fill" : "bi-info-circle"}"></i> ${esc(a.mensagem)}</div>`).join("")}</td><td>${esc(i.ncm)}</td><td>${esc(i.cest || "—")}</td><td>${esc(i.cfop)}</td><td>${esc(i.cst)}</td><td class="text-end">${money(i.valor_produto)}</td><td>${pct(i.mva)}</td><td>${pct(i.aliquota_interna)}</td><td class="text-end">${money(i.base_st)}</td><td class="text-end">${money(i.icms_proprio)}</td><td class="text-end fw-semibold">${money(i.icms_st)}${i.icms_st !== null && !i.definitivo ? ' <span title="Simulação preliminar" class="text-warning">●</span>' : ""}</td><td>${badge(i.status)}</td></tr>`).join("") || '<tr><td colspan="15" class="text-muted p-3">Nenhum item. Importe XMLs e execute a apuração.</td></tr>';
      const t = r.totais;
      el.querySelector("#totais").innerHTML = [["Itens na lista", r.total], ["Pendentes de revisão", t.pendentes], ["Com divergência", t.divergencias]].map(([l, v]) => `<div class="col-6 col-md"><div class="card-kpi py-2"><div class="lbl">${l}</div><div class="fw-bold text-brand">${v}</div></div></div>`).join("");
      el.querySelector("#pginfo").textContent = `${r.total} itens · página ${r.page}/${Math.max(1, Math.ceil(r.total / r.size))}`;
      el.querySelector("#pg-prev").disabled = r.page <= 1; el.querySelector("#pg-next").disabled = r.page * r.size >= r.total;
      el.querySelectorAll("#tbody tr[data-id]").forEach((tr) => (tr.onclick = () => Views.memoria(cid, tr.dataset.id)));
    };
    const loadNotas = async () => {
      const n = await API.req(`/api/companies/${cid}/apuracao/por-nota`);
      const ap = n.filter((x) => x.apurada);
      el.querySelector("#pornota").innerHTML = ap.length ? `<table class="table table-sm table-hover mb-0"><thead><tr><th>NF</th><th>Fornecedor</th><th>Emissão</th><th class="text-end">Itens calculados</th><th class="text-end">ICMS-ST destacado no XML</th><th class="text-end">ICMS-ST da nota</th><th>Tipo</th><th>Divergências</th></tr></thead><tbody>${ap.map((x) => `<tr style="cursor:pointer" data-nf="${esc(x.numero)}"><td>${esc(x.numero)}/${esc(x.serie)}</td><td>${esc(x.fornecedor)}</td><td>${fdate(x.data)}</td><td class="text-end">${x.itens_calculados} de ${x.itens}${x.itens_sem_calculo ? ` <span class="text-warning-emphasis small">(${x.itens_sem_calculo} sem cálculo)</span>` : ""}</td><td class="text-end">${money(x.icms_st_destacado)}</td><td class="text-end fw-bold text-brand">${money(x.icms_st_total)}</td><td>${x.tudo_definitivo ? badge("VERDE").replace("VERDE", "DEFINITIVO") : '<span class="st st-AMARELO" title="Cadastro tributário ainda não validado">PRELIMINAR</span>'}</td><td>${x.divergencias ? `<span class="text-danger">${x.divergencias} item(ns)</span>` : "—"}</td></tr>`).join("")}</tbody></table>` : `<div class="text-muted small">${n.length ? "Notas importadas ainda não apuradas: clique em Apurar ICMS-ST na Conferência de notas." : "Nenhuma nota importada."}</div>`;
      el.querySelectorAll("#pornota tr[data-nf]").forEach((tr) => (tr.onclick = () => { el.querySelector("#f-nf").value = tr.dataset.nf; el.querySelector("#f-go").click(); }));
    };
    loadNotas().catch((e) => App.toast(e.message, "danger"));
    el.querySelector("#f-go").onclick = () => { st.f = {}; ["fornecedor", "nf", "ncm", "cest", "status", "q"].forEach((k) => { const v = el.querySelector("#f-" + k).value.trim(); if (v) st.f[k] = v; }); st.page = 1; load().catch((e) => App.toast(e.message, "danger")); };
    el.querySelectorAll("#thead th").forEach((th) => (th.onclick = () => { st.dir = st.sort === th.dataset.k && st.dir === "asc" ? "desc" : "asc"; st.sort = th.dataset.k; load(); }));
    el.querySelector("#pg-prev").onclick = () => { st.page--; load(); }; el.querySelector("#pg-next").onclick = () => { st.page++; load(); };
    const dl = async (kind, name) => { try { const b = await API.req(`/api/companies/${cid}/export/${kind}?${new URLSearchParams(st.f)}`, { raw: true }); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = name; a.click(); URL.revokeObjectURL(a.href); } catch (e) { App.toast(e.message, "danger"); } };
    el.querySelector("#x-xlsx").onclick = () => dl("xlsx", "apuracao_icms_st.xlsx"); el.querySelector("#x-pdf").onclick = () => dl("pdf", "relatorio_icms_st.pdf");
    await load();
  },

  async memoria(cid, itemId) {
    const d = await API.req(`/api/companies/${cid}/items/${itemId}/memoria`);
    const m = d.memoria || {};
    const labels = { tipo: "Tipo de resultado", modalidade: "Modalidade", valor_mercadoria: "Valor da mercadoria", desconto: "Desconto", valor_operacao: "Valor da operação", frete: "Frete", seguro: "Seguro", outras_despesas: "Outras despesas", ipi: "IPI (NF-e)", ipi_integra_base: "IPI integra a base?", base_origem: "Base de origem", mva_original: "MVA original", mva_utilizada: "MVA utilizada", mva_formula: "Fórmula da MVA", aliquota_interestadual: "Alíquota interestadual", aliquota_interestadual_fonte: "Fonte da alíquota interestadual", aliquota_interna: "Alíquota interna", base_st: "Base de cálculo ST", formula_base_st: "Fórmula base ST", icms_st_bruto: "ICMS-ST bruto", formula_icms_bruto: "Fórmula ICMS bruto", criterio_deducao: "Critério de dedução", icms_destacado_nf: "ICMS destacado na NF-e", icms_legal_calculado: "ICMS legal calculado", icms_dedutivel: "ICMS dedutível", icms_st: "ICMS-ST apurado", formula_icms_st: "Fórmula ICMS-ST", cst_csosn: "CST/CSOSN na NF-e", remetente_simples_nacional: "Remetente do Simples Nacional?", modo: "Modo", fundamentacao: "Fundamentação legal", parametro_versao: "Versão do parâmetro", vigencia: "Vigência", resultado_validacao: "Resultado da validação", arredondamento: "Arredondamento", observacao: "Observação", motivo: "Motivo (sem cálculo)" };
    const rows = Object.keys(labels).filter((k) => m[k] !== undefined && m[k] !== null).map((k) => `<tr><td>${labels[k]}</td><td class="mono">${esc(typeof m[k] === "object" ? JSON.stringify(m[k]) : m[k])}</td></tr>`).join("");
    const mot = (m.motivos_classificacao || []).map((x) => `<li>${esc(x)}</li>`).join("");
    App.modal(`Memória de cálculo — NF ${esc(d.item.nf)} item ${esc(d.item.n_item)}`, `<div class="mb-2"><b>${esc(d.item.produto)}</b> ${badge(d.item.status)}<div class="small text-muted">NCM ${esc(d.item.ncm)} · CEST ${esc(d.item.cest || "—")} · Classificação: ${esc(d.item.classificacao || "não apurado")}</div></div>
      ${!m.base_st ? '<div class="alert alert-warning small">Sem cálculo para este item.</div>' : ""}
      ${d.ocorrencias.length ? `<h6 class="text-brand">Ocorrências de auditoria</h6><ul class="small">${d.ocorrencias.map((o) => `<li>${badge(o.severidade)} <b>${esc(o.codigo)}</b> — ${esc(o.mensagem)}</li>`).join("")}</ul>` : ""}
      ${mot ? `<ul class="small text-muted">${mot}</ul>` : ""}<table class="table table-sm mem-table"><tbody>${rows}</tbody></table>
      <h6 class="text-brand mt-3">Histórico de apurações do item</h6><table class="table table-sm small"><tbody>${d.historico.map((h) => `<tr><td>${new Date(h.data).toLocaleString("pt-BR")}</td><td>${badge(h.status)}</td><td>${money(h.icms_st)}</td><td>versão #${h.versao_calculo}${h.vigente ? " (vigente)" : ""}</td></tr>`).join("")}</tbody></table>`);
  },

  async tributario(el, cid) {
    const isAdmin = App.user.role === "admin";
    const list = await API.req("/api/tax/classifications");
    const base = await API.req("/api/tax/base-autopecas");
    el.innerHTML = `<div class="d-flex flex-wrap align-items-center mb-3 gap-2"><h4 class="text-brand fw-bold mb-0">Cadastro tributário de autopeças</h4>
      <div class="ms-auto d-flex gap-2"><button class="btn btn-sm btn-outline-brand" id="b-tpl"><i class="bi bi-download"></i> Modelo Excel</button>
      ${isAdmin ? '<button class="btn btn-sm btn-brand" id="b-imp"><i class="bi bi-upload"></i> Importar Excel</button><button class="btn btn-sm btn-brand" id="b-new"><i class="bi bi-plus"></i> Novo enquadramento</button><input type="file" id="fx" accept=".xlsx" class="d-none">' : ""}</div></div>
      <div class="alert alert-info small">${base.carregada ? `<b>Base de autopeças SC → PR carregada</b> (${base.linhas} linhas, CEST do segmento 01 do Convênio ICMS 142/2018): MVA original 71,78% (Res. SEFA 571/2019, art. 5º, II) e alíquota interna 19,5% (desde 13/03/2024), com a fonte de cada linha. Ela entra como <b>pendente e não validada</b>, porque a tabela do art. 28 do Anexo IX do RICMS/PR não foi conferida no texto oficial: o sistema gera <b>simulação preliminar</b>, e a apuração só fica <b>definitiva</b> depois da sua validação. Detalhes na aba <i>Base legal</i>.` : "A base de autopeças SC → PR ainda não foi carregada neste navegador."}
      ${base.linhas ? `<div class="mt-1">Confirmadas: ${base.confirmadas} de ${base.linhas} · parâmetros validados: ${base.parametros_validados}</div>` : ""}</div>
      <div class="d-flex gap-2 mb-2"><input class="form-control form-control-sm" id="f-q" placeholder="Filtrar por NCM, CEST ou descrição" style="max-width:360px">
      ${isAdmin && base.linhas && base.confirmadas < base.linhas ? '<button class="btn btn-sm btn-outline-brand" id="b-val"><i class="bi bi-check2-square"></i> Validar base de autopeças</button>' : ""}
      ${isAdmin && !base.carregada ? '<button class="btn btn-sm btn-brand" id="b-load"><i class="bi bi-database-add"></i> Carregar base de autopeças</button>' : ""}</div>
      <div class="panel"><div class="table-wrap"><table class="table table-sm table-hover"><thead><tr><th>NCM</th><th>CEST</th><th>Descrição legal</th><th>Situação</th><th>Parâmetros</th><th></th></tr></thead><tbody>
      ${list.map((c) => `<tr data-q="${esc((c.ncm + " " + (c.cest || "") + " " + (c.descricao_legal || "")).toLowerCase())}" title="${esc(c.observacoes || "")}"><td>${esc(c.ncm)}</td><td>${esc(c.cest || "—")}</td><td>${esc(c.descricao_legal)}</td><td>${esc(c.situacao)}</td><td class="small">${c.parametros.map((p) => `${esc(p.uf_origem)}→${esc(p.uf_destino)} MVA ${p.mva_original !== null ? (p.mva_original * 100).toFixed(2) + "%" : "—"} · alq ${p.aliquota_interna !== null ? (p.aliquota_interna * 100).toFixed(2) + "%" : "—"} · ${fdate(p.vigencia_inicio)}… · v${p.versao} ${p.validado_juridicamente ? '<span class="st st-VERDE">validado</span>' : '<span class="st st-AMARELO">não validado</span>'}`).join("<br>") || "—"}</td>
      <td>${isAdmin ? `<button class="btn btn-sm btn-outline-brand" data-par="${c.id}">+ parâmetro</button>` : ""}</td></tr>`).join("") || '<tr><td colspan="6" class="text-muted p-3">Sem enquadramentos cadastrados.</td></tr>'}</tbody></table></div></div>`;
    el.querySelector("#f-q").oninput = (e) => { const q = e.target.value.trim().toLowerCase().replace(/\./g, ""); el.querySelectorAll("tr[data-q]").forEach((tr) => (tr.style.display = !q || tr.dataset.q.replace(/\./g, "").includes(q) ? "" : "none")); };
    el.querySelector("#b-tpl").onclick = async () => { const b = await API.req("/api/tax/template.xlsx", { raw: true }); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "modelo_enquadramento_st_autopr.xlsx"; a.click(); };
    if (!isAdmin) return;
    const bv = el.querySelector("#b-val");
    if (bv) bv.onclick = async () => {
      if (!confirm("Validar a base de autopeças?\n\nIsto marca todas as linhas da base como CONFIRMADAS e os parâmetros como VALIDADOS JURIDICAMENTE, e a apuração passa a ser DEFINITIVA.\n\nFaça isso só depois de conferir a tabela do art. 28 do Anexo IX do RICMS/PR, a alíquota e o critério do art. 11. A validação fica registrada no histórico de cada parâmetro.")) return;
      try { const r = await API.req("/api/tax/base-autopecas/validar", { method: "POST", body: { confirmo: true } }); App.toast(`${r.parametros_validados} parâmetros validados. Reapure as empresas para atualizar os resultados.`, "success"); Views.tributario(el, cid); } catch (e) { App.toast(e.message, "danger"); }
    };
    const bl = el.querySelector("#b-load");
    if (bl) bl.onclick = async () => { const r = await API.req("/api/tax/base-autopecas/carregar", { method: "POST", body: {} }); App.toast(`${r.criados} linhas carregadas`, "success"); Views.tributario(el, cid); };
    const fx = el.querySelector("#fx"); el.querySelector("#b-imp").onclick = () => fx.click();
    fx.onchange = async () => { const fd = new FormData(); fd.append("file", fx.files[0]); try { const r = await API.req("/api/tax/import-excel", { method: "POST", body: fd }); App.toast(`Criados ${r.criados}, atualizados ${r.atualizados}, erros ${r.erros.length}` + (r.erros.length ? " — " + r.erros.slice(0, 3).map((e) => `L${e.linha}: ${e.erro}`).join("; ") : ""), r.erros.length ? "warning" : "success"); Views.tributario(el, cid); } catch (e) { App.toast(e.message, "danger"); } };
    el.querySelector("#b-new").onclick = () => App.form("Novo enquadramento", [["ncm", "NCM (4 a 8 dígitos)"], ["cest", "CEST"], ["descricao_legal", "Descrição legal"], ["palavras_chave", "Palavras-chave (separadas por ;)"], ["item_convenio_142", "Item Conv. ICMS 142/2018"], ["item_anexo_ix", "Item Anexo IX RICMS/PR"], ["situacao", "Situação (CONFIRMADO | PENDENTE | NAO_ENQUADRADO)", "PENDENTE"]], async (v) => { await API.req("/api/tax/classifications", { method: "POST", body: v }); Views.tributario(el, cid); });
    el.querySelectorAll("button[data-par]").forEach((b) => (b.onclick = () => App.form("Novo parâmetro (percentuais em %, ex.: 71,78)", [["mva_original", "MVA original %"], ["aliquota_interna", "Alíquota interna %"], ["aliquota_interestadual", "Alíquota interestadual % (opcional)"], ["uf_origem", "UF origem", "SC"], ["uf_destino", "UF destino", "PR"], ["vigencia_inicio", "Início da vigência (AAAA-MM-DD)"], ["vigencia_fim", "Fim da vigência (opcional)"], ["legal_reference", "Código da referência legal"], ["fundamentacao", "Fundamentação (dispositivo)"], ["validado_juridicamente", "Validado juridicamente? (sim/nao)", "nao"]], async (v) => { v.validado_juridicamente = /^s/i.test(v.validado_juridicamente || ""); ["mva_original", "aliquota_interna", "aliquota_interestadual"].forEach((k) => { if (v[k]) v[k] = v[k].replace(",", "."); }); await API.req(`/api/tax/classifications/${b.dataset.par}/parameters`, { method: "POST", body: v }); Views.tributario(el, cid); })));
  },

  async legal(el) {
    const refs = await API.req("/api/tax/legal-references");
    el.innerHTML = `<h4 class="mb-3 text-brand fw-bold">Base legal e status de verificação</h4><div class="row g-3">${refs.map((r) => `<div class="col-lg-6"><div class="panel h-100"><div class="d-flex justify-content-between"><b>${esc(r.titulo)}</b><span class="st st-${{ CONFIRMADA: "VERDE", PARCIAL: "AMARELO", PENDENTE: "CINZA" }[r.status_verificacao]}">${esc(r.status_verificacao)}</span></div><div class="small text-muted">${esc(r.dispositivo)}</div><p class="small mt-2 mb-1">${esc(r.observacao)}</p>${r.fonte_url ? `<a class="small" href="${esc(r.fonte_url)}" target="_blank" rel="noopener noreferrer">Fonte</a>` : ""}</div></div>`).join("")}</div>`;
  },
};
