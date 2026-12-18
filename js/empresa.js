// Cadastro de empresa: máscaras, validação do CNPJ, preenchimento pelo CNPJ (BrasilAPI → Minha Receita) e pelo CEP (ViaCEP).
// Só o CNPJ e o CEP digitados saem do navegador, direto para essas APIs públicas. Nenhum dado de nota é enviado.
const Empresa = {
  UFS: ["AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"],
  REGIMES: [["SIMPLES_NACIONAL", "Simples Nacional"], ["MEI", "MEI"], ["LUCRO_PRESUMIDO", "Lucro Presumido"], ["LUCRO_REAL", "Lucro Real"]],
  dig: (s) => String(s || "").replace(/\D/g, ""),
  cnpjValido(c) {
    c = Empresa.dig(c);
    if (c.length !== 14 || /^(\d)\1+$/.test(c)) return false;
    const dv = (b) => { const p = b.length === 12 ? [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] : [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]; const r = [...b].reduce((s, x, i) => s + Number(x) * p[i], 0) % 11; return r < 2 ? 0 : 11 - r; };
    return dv(c.slice(0, 12)) === Number(c[12]) && dv(c.slice(0, 13)) === Number(c[13]);
  },
  mask: {
    cnpj: (v) => { const d = Empresa.dig(v).slice(0, 14); return d.replace(/^(\d{2})(\d)/, "$1.$2").replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3").replace(/\.(\d{3})(\d)/, ".$1/$2").replace(/(\d{4})(\d)/, "$1-$2"); },
    cep: (v) => { const d = Empresa.dig(v).slice(0, 8); return d.length > 5 ? d.slice(0, 5) + "-" + d.slice(5) : d; },
    telefone: (v) => {
      const d = Empresa.dig(v).slice(0, 11); if (d.length <= 2) return d ? "(" + d : "";
      const r = d.slice(2); const meio = r.length > 8 ? 5 : 4;
      return `(${d.slice(0, 2)}) ` + (r.length > meio ? r.slice(0, meio) + "-" + r.slice(meio) : r);
    },
  },
  campo(k, label, opts = {}) {
    const col = opts.col || "col-md-6";
    const input = opts.select
      ? `<select class="form-select form-select-sm" name="${k}" id="emp-${k}">${opts.select.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("")}</select>`
      : `<input class="form-control form-control-sm" name="${k}" id="emp-${k}" ${opts.attrs || ""} autocomplete="off">`;
    return `<div class="${col}"><label class="form-label small mb-1" for="emp-${k}">${esc(label)}${opts.req ? ' <span class="text-danger">*</span>' : ""}</label>${input}${opts.extra || ""}<div class="invalid-feedback" id="err-${k}"></div>${opts.help ? `<div class="form-text">${opts.help}</div>` : ""}</div>`;
  },
  html() {
    const C = Empresa.campo;
    return `<form id="emp-form" novalidate>
      <div class="alert alert-light border small py-2 mb-3"><i class="bi bi-shield-lock text-brand"></i> A consulta do CNPJ é feita no seu navegador; nenhum dado da nota é enviado. Só o CNPJ e o CEP que você digitar vão para as consultas públicas (BrasilAPI, Minha Receita e ViaCEP).</div>
      <h6 class="emp-sec"><i class="bi bi-building"></i> Identificação</h6>
      <div class="row g-2 mb-3">
        ${C("cnpj", "CNPJ", { req: true, attrs: 'inputmode="numeric" placeholder="00.000.000/0000-00"', extra: '<div class="small mt-1 d-none" id="cnpj-status"></div>' })}
        ${C("situacao_cadastral", "Situação cadastral", { attrs: "readonly" })}
        ${C("razao_social", "Razão social", { req: true, col: "col-12" })}
        ${C("nome_fantasia", "Nome fantasia", { col: "col-md-6" })}
        ${C("porte", "Porte", { col: "col-md-6", attrs: "readonly" })}
        ${C("cnae_principal", "CNAE principal", { col: "col-12", attrs: "readonly" })}
      </div>
      <h6 class="emp-sec"><i class="bi bi-geo-alt"></i> Endereço</h6>
      <div class="row g-2 mb-3">
        ${C("cep", "CEP", { col: "col-md-3", attrs: 'inputmode="numeric" placeholder="00000-000"', extra: '<div class="small mt-1 d-none" id="cep-status"></div>' })}
        ${C("logradouro", "Logradouro", { col: "col-md-7" })}
        ${C("numero", "Número", { col: "col-md-2" })}
        ${C("complemento", "Complemento", { col: "col-md-4" })}
        ${C("bairro", "Bairro", { col: "col-md-4" })}
        ${C("municipio", "Município", { col: "col-md-4" })}
        ${C("telefone", "Telefone", { col: "col-md-4", attrs: 'inputmode="tel" placeholder="(00) 0000-0000"' })}
        ${C("email", "E-mail", { col: "col-md-8", attrs: 'type="email"' })}
      </div>
      <h6 class="emp-sec"><i class="bi bi-receipt"></i> Regime e dados fiscais</h6>
      <div class="row g-2">
        ${C("inscricao_estadual", "Inscrição estadual", { col: "col-md-4" })}
        ${C("regime", "Regime tributário", { col: "col-md-4", req: true, select: Empresa.REGIMES })}
        ${C("uf", "UF da empresa", { col: "col-md-4", req: true, select: Empresa.UFS.map((u) => [u, u]), help: "Usada como UF de destino quando a nota não informar." })}
      </div>
    </form>`;
  },
  // abre o formulário; empresa = null para cadastrar
  abrir(empresa = null) {
    const novo = !empresa;
    App.modal(novo ? "Nova empresa" : "Editar empresa", Empresa.html(),
      `<button type="button" class="btn btn-outline-secondary btn-sm" data-bs-dismiss="modal">Cancelar</button><button type="submit" form="emp-form" class="btn btn-brand btn-sm" id="emp-salvar"><i class="bi bi-check2"></i> ${novo ? "Cadastrar empresa" : "Salvar alterações"}</button>`);
    const f = App.$("#emp-form");
    const el = (k) => f.elements[k];
    const editados = new Set(); // campos que o usuário mexeu: o CEP não sobrescreve
    const ultimaConsulta = { cnpj: null, cep: null };
    el("regime").value = "LUCRO_REAL"; el("uf").value = "PR";
    if (empresa) {
      Object.entries(empresa).forEach(([k, v]) => { if (el(k) && v != null) el(k).value = v; });
      el("cnpj").value = Empresa.mask.cnpj(empresa.cnpj); el("cnpj").readOnly = true;
      el("cep").value = Empresa.mask.cep(empresa.cep || ""); el("telefone").value = Empresa.mask.telefone(empresa.telefone || "");
      ultimaConsulta.cnpj = Empresa.dig(empresa.cnpj); ultimaConsulta.cep = Empresa.dig(empresa.cep);
    }
    f.querySelectorAll("input,select").forEach((i) => i.addEventListener("input", (e) => { if (e.isTrusted) editados.add(i.name); Empresa.limpaErro(i.name); }));
    ["cnpj", "cep", "telefone"].forEach((k) => el(k).addEventListener("input", () => { const p = el(k).value; el(k).value = Empresa.mask[k](p); }));
    const setVal = (k, v, { forcar = false } = {}) => { if (v == null || v === "" || !el(k)) return; if (!forcar && editados.has(k) && el(k).value) return; el(k).value = k === "cep" ? Empresa.mask.cep(v) : k === "telefone" ? Empresa.mask.telefone(v) : v; };

    const status = (id, html, kind) => { const s = App.$("#" + id); s.className = `small mt-1 text-${kind}`; s.innerHTML = html; };
    const consultaCnpj = async () => {
      const c = Empresa.dig(el("cnpj").value);
      if (c.length < 14) { App.$("#cnpj-status").classList.add("d-none"); return; }
      if (!Empresa.cnpjValido(c)) { Empresa.erro("cnpj", "CNPJ inválido: confira os dígitos verificadores."); return; }
      if (c === ultimaConsulta.cnpj) return;
      ultimaConsulta.cnpj = c;
      status("cnpj-status", '<span class="spinner-border spinner-border-sm"></span> Consultando o CNPJ…', "muted");
      try {
        const d = await Empresa.buscaCnpj(c);
        const tel = Empresa.dig(d.ddd_telefone_1 || d.ddd_telefone_2 || "");
        const log = [d.descricao_tipo_de_logradouro, d.logradouro].filter(Boolean).join(" ").trim();
        // dados do CNPJ preenchem tudo, mas não apagam o que o usuário já digitou de propósito
        setVal("razao_social", d.razao_social); setVal("nome_fantasia", d.nome_fantasia);
        setVal("logradouro", log); setVal("numero", d.numero); setVal("complemento", d.complemento); setVal("bairro", d.bairro);
        setVal("municipio", d.municipio); setVal("cep", Empresa.dig(d.cep)); setVal("telefone", tel.length >= 10 ? tel : "");
        setVal("email", (d.email || "").toLowerCase());
        setVal("situacao_cadastral", d.descricao_situacao_cadastral, { forcar: true });
        setVal("cnae_principal", d.cnae_fiscal ? `${d.cnae_fiscal} — ${d.cnae_fiscal_descricao || ""}` : "", { forcar: true });
        setVal("porte", d.porte || d.descricao_porte, { forcar: true });
        if (d.uf && Empresa.UFS.includes(d.uf) && !editados.has("uf")) el("uf").value = d.uf;
        if (!editados.has("regime")) { if (d.opcao_pelo_mei) el("regime").value = "MEI"; else if (d.opcao_pelo_simples) el("regime").value = "SIMPLES_NACIONAL"; }
        ultimaConsulta.cep = Empresa.dig(el("cep").value);
        const sit = (d.descricao_situacao_cadastral || "").toUpperCase();
        status("cnpj-status", `<i class="bi bi-check-circle"></i> Dados preenchidos pela consulta (${esc(d._fonte)}). Confira antes de salvar.` +
          (sit && sit !== "ATIVA" ? ` <strong>Situação cadastral: ${esc(sit)}.</strong>` : "") +
          (!editados.has("regime") && !d.opcao_pelo_simples && !d.opcao_pelo_mei ? " Escolha o regime (Lucro Presumido ou Real) abaixo." : ""), sit && sit !== "ATIVA" ? "warning" : "success");
      } catch (e) {
        ultimaConsulta.cnpj = null;
        status("cnpj-status", `<i class="bi bi-exclamation-triangle"></i> ${esc(e.message)} Você pode preencher os dados à mão.`, "warning");
      }
    };
    const consultaCep = async () => {
      const c = Empresa.dig(el("cep").value);
      if (c.length !== 8 || c === ultimaConsulta.cep) return;
      ultimaConsulta.cep = c;
      status("cep-status", '<span class="spinner-border spinner-border-sm"></span> Buscando o CEP…', "muted");
      try {
        const d = await Empresa.buscaCep(c);
        setVal("logradouro", d.logradouro); setVal("bairro", d.bairro); setVal("municipio", d.localidade);
        if (d.complemento) setVal("complemento", d.complemento);
        if (d.uf && !editados.has("uf")) el("uf").value = d.uf;
        status("cep-status", '<i class="bi bi-check-circle"></i> Endereço do CEP preenchido (sem apagar o que você editou).', "success");
      } catch (e) { ultimaConsulta.cep = null; status("cep-status", `<i class="bi bi-exclamation-triangle"></i> ${esc(e.message)}`, "warning"); }
    };
    el("cnpj").addEventListener("input", () => { if (Empresa.dig(el("cnpj").value).length === 14) consultaCnpj(); });
    el("cnpj").addEventListener("blur", () => { const c = Empresa.dig(el("cnpj").value); if (c && c.length < 14) Empresa.erro("cnpj", "O CNPJ tem 14 dígitos."); else consultaCnpj(); });
    el("cep").addEventListener("input", () => { if (Empresa.dig(el("cep").value).length === 8) consultaCep(); });
    el("cep").addEventListener("blur", () => { const c = Empresa.dig(el("cep").value); if (c && c.length !== 8) Empresa.erro("cep", "O CEP tem 8 dígitos."); });
    el("telefone").addEventListener("blur", () => { const t = Empresa.dig(el("telefone").value); if (t && ![10, 11].includes(t.length)) Empresa.erro("telefone", "Informe DDD + 8 ou 9 dígitos."); });
    el("email").addEventListener("blur", () => { const v = el("email").value.trim(); if (v && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)) Empresa.erro("email", "E-mail inválido."); });
    if (novo) setTimeout(() => el("cnpj").focus(), 300);

    f.onsubmit = async (e) => {
      e.preventDefault();
      const v = Object.fromEntries(new FormData(f));
      v.cnpj = Empresa.dig(v.cnpj); v.cep = Empresa.dig(v.cep); v.telefone = Empresa.dig(v.telefone);
      let ok = true;
      if (!Empresa.cnpjValido(v.cnpj)) { Empresa.erro("cnpj", "CNPJ inválido: confira os dígitos verificadores."); ok = false; }
      if ((v.razao_social || "").trim().length < 2) { Empresa.erro("razao_social", "Informe a razão social."); ok = false; }
      if (v.cep && v.cep.length !== 8) { Empresa.erro("cep", "O CEP tem 8 dígitos."); ok = false; }
      if (v.telefone && ![10, 11].includes(v.telefone.length)) { Empresa.erro("telefone", "Informe DDD + 8 ou 9 dígitos."); ok = false; }
      if (v.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.email.trim())) { Empresa.erro("email", "E-mail inválido."); ok = false; }
      if (!ok) { f.querySelector(".is-invalid")?.focus(); return; }
      Object.keys(v).forEach((k) => v[k] === "" && (v[k] = null));
      const btn = App.$("#emp-salvar"); btn.disabled = true;
      try {
        const c = novo ? await API.req("/api/companies", { method: "POST", body: v }) : await API.req(`/api/companies/${empresa.id}`, { method: "PUT", body: v });
        sessionStorage.setItem("st_cid", c.id); App.modalEl.hide(); App.toast(novo ? "Empresa cadastrada." : "Empresa atualizada.");
        await App.loadCompanies(); App.route();
      } catch (err) {
        const campos = err.data && err.data.campos;
        if (campos) Object.entries(campos).forEach(([k, m]) => Empresa.erro(k, m)); else App.toast(err.message, "danger");
      } finally { btn.disabled = false; }
    };
  },
  erro(k, msg) { const i = App.$("#emp-" + k); const fb = App.$("#err-" + k); if (i) i.classList.add("is-invalid"); if (fb) fb.textContent = msg; },
  limpaErro(k) { const i = App.$("#emp-" + k); if (i) i.classList.remove("is-invalid"); },
  async _get(url, ms = 9000) {
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), ms);
    try {
      const r = await fetch(url, { signal: ctl.signal, credentials: "omit", referrerPolicy: "no-referrer", headers: { Accept: "application/json" } });
      return r;
    } finally { clearTimeout(t); }
  },
  async buscaCnpj(c) {
    // BrasilAPI; se falhar, Minha Receita (mesmos campos). A ReceitaWS não permite consulta direta do navegador (sem CORS).
    const fontes = [["BrasilAPI", `https://brasilapi.com.br/api/cnpj/v1/${c}`], ["Minha Receita", `https://minhareceita.org/${c}`]];
    let naoAchou = false;
    for (const [nome, url] of fontes) {
      try {
        const r = await Empresa._get(url);
        if (r.status === 404) { naoAchou = true; continue; }
        if (!r.ok) continue;
        const d = await r.json();
        if (d && d.razao_social) { d._fonte = nome; return d; }
      } catch (e) { /* tenta a próxima fonte */ }
    }
    throw new Error(naoAchou ? "CNPJ não encontrado na base pública." : "A consulta do CNPJ não respondeu agora.");
  },
  async buscaCep(c) {
    let r;
    try { r = await Empresa._get(`https://viacep.com.br/ws/${c}/json/`, 7000); } catch (e) { throw new Error("A consulta do CEP não respondeu agora. Preencha o endereço à mão."); }
    const d = r.ok ? await r.json() : null;
    if (!d || d.erro) throw new Error("CEP não encontrado. Confira o número ou preencha o endereço à mão.");
    return d;
  },
};
