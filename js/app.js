const App = {
  user: null, companies: [], cid: null, modalEl: null,
  menu: [["dashboard", "bi-speedometer2", "Dashboard"], ["importar", "bi-cloud-arrow-up", "Importar XML"], ["notas", "bi-files", "Conferência de notas"], ["apuracao", "bi-table", "Apuração ICMS-ST"], ["tributario", "bi-database-gear", "Cadastro tributário"], ["legal", "bi-bank", "Base legal"]],
  $: (s) => document.querySelector(s),
  toast(msg, kind = "success") {
    const d = document.createElement("div"); d.className = `toast align-items-center text-bg-${kind} border-0 show`; d.setAttribute("role", "alert");
    d.innerHTML = `<div class="d-flex"><div class="toast-body"></div><button class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>`; d.querySelector(".toast-body").textContent = msg;
    App.$("#toasts").appendChild(d); setTimeout(() => d.remove(), 7000);
  },
  modal(title, html, footer = "") {
    App.$("#modal-title").innerHTML = title; App.$("#modal-body").innerHTML = html; App.$("#modal-footer").innerHTML = footer;
    (App.modalEl ||= new bootstrap.Modal(App.$("#modal"))).show();
  },
  form(title, fields, onSubmit) {
    const html = `<form id="mf">${fields.map(([k, l, d]) => `<div class="mb-2"><label class="form-label small">${esc(l)}</label><input class="form-control form-control-sm" name="${k}" value="${esc(d || "")}"></div>`).join("")}<button class="btn btn-brand mt-2">Salvar</button></form>`;
    App.modal(esc(title), html);
    App.$("#mf").onsubmit = async (e) => { e.preventDefault(); const v = Object.fromEntries(new FormData(e.target)); Object.keys(v).forEach((k) => v[k] === "" && delete v[k]); try { await onSubmit(v); App.modalEl.hide(); } catch (err) { App.toast(err.message, "danger"); } };
  },
  logout() { location.reload(); },
  show(v) { ["boot", "login", "app"].forEach((x) => App.$("#view-" + x).classList.toggle("d-none", v !== x)); },
  async start() {
    try { await Local.ready; App.user = (await API.req("/api/auth/me")).user; }
    catch (e) {
      console.error(e); App.$("#boot-spin").classList.add("d-none");
      App.$("#boot-msg").textContent = "Não foi possível iniciar o ST AutoPR neste navegador: " + (e.message || e);
      App.$("#boot-note").textContent = "Tente recarregar a página. Use um navegador atualizado (Chrome, Edge ou Firefox) no computador.";
      return;
    }
    App.show("app");
    App.$("#user-box").textContent = "Dados guardados neste navegador";
    App.$("#menu").innerHTML = App.menu.map(([id, ic, l]) => `<a class="nav-link" href="#${id}" data-v="${id}"><i class="bi ${ic}"></i>${l}</a>`).join("");
    await App.loadCompanies(); App.route();
    App.$("#fab-opiniao").classList.remove("d-none");
    Teste.boasVindas();
  },
  async loadCompanies() {
    App.companies = await API.req("/api/companies");
    const sel = App.$("#company-select");
    sel.innerHTML = App.companies.map((c) => `<option value="${c.id}">${esc(c.razao_social)} — ${esc(c.cnpj)}</option>`).join("") || '<option value="">Nenhuma empresa</option>';
    App.cid = Number(sessionStorage.getItem("st_cid")) || (App.companies[0] && App.companies[0].id) || null;
    if (!App.companies.find((c) => c.id === App.cid)) App.cid = App.companies[0] ? App.companies[0].id : null;
    if (App.cid) sel.value = App.cid;
  },
  async route() {
    const v = (location.hash || "#dashboard").slice(1);
    document.querySelectorAll("#menu .nav-link").forEach((a) => a.classList.toggle("active", a.dataset.v === v));
    App.$("#sidebar").classList.remove("open");
    const el = App.$("#content");
    const needsCompany = !["legal", "tributario"].includes(v);
    if (needsCompany && !App.cid) { el.innerHTML = '<div class="panel text-center p-5"><i class="bi bi-building fs-1 text-brand"></i><h5 class="mt-2">Cadastre ou selecione uma empresa</h5><p class="text-muted">Informe o CNPJ do estabelecimento paranaense destinatário.</p><button class="btn btn-brand" id="b-first">Cadastrar empresa</button></div>'; App.$("#b-first").onclick = App.newCompany; return; }
    try { await (Views[v] || Views.dashboard)(el, App.cid); } catch (e) { el.innerHTML = `<div class="alert alert-danger">${esc(e.message)}</div>`; }
  },
  newCompany() { Empresa.abrir(); },
  editCompany() { const c = App.companies.find((x) => x.id === App.cid); if (c) Empresa.abrir(c); else Empresa.abrir(); },
};
document.addEventListener("DOMContentLoaded", () => {
  let mode = "login";
  document.querySelectorAll("#auth-tabs button").forEach((b) => (b.onclick = () => {
    mode = b.dataset.mode; document.querySelectorAll("#auth-tabs button").forEach((x) => x.classList.toggle("active", x === b));
    App.$("#name-group").classList.toggle("d-none", mode !== "register"); App.$("#auth-form button[type=submit]").textContent = mode === "login" ? "Entrar" : "Criar conta";
    App.$("#pw-hint").textContent = mode === "register" ? "(mínimo 10 caracteres)" : ""; App.$("#auth-pass").autocomplete = mode === "login" ? "current-password" : "new-password";
  }));
  App.$("#auth-form").onsubmit = async (e) => {
    e.preventDefault(); const err = App.$("#auth-error"); err.classList.add("d-none");
    try {
      const body = { email: App.$("#auth-email").value, password: App.$("#auth-pass").value }; if (mode === "register") body.name = App.$("#auth-name").value;
      const r = await API.req(`/api/auth/${mode}`, { method: "POST", body }); API.setToken(r.token); App.start();
    } catch (ex) { err.textContent = ex.message; err.classList.remove("d-none"); }
  };
  App.$("#btn-new-company").onclick = App.newCompany;
  App.$("#btn-edit-company").onclick = App.editCompany;
  App.$("#btn-backup").onclick = () => Local.backup().catch((e) => App.toast(e.message, "danger"));
  App.$("#in-restore").onchange = (e) => { const f = e.target.files[0]; if (f && confirm("Restaurar este backup? Os dados atuais deste navegador serão substituídos.")) Local.restore(f).catch((x) => App.toast(x.message, "danger")); e.target.value = ""; };
  App.$("#btn-wipe").onclick = () => { if (confirm("Apagar todas as empresas, notas e cadastros guardados neste navegador? Faça um backup antes, se quiser guardar.")) Local.wipe(); };
  App.$("#btn-opiniao").onclick = () => Teste.opiniao();
  App.$("#fab-opiniao").onclick = () => Teste.opiniao();
  App.$("#btn-menu").onclick = () => App.$("#sidebar").classList.toggle("open");
  App.$("#company-select").onchange = (e) => { App.cid = Number(e.target.value); sessionStorage.setItem("st_cid", App.cid); App.route(); };
  window.addEventListener("hashchange", () => { if (App.modalEl) App.modalEl.hide(); if (App.user) App.route(); });
  App.start();
});
