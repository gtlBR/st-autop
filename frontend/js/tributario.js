// Cadastro tributário: tela guiada, com janelas (modais) para ver, editar e incluir itens e parâmetros.
const Trib = {
  st: { q: "", filtro: "todos" },
  list: [], base: {}, refs: [], el: null, cid: null, onDone: null,

  fNcm: (n) => { const s = String(n || ""); return s.length === 8 ? `${s.slice(0, 4)}.${s.slice(4, 6)}.${s.slice(6)}` : s; },
  fCest: (c) => { const s = String(c || ""); return s.length === 7 ? `${s.slice(0, 2)}.${s.slice(2, 5)}.${s.slice(5)}` : s || "—"; },
  fPct: (v) => (v === null || v === undefined ? "—" : (v * 100).toLocaleString("pt-BR", { maximumFractionDigits: 4 }) + "%"),
  inPct: (v) => (v === null || v === undefined ? "" : (Math.round(v * 1e6) / 1e4).toLocaleString("pt-BR", { maximumFractionDigits: 4, useGrouping: false })),
  SIT: { CONFIRMADO: ["Confirmado", "VERDE", "Conferido na legislação: entra no cálculo definitivo."], PENDENTE: ["Pendente", "AMARELO", "Ainda não conferido: o cálculo sai como preliminar."], NAO_ENQUADRADO: ["Fora da ST", "CINZA", "Este NCM não tem ICMS-ST de autopeças: não calcula."] },
  DED: { MENOR_ENTRE_DESTACADO_E_LEGAL: "O menor entre o ICMS destacado na nota e o ICMS calculado pela alíquota interestadual", ICMS_DESTACADO: "O ICMS destacado na nota", ICMS_LEGAL: "O ICMS calculado pela alíquota interestadual", NENHUMA: "Não deduz ICMS próprio" },
  sitBadge(s) { const x = Trib.SIT[s] || [s, "CINZA"]; return `<span class="st st-${x[1]}">${esc(x[0])}</span>`; },
  vigente(c) { const hoje = new Date().toISOString().slice(0, 10); const ps = c.parametros.filter((p) => p.vigencia_inicio <= hoje && (!p.vigencia_fim || p.vigencia_fim >= hoje)); return (ps.length ? ps : c.parametros).slice().sort((a, b) => (a.vigencia_inicio < b.vigencia_inicio ? 1 : -1))[0] || null; },

  async render(el, cid) {
    Trib.el = el; Trib.cid = cid;
    const [list, base, refs, mig] = await Promise.all([API.req("/api/tax/classifications"), API.req("/api/tax/base-autopecas"), API.req("/api/tax/legal-references"), API.req("/api/tax/migracao-ncm").catch(() => ({}))]);
    Trib.list = list; Trib.base = base; Trib.refs = refs;
    const conflitos = (mig.conflitos || []).filter((x) => list.some((c) => c.id === x.classificacao_id && c.parametros.filter((p) => (p.observacoes || "").includes("[Conflito")).length > 1));
    const migCard = conflitos.length || (mig.ncm_cest_repetidos || []).length || (mig.interestaduais_removidas || []).length || (mig.ncm_em_mais_de_um_cest || []).length ? `<div class="panel mb-3 border border-warning">
      <h6><i class="bi bi-arrow-left-right"></i> Cadastro convertido para uma linha por NCM/CEST</h6>
      <p class="small mb-2">O cadastro não depende mais da UF de origem: a alíquota interestadual e a MVA ajustada saem das UFs de cada nota. ${mig.duplicados_unificados ? `${mig.duplicados_unificados} parâmetro(s) iguais foram unificados.` : "Nenhuma linha precisou ser unificada."}</p>
      ${conflitos.length ? `<div class="small fw-bold text-danger">Para revisar à mão (o sistema não escolheu nenhum valor; esses itens ficam pendentes até você decidir):</div><ul class="small mb-2">${conflitos.map((x) => `<li><a href="#" data-conf="${x.classificacao_id}">${esc(x.detalhe)}</a></li>`).join("")}</ul>` : ""}
      ${(mig.ncm_cest_repetidos || []).length ? `<div class="small fw-bold">NCM/CEST cadastrado mais de uma vez:</div><ul class="small mb-2">${mig.ncm_cest_repetidos.map((x) => `<li>${esc(x.detalhe)}</li>`).join("")}</ul>` : ""}
      ${(mig.interestaduais_removidas || []).length ? `<div class="small">Alíquotas interestaduais que estavam cadastradas por linha e agora vêm da nota: ${mig.interestaduais_removidas.map((x) => `${esc(Trib.fNcm(x.ncm))} (${esc(x.aliquota)})`).join(", ")}.</div>` : ""}
      ${(mig.ncm_em_mais_de_um_cest || []).length ? `<div class="small text-muted">Mesmo NCM em mais de um CEST (não é duplicidade: o CEST da nota escolhe a linha): ${mig.ncm_em_mais_de_um_cest.map((x) => `${esc(Trib.fNcm(x.ncm))} → ${x.cests.map(Trib.fCest).join(" e ")}`).join("; ")}.</div>` : ""}
    </div>` : "";
    const isAdmin = App.user.role === "admin";
    const n = { todos: list.length, PENDENTE: 0, CONFIRMADO: 0, NAO_ENQUADRADO: 0, sem: 0, naoval: 0 };
    list.forEach((c) => { n[c.situacao] = (n[c.situacao] || 0) + 1; if (!c.parametros.length) n.sem++; else if (!c.parametros.some((p) => p.validado_juridicamente)) n.naoval++; });
    const validada = base.linhas && base.confirmadas === base.linhas;
    const passo = (num, ok, titulo, texto, acao) => `<div class="col-md-4"><div class="panel h-100 trib-step ${ok ? "ok" : ""}"><div class="d-flex align-items-center gap-2 mb-1"><span class="n">${ok ? '<i class="bi bi-check-lg"></i>' : num}</span><b>${titulo}</b></div><div class="small text-muted mb-2">${texto}</div>${acao || ""}</div></div>`;
    el.innerHTML = `<div class="d-flex flex-wrap align-items-center mb-1 gap-2"><h4 class="text-brand fw-bold mb-0">Cadastro tributário</h4>
        ${isAdmin ? '<button class="btn btn-sm btn-brand ms-auto" id="t-new"><i class="bi bi-plus-lg"></i> Novo item</button>' : ""}</div>
      <p class="text-muted small mb-3">Uma linha por NCM/CEST, com MVA original e alíquota interna do estado de destino. Vale para qualquer UF de origem: a alíquota interestadual (4%, 7% ou 12%) e a MVA ajustada são calculadas pelas UFs de cada nota. Clique em qualquer linha para ver os detalhes e editar.</p>
      ${migCard}
      <div class="row g-3 mb-3">
        ${passo(1, base.carregada, "Base de autopeças", base.carregada ? `${base.linhas} NCMs carregados, com a fonte legal de cada um.` : "Carregue a base pronta de NCMs de autopeças (destino PR).", isAdmin && !base.carregada ? '<button class="btn btn-sm btn-brand" id="t-load"><i class="bi bi-database-add"></i> Carregar base</button>' : "")}
        ${passo(2, validada, "Conferência", validada ? "Base conferida: a apuração sai definitiva." : `${base.confirmadas || 0} de ${base.linhas || 0} itens conferidos. Até conferir, os valores saem como preliminares.`, isAdmin && base.linhas && !validada ? '<button class="btn btn-sm btn-outline-brand" id="t-val"><i class="bi bi-check2-square"></i> Conferir e validar a base</button>' : "")}
        ${passo(3, false, "Planilha (opcional)", "Use uma planilha para incluir ou alterar muitos itens de uma vez.", `<div class="d-flex flex-wrap gap-2"><button class="btn btn-sm btn-outline-brand" id="t-tpl"><i class="bi bi-download"></i> Baixar modelo</button>${isAdmin ? '<button class="btn btn-sm btn-outline-brand" id="t-imp"><i class="bi bi-upload"></i> Importar planilha</button><input type="file" id="t-fx" accept=".xlsx" class="d-none">' : ""}</div>`)}
      </div>
      <div class="panel">
        <div class="d-flex flex-wrap gap-2 align-items-center mb-2">
          <div class="input-group input-group-sm" style="max-width:380px"><span class="input-group-text"><i class="bi bi-search"></i></span><input class="form-control" id="t-q" placeholder="Buscar por NCM, CEST ou descrição" value="${esc(Trib.st.q)}"></div>
          <div class="d-flex flex-wrap gap-1" id="t-chips">
            ${[["todos", "Todos", n.todos], ["PENDENTE", "Pendentes", n.PENDENTE], ["CONFIRMADO", "Confirmados", n.CONFIRMADO], ["NAO_ENQUADRADO", "Fora da ST", n.NAO_ENQUADRADO], ["sem", "Sem MVA/alíquota", n.sem]].map(([k, l, q]) => `<button class="btn btn-sm chip ${Trib.st.filtro === k ? "active" : ""}" data-f="${k}">${l} <span class="badge">${q || 0}</span></button>`).join("")}
          </div>
          <span class="ms-auto small text-muted" id="t-count"></span>
        </div>
        <div class="table-wrap"><table class="table table-sm table-hover mb-0 trib-table"><thead><tr><th>NCM</th><th>CEST</th><th>Descrição</th><th>Situação</th><th>MVA</th><th>Alíquota</th><th>Conferência</th><th></th></tr></thead><tbody>
        ${list.map((c) => { const p = Trib.vigente(c); return `<tr data-id="${c.id}" data-sit="${c.situacao}" data-sem="${c.parametros.length ? 0 : 1}" data-q="${esc((c.ncm + " " + (c.cest || "") + " " + (c.descricao_legal || "") + " " + (c.palavras_chave || "")).toLowerCase())}">
          <td class="mono">${esc(Trib.fNcm(c.ncm))}</td><td class="mono">${esc(Trib.fCest(c.cest))}</td><td>${esc(c.descricao_legal || "—")}</td><td>${Trib.sitBadge(c.situacao)}</td>
          <td>${p ? Trib.fPct(p.mva_original) : '<span class="text-muted">—</span>'}</td><td>${p ? Trib.fPct(p.aliquota_interna) : '<span class="text-muted">—</span>'}</td>
          <td>${!p ? '<span class="st st-CINZA">sem parâmetro</span>' : p.validado_juridicamente ? '<span class="st st-VERDE">validado</span>' : '<span class="st st-AMARELO">a conferir</span>'}</td>
          <td class="text-end"><i class="bi bi-chevron-right text-muted"></i></td></tr>`; }).join("") || '<tr><td colspan="8" class="text-muted p-4 text-center">Nenhum item cadastrado ainda. Carregue a base de autopeças ou clique em <b>Novo item</b>.</td></tr>'}
        </tbody></table></div>
      </div>`;
    Trib.filtrar();
    el.querySelector("#t-q").oninput = (e) => { Trib.st.q = e.target.value; Trib.filtrar(); };
    el.querySelectorAll("#t-chips .chip").forEach((b) => (b.onclick = () => { Trib.st.filtro = b.dataset.f; el.querySelectorAll("#t-chips .chip").forEach((x) => x.classList.toggle("active", x === b)); Trib.filtrar(); }));
    el.querySelectorAll("tr[data-id]").forEach((tr) => (tr.onclick = () => Trib.detalhe(Number(tr.dataset.id))));
    el.querySelectorAll("[data-conf]").forEach((a) => (a.onclick = (e) => { e.preventDefault(); Trib.detalhe(Number(a.dataset.conf), "param"); }));
    el.querySelector("#t-tpl").onclick = async () => { const b = await API.req("/api/tax/template.xlsx", { raw: true }); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "modelo_enquadramento_st_autopr.xlsx"; a.click(); };
    if (!isAdmin) return;
    el.querySelector("#t-new").onclick = () => Trib.novoItem();
    const bl = el.querySelector("#t-load"); if (bl) bl.onclick = async () => { const r = await API.req("/api/tax/base-autopecas/carregar", { method: "POST", body: {} }); App.toast(`${r.criados} itens carregados`, "success"); Trib.recarregar(); };
    const bv = el.querySelector("#t-val"); if (bv) bv.onclick = () => Trib.validarBase();
    const fx = el.querySelector("#t-fx"); el.querySelector("#t-imp").onclick = () => fx.click();
    fx.onchange = async () => { const fd = new FormData(); fd.append("file", fx.files[0]); try { const r = await API.req("/api/tax/import-excel", { method: "POST", body: fd }); App.toast(`Planilha importada: ${r.criados} novos, ${r.atualizados} atualizados, ${r.erros.length} com erro` + (r.erros.length ? " — " + r.erros.slice(0, 3).map((e) => `linha ${e.linha}: ${e.erro}`).join("; ") : ""), r.erros.length ? "warning" : "success"); Trib.recarregar(); } catch (e) { App.toast(e.message, "danger"); } };
  },

  filtrar() {
    const q = Trib.st.q.trim().toLowerCase().replace(/\./g, ""), f = Trib.st.filtro; let vis = 0;
    Trib.el.querySelectorAll("tr[data-id]").forEach((tr) => {
      const okF = f === "todos" || (f === "sem" ? tr.dataset.sem === "1" : tr.dataset.sit === f);
      const ok = okF && (!q || tr.dataset.q.replace(/\./g, "").includes(q)); tr.style.display = ok ? "" : "none"; if (ok) vis++;
    });
    const c = Trib.el.querySelector("#t-count"); if (c) c.textContent = `${vis} de ${Trib.list.length} itens`;
  },
  async recarregar() {
    if (Trib.el && document.body.contains(Trib.el) && (location.hash || "").startsWith("#tributario")) return Trib.render(Trib.el, Trib.cid);
    return Trib.prepare(true);
  },
  // carrega lista e referências sem desenhar a tela (usado a partir da apuração)
  async prepare(force = false) {
    if (!force && Trib.list.length && Trib.refs.length) return;
    const [list, refs] = await Promise.all([API.req("/api/tax/classifications"), API.req("/api/tax/legal-references")]);
    Trib.list = list; Trib.refs = refs;
  },
  // depois de salvar MVA/alíquota: recalcula os itens pendentes da empresa aberta, sem reimportar XML
  async aposSalvar() {
    const cb = Trib.onDone; Trib.onDone = null;
    if (cb) { await cb(); return true; }
    if (App.cid) {
      try { const r = await API.req(`/api/companies/${App.cid}/apuracao/pendentes`, { method: "POST", body: {} }); if (r.itens_apurados) App.toast(`${r.itens_apurados} item(ns) pendente(s) recalculado(s) com o cadastro novo.`, "info"); } catch (e) { /* sem notas */ }
    }
    return false;
  },

  // ---------- Janela de detalhes ----------
  detalhe(id, aba = "resumo") {
    const c = Trib.list.find((x) => x.id === id); if (!c) return;
    const isAdmin = App.user.role === "admin", p = Trib.vigente(c);
    const linha = (l, v) => `<tr><td>${l}</td><td>${v}</td></tr>`;
    const tabs = [["resumo", "Resumo"], ["param", `MVA e alíquota <span class="badge text-bg-light">${c.parametros.length}</span>`]].concat(isAdmin ? [["dados", "Editar dados"]] : []);
    App.modal(`<span class="mono">NCM ${esc(Trib.fNcm(c.ncm))}</span> ${Trib.sitBadge(c.situacao)}`, `
      <ul class="nav nav-tabs mb-3">${tabs.map(([k, l]) => `<li class="nav-item"><button class="nav-link ${k === aba ? "active" : ""}" data-tab="${k}">${l}</button></li>`).join("")}</ul>
      <div data-pane="resumo" class="${aba === "resumo" ? "" : "d-none"}">
        <p class="mb-2">${esc(c.descricao_legal || "Sem descrição")}</p>
        <div class="alert alert-${(Trib.SIT[c.situacao] || [])[1] === "VERDE" ? "success" : (Trib.SIT[c.situacao] || [])[1] === "AMARELO" ? "warning" : "secondary"} py-2 small mb-3">${esc((Trib.SIT[c.situacao] || ["", "", ""])[2])}</div>
        <table class="table table-sm mem-table mb-3">
          ${linha("CEST", `<span class="mono">${esc(Trib.fCest(c.cest))}</span>`)}${linha("Item do Conv. ICMS 142/2018", esc(c.item_convenio_142 || "—"))}${linha("Item do Anexo IX do RICMS/PR", esc(c.item_anexo_ix || "—"))}
          ${linha("Destinação", esc(c.destinacao || "—"))}${linha("Palavras-chave", esc(c.palavras_chave || "—"))}
          ${linha("MVA original (vigente)", p ? Trib.fPct(p.mva_original) : "—")}${linha("Alíquota interna (vigente)", p ? Trib.fPct(p.aliquota_interna) : "—")}
          ${linha("Vigência", p ? `${fdate(p.vigencia_inicio)} a ${p.vigencia_fim ? fdate(p.vigencia_fim) : "hoje"}` : "—")}${linha("Fundamentação", esc(p && p.fundamentacao ? p.fundamentacao : "—"))}
        </table>
        ${c.observacoes ? `<div class="small"><b>Fonte e observações</b><div class="text-muted" style="white-space:pre-wrap">${esc(c.observacoes)}</div></div>` : ""}
      </div>
      <div data-pane="param" class="${aba === "param" ? "" : "d-none"}">
        <p class="small text-muted">Cada parâmetro vale para um período (vigência) e para qualquer UF de origem. O ST AutoPR usa o que estiver vigente na data de emissão da nota e calcula a alíquota interestadual e a MVA ajustada pelas UFs da nota.</p>
        ${c.parametros.map((x) => `<div class="border rounded-3 p-2 mb-2">
          <div class="d-flex flex-wrap align-items-center gap-2"><b>${x.uf_origem ? `${esc(x.uf_origem)} → ${esc(x.uf_destino)}` : "Qualquer origem"}</b>${(x.observacoes || "").includes("[Conflito") ? ' <span class="st st-VERMELHO" title="Valores diferentes vindos da conversão por NCM: edite ou exclua os que não valem">conflito</span>' : ""}<span class="small text-muted">de ${fdate(x.vigencia_inicio)} a ${x.vigencia_fim ? fdate(x.vigencia_fim) : "hoje"} · versão ${x.versao}</span>
            ${x.validado_juridicamente ? '<span class="st st-VERDE">validado</span>' : '<span class="st st-AMARELO">a conferir</span>'}
            <span class="ms-auto d-flex gap-1"><button class="btn btn-sm btn-outline-secondary" data-hist="${x.id}"><i class="bi bi-clock-history"></i> Histórico</button>${isAdmin ? `<button class="btn btn-sm btn-outline-brand" data-edit="${x.id}"><i class="bi bi-pencil"></i> Editar</button>` : ""}</span></div>
          <div class="row small mt-1 g-1"><div class="col-6 col-md-3">MVA original<br><b>${Trib.fPct(x.mva_original)}</b></div><div class="col-6 col-md-3">Alíquota interna<br><b>${Trib.fPct(x.aliquota_interna)}</b></div><div class="col-6 col-md-3">Alíquota interestadual<br><b>pelas UFs da nota</b></div><div class="col-6 col-md-3">Referência legal<br><b>${esc(x.legal_reference || "—")}</b></div></div>
          <div class="small text-muted mt-1">Dedução: ${esc(Trib.DED[x.deducao_icms] || x.deducao_icms)}. ${x.ipi_integra_base ? "IPI entra na base." : "IPI fora da base."} ${x.usa_mva_ajustada ? "Usa MVA ajustada." : "Usa MVA original."}</div>
          <div class="small mt-2 d-none" data-histbox="${x.id}"></div></div>`).join("") || '<div class="text-muted small mb-2">Este item ainda não tem MVA e alíquota. Sem isso o ICMS-ST não é calculado.</div>'}
        ${isAdmin ? '<button class="btn btn-sm btn-brand" id="d-addp"><i class="bi bi-plus-lg"></i> Adicionar MVA e alíquota</button>' : ""}
      </div>
      ${isAdmin ? `<div data-pane="dados" class="${aba === "dados" ? "" : "d-none"}"><form id="d-form">${Trib.camposItem(c)}<button class="btn btn-brand mt-2"><i class="bi bi-check-lg"></i> Salvar alterações</button></form></div>` : ""}`,
      '<button class="btn btn-outline-secondary" data-bs-dismiss="modal">Fechar</button>');
    const body = App.$("#modal-body");
    body.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { body.querySelectorAll("[data-tab]").forEach((x) => x.classList.toggle("active", x === b)); body.querySelectorAll("[data-pane]").forEach((pn) => pn.classList.toggle("d-none", pn.dataset.pane !== b.dataset.tab)); }));
    body.querySelectorAll("[data-hist]").forEach((b) => (b.onclick = async () => {
      const box = body.querySelector(`[data-histbox="${b.dataset.hist}"]`); if (!box.classList.contains("d-none")) { box.classList.add("d-none"); return; }
      const h = await API.req(`/api/tax/parameters/${b.dataset.hist}/history`);
      const AC = { CREATE: "Criado", UPDATE_BEFORE: "Antes da alteração", UPDATE_AFTER: "Alterado", VALIDACAO_LOTE: "Validado na conferência da base" };
      box.innerHTML = h.length ? `<ul class="mb-0 ps-3">${h.map((r) => `<li>${new Date(r.data).toLocaleString("pt-BR")} — ${esc(AC[r.acao] || r.acao)}</li>`).join("")}</ul>` : "Sem histórico."; box.classList.remove("d-none");
    }));
    if (!isAdmin) return;
    body.querySelectorAll("[data-edit]").forEach((b) => (b.onclick = () => Trib.formParam(c, c.parametros.find((x) => x.id === Number(b.dataset.edit)))));
    body.querySelector("#d-addp").onclick = () => Trib.formParam(c, null);
    body.querySelector("#d-form").onsubmit = async (e) => {
      e.preventDefault(); const v = Object.fromEntries(new FormData(e.target)); delete v.ncm; Object.keys(v).forEach((k) => v[k] === "" && (v[k] = null));
      try { await API.req(`/api/tax/classifications/${c.id}`, { method: "PUT", body: v }); App.toast("Item atualizado", "success"); await Trib.recarregar(); Trib.detalhe(c.id); } catch (err) { App.toast(err.message, "danger"); }
    };
  },

  camposItem(c) {
    c = c || {}; const novo = !c.id || c._novo;
    const sel = (name, opts, cur) => `<select class="form-select form-select-sm" name="${name}">${opts.map(([v, l]) => `<option value="${v}" ${v === cur ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
    return `<div class="row g-2">
      <div class="col-md-4"><label class="form-label small">NCM</label><input class="form-control form-control-sm mono" name="ncm" value="${esc(c.ncm || "")}" ${novo ? 'required placeholder="Ex.: 87089990"' : "disabled"}><div class="form-text">${novo ? "De 4 a 8 dígitos. Com menos de 8, vale para todo o grupo." : "O NCM não pode ser alterado."}</div></div>
      <div class="col-md-4"><label class="form-label small">CEST</label><input class="form-control form-control-sm mono" name="cest" value="${esc(c.cest || "")}" placeholder="Ex.: 0101400"><div class="form-text">7 dígitos, sem pontos.</div></div>
      <div class="col-md-4"><label class="form-label small">Situação</label>${sel("situacao", Object.entries(Trib.SIT).map(([k, x]) => [k, x[0]]), c.situacao || "PENDENTE")}<div class="form-text">Pendente calcula como preliminar.</div></div>
      <div class="col-12"><label class="form-label small">Descrição legal</label><input class="form-control form-control-sm" name="descricao_legal" value="${esc(c.descricao_legal || "")}" placeholder="Como aparece no convênio ou no regulamento"></div>
      <div class="col-md-6"><label class="form-label small">Item do Conv. ICMS 142/2018</label><input class="form-control form-control-sm" name="item_convenio_142" value="${esc(c.item_convenio_142 || "")}" placeholder="Ex.: Anexo II, item 14.0"></div>
      <div class="col-md-6"><label class="form-label small">Item do Anexo IX do RICMS/PR</label><input class="form-control form-control-sm" name="item_anexo_ix" value="${esc(c.item_anexo_ix || "")}"></div>
      <div class="col-md-6"><label class="form-label small">Destinação</label>${sel("destinacao", [["REVENDA", "Revenda"], ["USO_CONSUMO", "Uso e consumo"], ["ATIVO", "Ativo imobilizado"]], c.destinacao || "REVENDA")}<div class="form-text">A apuração do ST AutoPR considera compras para revenda.</div></div>
      <div class="col-md-6"><label class="form-label small">Palavras-chave</label><input class="form-control form-control-sm" name="palavras_chave" value="${esc(c.palavras_chave || "")}" placeholder="Separadas por ponto e vírgula"><div class="form-text">Ajudam a conferir a descrição dos produtos da nota.</div></div>
      <div class="col-12"><label class="form-label small">Fonte e observações</label><textarea class="form-control form-control-sm" name="observacoes" rows="2">${esc(c.observacoes || "")}</textarea></div>
    </div>`;
  },

  // ---------- Novo item (janela com dois passos) ----------
  async novoItem(pre = null, onDone = null) {
    await Trib.prepare();
    Trib.onDone = onDone;
    App.modal(pre ? "Cadastrar este NCM" : "Novo item do cadastro", `<form id="n-form">
      <div class="d-flex gap-3 small mb-3"><span class="flow-step"><span class="n">1</span> Dados do NCM</span><span class="flow-step text-muted"><span class="n" style="background:#c9b3e3">2</span> MVA e alíquota</span></div>
      ${pre ? `<div class="alert alert-light border small py-2">NCM e CEST vieram da nota${pre.descricao ? ` (produto: ${esc(pre.descricao)})` : ""}. Confira na legislação antes de salvar; depois de cadastrar a MVA e a alíquota, os itens pendentes são recalculados sem reimportar o XML.</div>` : ""}
      ${Trib.camposItem(pre ? { ncm: pre.ncm, cest: pre.cest, situacao: "PENDENTE", _novo: true } : null)}
      <div class="form-check form-switch mt-3"><input class="form-check-input" type="checkbox" id="n-next" checked><label class="form-check-label small" for="n-next">Em seguida, cadastrar a MVA e a alíquota deste item</label></div>
      <button class="btn btn-brand mt-3"><i class="bi bi-check-lg"></i> Salvar item</button></form>`, '<button class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancelar</button>');
    App.$("#n-form").onsubmit = async (e) => {
      e.preventDefault(); const v = Object.fromEntries(new FormData(e.target)); Object.keys(v).forEach((k) => v[k] === "" && delete v[k]);
      try {
        const c = await API.req("/api/tax/classifications", { method: "POST", body: v }); App.toast("Item cadastrado", "success");
        const seguir = App.$("#n-next").checked; await Trib.recarregar();
        if (seguir) Trib.formParam(Trib.list.find((x) => x.id === c.id) || c, null); else { App.modalEl.hide(); await Trib.aposSalvar(); }
      } catch (err) { App.toast(err.message, "danger"); }
    };
  },

  // ---------- Janela de MVA e alíquota ----------
  formParam(c, p) {
    const ed = !!p; p = p || { deducao_icms: "MENOR_ENTRE_DESTACADO_E_LEGAL", usa_mva_ajustada: true, ipi_integra_base: true, validado_juridicamente: false };
    const pctIn = (name, label, hint, req) => `<div class="col-md-4"><label class="form-label small">${label}</label><div class="input-group input-group-sm"><input class="form-control" name="${name}" inputmode="decimal" value="${esc(Trib.inPct(p[name]))}" ${req ? "required" : ""} placeholder="${hint}"><span class="input-group-text">%</span></div></div>`;
    App.modal(`${ed ? "Editar" : "Adicionar"} MVA e alíquota · <span class="mono">NCM ${esc(Trib.fNcm(c.ncm))}</span>`, `<form id="p-form">
      <h6 class="small fw-bold text-brand">Percentuais</h6>
      <div class="row g-2 mb-3">
        ${pctIn("mva_original", "MVA original", "Ex.: 71,78", true)}
        ${pctIn("aliquota_interna", "Alíquota interna do estado de destino", "Ex.: 19,5", true)}
        <div class="col-md-4 small text-muted pt-md-4">A alíquota interestadual (4%, 7% ou 12%) e a MVA ajustada não são cadastradas: saem das UFs de cada nota.</div>
      </div>
      <h6 class="small fw-bold text-brand">Vigência</h6>
      <div class="row g-2 mb-3">
        <div class="col-6 col-md-3"><label class="form-label small">Vale a partir de</label><input type="date" class="form-control form-control-sm" name="vigencia_inicio" value="${esc(p.vigencia_inicio || "")}" required></div>
        <div class="col-6 col-md-3"><label class="form-label small">Vale até</label><input type="date" class="form-control form-control-sm" name="vigencia_fim" value="${esc(p.vigencia_fim || "")}"><div class="form-text">Vazio = sem data final.</div></div>
      </div>
      <h6 class="small fw-bold text-brand">Como calcular</h6>
      <div class="row g-2 mb-2">
        <div class="col-12"><label class="form-label small">ICMS próprio a deduzir</label><select class="form-select form-select-sm" name="deducao_icms">${Object.entries(Trib.DED).map(([k, l]) => `<option value="${k}" ${k === p.deducao_icms ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>
        <div class="col-md-6"><div class="form-check form-switch"><input class="form-check-input" type="checkbox" name="usa_mva_ajustada" id="p-aj" ${p.usa_mva_ajustada ? "checked" : ""}><label class="form-check-label small" for="p-aj">Usar MVA ajustada (compra interestadual de remetente fora do Simples)</label></div></div>
        <div class="col-md-6"><div class="form-check form-switch"><input class="form-check-input" type="checkbox" name="ipi_integra_base" id="p-ipi" ${p.ipi_integra_base ? "checked" : ""}><label class="form-check-label small" for="p-ipi">Somar o IPI na base de cálculo</label></div></div>
      </div>
      <h6 class="small fw-bold text-brand mt-3">Base legal</h6>
      <div class="row g-2">
        <div class="col-md-6"><label class="form-label small">Referência legal</label><select class="form-select form-select-sm" name="legal_reference" id="p-ref"><option value="">Selecione…</option>${Trib.refs.map((r) => `<option value="${esc(r.codigo)}" ${r.codigo === p.legal_reference ? "selected" : ""}>${esc(r.titulo)}</option>`).join("")}</select></div>
        <div class="col-md-6"><label class="form-label small">Dispositivo</label><input class="form-control form-control-sm" name="fundamentacao" value="${esc(p.fundamentacao || "")}" placeholder="Ex.: art. 5º, II"></div>
        <div class="col-12"><div class="form-check form-switch mt-1"><input class="form-check-input" type="checkbox" name="validado_juridicamente" id="p-val" ${p.validado_juridicamente ? "checked" : ""}><label class="form-check-label small" for="p-val">Conferi estes valores na legislação (o cálculo passa a ser definitivo)</label></div><div class="form-text" id="p-valhint">Para marcar como conferido, escolha a referência legal.</div></div>
      </div>
      <div class="d-flex gap-2 mt-3"><button class="btn btn-brand"><i class="bi bi-check-lg"></i> Salvar</button><button type="button" class="btn btn-outline-secondary" id="p-back">Voltar</button></div></form>`, "");
    const f = App.$("#p-form"), ref = App.$("#p-ref"), val = App.$("#p-val");
    const sync = () => { val.disabled = !ref.value; if (!ref.value) val.checked = false; App.$("#p-valhint").classList.toggle("d-none", !!ref.value); };
    ref.onchange = sync; sync();
    App.$("#p-back").onclick = () => (c.id && Trib.list.find((x) => x.id === c.id) ? Trib.detalhe(c.id, "param") : App.modalEl.hide());
    f.onsubmit = async (e) => {
      e.preventDefault(); const fd = new FormData(f); const v = Object.fromEntries(fd);
      ["usa_mva_ajustada", "ipi_integra_base", "validado_juridicamente"].forEach((k) => (v[k] = fd.has(k)));
      Object.keys(v).forEach((k) => v[k] === "" && delete v[k]);
      try {
        await API.req(ed ? `/api/tax/parameters/${p.id}` : `/api/tax/classifications/${c.id}/parameters`, { method: ed ? "PUT" : "POST", body: v });
        App.toast(ed ? "Parâmetro atualizado" : "MVA e alíquota cadastradas", "success"); await Trib.recarregar();
        if (await Trib.aposSalvar()) App.modalEl.hide(); else Trib.detalhe(c.id, "param");
      } catch (err) { App.toast(err.message, "danger"); }
    };
  },

  // ---------- Janela de conferência da base ----------
  validarBase() {
    const b = Trib.base;
    const itens = ["Conferi a lista de NCM e CEST da tabela do art. 28 do Anexo IX do RICMS/PR no texto oficial.", "Conferi a MVA original de 71,78% (Res. SEFA 571/2019, art. 5º, II) e a alíquota interna de 19,5% (desde 13/03/2024).", "Conferi o critério de MVA ajustada e de dedução do art. 11 do Anexo IX."];
    App.modal("Conferir e validar a base de autopeças", `
      <p class="small">Hoje ${b.confirmadas} de ${b.linhas} itens estão conferidos. Ao validar, todos os itens da base passam a <b>Confirmado</b>, os parâmetros ficam <b>validados</b> e a apuração passa a ser <b>definitiva</b>. A validação fica registrada no histórico de cada parâmetro.</p>
      <p class="small text-muted mb-2">Marque cada ponto depois de conferir:</p>
      ${itens.map((t, i) => `<div class="form-check mb-1"><input class="form-check-input v-chk" type="checkbox" id="v${i}"><label class="form-check-label small" for="v${i}">${esc(t)}</label></div>`).join("")}
      <div class="small text-muted mt-2">Itens que você incluiu à mão não mudam. Depois de validar, clique em <b>Apurar ICMS-ST</b> nas empresas para atualizar os resultados.</div>`,
      '<button class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancelar</button><button class="btn btn-brand" id="v-ok" disabled><i class="bi bi-check2-square"></i> Validar base</button>');
    const ok = App.$("#v-ok"), chks = [...document.querySelectorAll(".v-chk")];
    chks.forEach((x) => (x.onchange = () => (ok.disabled = !chks.every((y) => y.checked))));
    ok.onclick = async () => {
      try { const r = await API.req("/api/tax/base-autopecas/validar", { method: "POST", body: { confirmo: true } }); App.modalEl.hide(); App.toast(`${r.parametros_validados} parâmetros validados. Clique em Apurar ICMS-ST nas empresas para atualizar.`, "success"); Trib.recarregar(); } catch (e) { App.toast(e.message, "danger"); }
    };
  },
};
Views.tributario = (el, cid) => Trib.render(el, cid);
