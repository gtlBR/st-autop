// Preparação de guia de ICMS-ST (GR-PR ou GNRE) a partir do cálculo e registro LOCAL da guia gerada pelo usuário.
// O ST AutoPR não gera guia, código de barras, linha digitável nem Pix e não acessa o portal: ele organiza os dados
// para você conferir e digitar/colar no portal oficial. Nada sai do navegador; o portal só abre quando você clica.
const Guia = {
  hoje() { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); },
  num(v) { return Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); },
  parseNum(s) { const t = String(s || "").trim().replace(/[R$\s]/g, ""); const n = Number(t.includes(",") ? t.replace(/\./g, "").replace(",", ".") : t); return Number.isFinite(n) ? Math.round(n * 100) / 100 : NaN; },
  async copiar(txt) {
    try { await navigator.clipboard.writeText(txt); }
    catch (e) { const ta = document.createElement("textarea"); ta.value = txt; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
    App.toast("Copiado", "info");
  },
  // Situação de registro, para a apuração: "guia registrada" ou "sem guia registrada", com divergência.
  statusHtml(s) {
    if (!s || !s.guias || !s.guias.length) return '<span class="small text-muted">sem guia registrada</span>';
    const g = s.guias[s.guias.length - 1];
    return `<span class="st st-AZUL" title="Registro feito por você neste navegador">guia registrada</span> <span class="small">${money(s.total_registrado)} em ${fdate(g.data_emissao)}${s.guias.length > 1 ? ` (${s.guias.length} guias)` : ""}</span>`
      + (s.divergente ? `<div class="small text-danger"><i class="bi bi-exclamation-triangle"></i> Difere do calculado em ${money(s.diferenca)}</div>` : "");
  },

  // Painel "Guias do período" na apuração.
  async painel(box, cid, onChange) {
    const p = await API.req(`/api/companies/${cid}/guias/periodos`);
    if (!p.length) { box.innerHTML = ""; return; }
    box.innerHTML = `<div class="panel mb-3"><div class="d-flex flex-wrap align-items-center gap-2 mb-2"><h6 class="mb-0"><i class="bi bi-receipt"></i> Guia de ICMS-ST do período</h6>
      <span class="small text-muted">o valor vem do cálculo; você confere e gera a guia no site oficial (GR-PR ou GNRE)</span></div>
      <div class="table-wrap"><table class="table table-sm mb-0"><thead><tr><th>Referência</th><th class="text-end">Notas</th><th class="text-end">ICMS-ST a recolher</th><th>Situação do valor</th><th>Guia</th><th></th></tr></thead><tbody>
      ${p.map((x, k) => `<tr><td class="fw-semibold">${esc(x.referencia)}</td><td class="text-end">${x.notas}</td>
        <td class="text-end fw-bold text-brand">${x.pronto ? money(x.valor) : `<span class="text-muted fw-normal" title="Prévia: não usar para recolhimento">${money(x.previa)} (prévia)</span>`}</td>
        <td>${x.pronto ? '<span class="st st-VERDE">DEFINITIVO</span>' : `<span class="st st-${x.previa ? "AMARELO" : "CINZA"}">${x.previa ? "PRELIMINAR" : "SEM VALOR"}</span><div class="small text-muted sit-txt mt-1">${esc(x.motivo)}</div>`}</td>
        <td>${Guia.statusHtml(x)}${x.guias.length ? ` <button class="btn btn-link btn-sm p-0 ms-1" data-g="${k}">ver ou apagar</button>` : ""}</td>
        <td class="text-end text-nowrap">${x.pronto ? `<button class="btn btn-sm btn-brand" data-k="${k}"><i class="bi bi-input-cursor-text"></i> Dados digitáveis</button>` : `<button class="btn btn-sm btn-outline-secondary" data-k="${k}" title="${esc(x.motivo)}"><i class="bi bi-info-circle"></i> Por que não está pronta?</button>`}</td></tr>`).join("")}
      </tbody></table></div></div>`;
    box.querySelectorAll("[data-k]").forEach((b) => (b.onclick = () => Guia.abrir(cid, { escopo: "PERIODO", competencia: p[Number(b.dataset.k)].competencia }, onChange)));
    box.querySelectorAll("[data-g]").forEach((b) => (b.onclick = () => Guia.gerenciar(cid, { escopo: "PERIODO", competencia: p[Number(b.dataset.g)].competencia }, onChange)));
  },

  // Versão de demonstração: 3 aberturas de "Dados digitáveis" por dia, contadas só neste navegador (localStorage).
  // Não há servidor, cobrança nem coleta de dados. Zera sozinho à meia-noite (horário do computador) ou pelo botão da tela da versão paga.
  Demo: {
    LIMITE: 3, CHAVE: "stautopr.demo.usos",
    ler() { let d = {}; try { d = JSON.parse(localStorage.getItem(this.CHAVE) || "{}"); } catch (e) {} return d.dia === Guia.hoje() ? d : { dia: Guia.hoje(), usos: 0 }; },
    restantes() { return Math.max(0, this.LIMITE - this.ler().usos); },
    usar() { const d = this.ler(); if (d.usos >= this.LIMITE) return false; d.usos += 1; try { localStorage.setItem(this.CHAVE, JSON.stringify(d)); } catch (e) {} return true; },
    zerar() { try { localStorage.removeItem(this.CHAVE); } catch (e) {} },
  },

  // Tela da "versão paga" (só demonstração): sem preço, sem campos de pagamento, nada é cobrado nem coletado.
  pago(motivo) {
    const titulo = motivo === "imprimir" ? "Imprimir guia é um recurso da versão paga" : `Você usou os ${Guia.Demo.LIMITE} acessos gratuitos de hoje`;
    const texto = motivo === "imprimir"
      ? "Na versão gratuita você copia os dados digitáveis e gera a guia no site oficial da Sefa PR ou da GNRE."
      : `A versão gratuita abre os dados digitáveis ${Guia.Demo.LIMITE} vezes por dia neste navegador. O contador volta a zero à meia-noite.`;
    App.modal("ST AutoPR Pro <span class=\"badge text-bg-warning align-middle\">DEMONSTRAÇÃO</span>", `
      <div class="alert alert-warning small py-2"><i class="bi bi-info-circle"></i> <b>Tela de demonstração.</b> A versão paga ainda não existe: nada é cobrado, não há campos de pagamento e nenhum dado é coletado ou enviado.</div>
      <h6 class="fw-semibold">${esc(titulo)}</h6><p class="small">${esc(texto)}</p>
      <div class="border rounded p-3 small"><div class="fw-semibold mb-1">Plano Pro (ilustrativo)</div>
        <ul class="mb-2"><li>Dados digitáveis sem limite diário</li><li>Imprimir guia</li><li>Valor: a definir</li></ul>
        <button class="btn btn-secondary btn-sm" type="button" disabled>Assinar (indisponível na demonstração)</button></div>`,
      `<button class="btn btn-outline-secondary btn-sm" id="g-zerar" type="button" title="Só para apresentar o recurso de novo">Zerar contador da demonstração</button><button class="btn btn-outline-secondary btn-sm" data-bs-dismiss="modal">Fechar</button>`);
    document.querySelector("#g-zerar").onclick = () => { Guia.Demo.zerar(); App.toast(`Contador zerado: ${Guia.Demo.LIMITE} acessos gratuitos de novo hoje.`, "info"); };
  },

  async abrir(cid, alvo, onChange) {
    const q = new URLSearchParams(alvo).toString();
    let ctx;
    try { ctx = await API.req(`/api/companies/${cid}/guias/preparo?${q}`); } catch (e) { App.toast(e.message, "danger"); return; }
    if (!ctx.pronto) return Guia.previa(ctx);
    if (!Guia.Demo.usar()) return Guia.pago("limite");
    Guia.modal(cid, ctx, onChange);
  },

  // Valor não definitivo: só um resumo marcado como prévia, sem portal e sem registro.
  previa(ctx) {
    const ref = ctx.escopo === "OPERACAO" ? `NF-e ${esc(ctx.referencia.nf_numero)}/${esc(ctx.referencia.nf_serie)}` : esc(ctx.referencia.periodo);
    App.modal("Guia ainda não está pronta", `<div class="alert alert-warning small"><b>Prévia, não usar para recolhimento.</b> ${esc(ctx.motivo)}</div>
      <dl class="row small mb-0"><dt class="col-5">Referência</dt><dd class="col-7">${ref}</dd>
      <dt class="col-5">ICMS-ST definitivo</dt><dd class="col-7">${money(ctx.valor)}</dd>
      <dt class="col-5">ICMS-ST em prévia</dt><dd class="col-7">${money(ctx.previa)} <span class="text-muted">(prévia, não usar para recolhimento)</span></dd></dl>
      <p class="small text-muted mt-2 mb-0">Quando todos os itens estiverem calculados com cadastro validado, o botão Dados digitáveis fica disponível.</p>`,
      '<button class="btn btn-outline-secondary btn-sm" data-bs-dismiss="modal">Fechar</button>');
  },

  modal(cid, ctx, onChange) {
    const op = ctx.escopo === "OPERACAO", r = ctx.referencia, c = ctx.contribuinte;
    const tipo0 = ctx.tipo_padrao in ctx.sugestoes ? ctx.tipo_padrao : "GR-PR";
    const linha = (id, label, val, extra = "") => `<div class="col-md-6"><label class="form-label small mb-0">${label}</label><div class="input-group input-group-sm">
      <input class="form-control" id="${id}" value="${esc(val)}" readonly><button class="btn btn-outline-secondary" type="button" data-copy="${id}" title="Copiar"><i class="bi bi-clipboard"></i></button></div>${extra}</div>`;
    App.modal(`Dados digitáveis da guia de ICMS-ST · ${op ? `NF-e ${esc(r.nf_numero)}` : esc(r.periodo)}`, `
      <div class="alert alert-info small py-2"><i class="bi bi-shield-lock"></i> O ST AutoPR não envia seus dados; você confere e digita/cola no site oficial. Quem gera a guia é o site da Sefa PR ou da GNRE.</div>
      <div class="small text-muted mb-2"><i class="bi bi-info-circle"></i> Versão de demonstração: ${Guia.Demo.restantes()} de ${Guia.Demo.LIMITE} acessos gratuitos restantes hoje neste navegador.</div>
      ${ctx.ie_faltando ? `<div class="alert alert-warning small py-2 d-flex align-items-center gap-2"><span><i class="bi bi-exclamation-triangle"></i> A empresa está sem inscrição estadual. O portal costuma pedir a IE.</span><button class="btn btn-sm btn-outline-dark ms-auto" id="g-empresa" type="button">Completar cadastro</button></div>` : ""}
      ${ctx.divergencias ? `<div class="alert alert-warning small py-2"><i class="bi bi-exclamation-triangle"></i> ${ctx.divergencias} item(ns) com divergência de CEST/CST. Confira antes de recolher.</div>` : ""}
      ${ctx.guias.length ? `<div class="alert alert-secondary small py-2"><b>Já registrada:</b> ${ctx.guias.map((x) => `${esc(x.tipo)} ${money(x.valor)} em ${fdate(x.data_emissao)}`).join("; ")}${ctx.divergente ? ` · <span class="text-danger">difere do calculado em ${money(ctx.diferenca)}</span>` : ""}</div>` : ""}
      <div class="mb-2"><label class="form-label small mb-1 fw-semibold">Tipo de guia</label>
        <div class="d-flex flex-wrap gap-3">${["GR-PR", "GNRE"].map((t) => `<div class="form-check"><input class="form-check-input" type="radio" name="g-tipo" id="g-t-${t}" value="${t}" ${t === tipo0 ? "checked" : ""}><label class="form-check-label small" for="g-t-${t}"><b>${t}</b> · ${t === "GR-PR" ? "guia do Paraná, aceita Pix" : "guia nacional (GNRE)"}</label></div>`).join("")}</div></div>
      <div class="mb-2"><label class="form-label small mb-0 fw-semibold">Código de receita <span class="badge text-bg-warning">sugestão a conferir</span></label>
        <div class="input-group input-group-sm"><input class="form-control mono" id="g-cod"><button class="btn btn-outline-secondary" type="button" data-copy="g-cod" title="Copiar"><i class="bi bi-clipboard"></i></button></div>
        <div class="form-text" id="g-cod-help"></div>
        <div class="alert alert-warning small py-1 px-2 mt-1 mb-0"><i class="bi bi-exclamation-triangle"></i> Confira o código de receita da sua hipótese de recolhimento. Guia emitida não pode ser alterada; se errar, é preciso emitir outra.</div></div>
      <div class="row g-2">
        ${linha("g-razao", "Razão social", c.razao_social)}${linha("g-cnpj", "CNPJ", c.cnpj)}
        ${linha("g-ie", "Inscrição estadual", c.ie || "não cadastrada")}${linha("g-ref", "Período de referência (mês/ano)", r.periodo)}
        ${op ? linha("g-nf", "NF-e (número/série)", `${r.nf_numero}/${r.nf_serie}`) + linha("g-chave", "Chave da NF-e", r.nf_chave) : ""}
        <div class="col-md-6"><label class="form-label small mb-0">Valor (R$)</label><div class="input-group input-group-sm">
          <input class="form-control fw-bold" id="g-valor" value="${Guia.num(ctx.valor)}" readonly><button class="btn btn-outline-secondary" type="button" data-copy="g-valor" title="Copiar"><i class="bi bi-clipboard"></i></button>
          <button class="btn btn-outline-secondary" type="button" id="g-alt">Alterar</button></div>
          <div class="d-none mt-1" id="g-alt-box"><div class="form-check small"><input class="form-check-input" type="checkbox" id="g-alt-ok"><label class="form-check-label" for="g-alt-ok">Confirmo que vou informar um valor diferente do calculado (${money(ctx.valor)}). Os dois valores ficam registrados.</label></div></div></div>
        <div class="col-md-6"><label class="form-label small mb-0">Vencimento (sugestão)</label><div class="input-group input-group-sm">
          <input type="date" class="form-control" id="g-venc" value="${esc(ctx.vencimento_sugerido)}"><button class="btn btn-outline-secondary" type="button" data-copy="g-venc" title="Copiar"><i class="bi bi-clipboard"></i></button></div>
          <div class="form-text">${esc(ctx.vencimento_ajuda)}</div></div>
        ${c.municipio ? linha("g-mun", "Município (só se o portal pedir)", c.municipio) : ""}
        <div class="col-12"><label class="form-label small mb-0">Informações complementares</label><div class="input-group input-group-sm">
          <input class="form-control" id="g-info" value="${esc(ctx.informacoes_complementares)}" readonly><button class="btn btn-outline-secondary" type="button" data-copy="g-info" title="Copiar"><i class="bi bi-clipboard"></i></button></div></div>
      </div>
      <div class="d-flex justify-content-end mt-2"><button class="btn btn-sm btn-outline-brand" id="g-todos" type="button"><i class="bi bi-clipboard-check"></i> Copiar todos os dados</button></div>
      <hr><div id="g-passos"></div>
      <div id="g-reg" class="d-none"></div>`,
      `<button class="btn btn-outline-secondary btn-sm" data-bs-dismiss="modal">Fechar</button><button class="btn btn-outline-brand btn-sm" id="g-imprimir" type="button" title="Recurso da versão paga (demonstração)"><i class="bi bi-printer"></i> Imprimir guia <span class="badge text-bg-warning">PRO</span></button><button class="btn btn-outline-brand btn-sm" id="g-ja" type="button">Já gerei, registrar</button><button class="btn btn-brand btn-sm" id="g-portal" type="button"></button>`);
    const $ = (s) => document.querySelector(s);
    const tipo = () => document.querySelector('input[name="g-tipo"]:checked').value;
    const dataBr = (iso) => (iso ? iso.split("-").reverse().join("/") : "");
    const valCopia = (id) => (id === "g-venc" ? dataBr($("#g-venc").value) : $("#" + id).value);
    const setTipo = () => {
      const t = tipo(), s = ctx.sugestoes[t], portal = ctx.portais[t];
      $("#g-cod").value = s.ultimo || s.codigo;
      $("#g-cod-help").textContent = `${s.ultimo && s.ultimo !== s.codigo ? `Última escolha desta empresa. Sugestão: ${s.codigo} (${s.descricao}). ` : `${s.descricao}. `}${s.nota}`;
      $("#g-portal").innerHTML = `<i class="bi bi-box-arrow-up-right"></i> ${esc(portal.botao)}`;
      const passos = t === "GR-PR"
        ? ["Clique em Abrir emissão da GR-PR: a tela oficial da Sefa PR abre em outra aba, sem nenhum dado preenchido.", "Na tela de emissão, informe o código de receita que você conferiu.", "Digite ou cole CNPJ ou IE, referência, valor e vencimento copiados daqui. Confira tudo antes de gerar.", "Gere a guia no site da Sefa PR, pague por lá (boleto ou Pix) e volte aqui para registrar."]
        : ["Clique em Abrir página da GNRE: a página oficial da Fazenda PR abre em outra aba, sem nenhum dado preenchido.", "Siga o link da página para o Portal Nacional da GNRE, escolha PR como UF favorecida e a receita que você conferiu.", "Digite ou cole CNPJ, IE, referência, documento de origem, valor e vencimento copiados daqui. Confira tudo antes de gerar.", "Gere a guia no portal e volte aqui para registrar."];
      $("#g-passos").innerHTML = `<div class="small fw-semibold mb-1">Passo a passo na ${esc(portal.nome)}</div><ol class="small mb-0">${passos.map((x) => `<li>${esc(x)}</li>`).join("")}</ol>`;
    };
    document.querySelectorAll('input[name="g-tipo"]').forEach((x) => (x.onchange = setTipo)); setTipo();
    document.querySelectorAll("#modal [data-copy]").forEach((b) => (b.onclick = () => Guia.copiar(valCopia(b.dataset.copy))));
    if ($("#g-empresa")) $("#g-empresa").onclick = () => { App.modalEl.hide(); setTimeout(() => App.editCompany(), 300); };
    $("#g-alt").onclick = () => $("#g-alt-box").classList.toggle("d-none");
    $("#g-alt-ok").onchange = (e) => { const v = $("#g-valor"); v.readOnly = !e.target.checked; if (!e.target.checked) v.value = Guia.num(ctx.valor); else v.focus(); };
    $("#g-todos").onclick = () => {
      const campos = [["Tipo de guia", tipo()], ["Código de receita", $("#g-cod").value], ["Razão social", c.razao_social], ["CNPJ", c.cnpj], ["Inscrição estadual", c.ie || ""],
        ["Período de referência", r.periodo], ...(op ? [["NF-e", `${r.nf_numero}/${r.nf_serie}`], ["Chave da NF-e", r.nf_chave]] : []), ["Valor", $("#g-valor").value],
        ["Vencimento", dataBr($("#g-venc").value)], ...(c.municipio ? [["Município", c.municipio]] : []), ["Informações complementares", ctx.informacoes_complementares]];
      Guia.copiar(campos.map(([k, v]) => `${k}: ${v}`).join("\n"));
    };
    const campos = { tipo, valor: () => $("#g-valor").value, venc: () => $("#g-venc").value, cod: () => $("#g-cod").value, alterado: () => $("#g-alt-ok").checked };
    const lembrar = () => API.req(`/api/companies/${cid}/guias/preferencia`, { method: "PUT", body: { tipo: tipo(), escopo: ctx.escopo, codigo_receita: $("#g-cod").value } }).catch(() => {});
    $("#g-portal").onclick = () => {
      window.open(ctx.portais[tipo()].url, "_blank", "noopener");
      lembrar(); Guia.perguntar(cid, ctx, campos, onChange);
    };
    // Para quem gerou a guia antes (ou em outro momento) e só quer registrar.
    $("#g-imprimir").onclick = () => Guia.pago("imprimir");
    $("#g-ja").onclick = () => { lembrar(); Guia.perguntar(cid, ctx, campos, onChange, true); };
  },

  // Depois de abrir o portal: "Você gerou a guia?" e o registro local.
  perguntar(cid, ctx, f, onChange, direto = false) {
    const box = document.querySelector("#g-reg"); box.classList.remove("d-none");
    box.innerHTML = `<hr><div class="d-flex flex-wrap align-items-center gap-2"><span class="fw-semibold small">Você gerou a guia no portal?</span>
      <button class="btn btn-sm btn-brand" id="g-sim" type="button">Sim, registrar</button><button class="btn btn-sm btn-outline-secondary" id="g-nao" type="button">Ainda não</button></div><div id="g-form"></div>`;
    box.scrollIntoView({ behavior: "smooth", block: "nearest" });
    box.querySelector("#g-nao").onclick = () => { box.classList.add("d-none"); };
    box.querySelector("#g-sim").onclick = () => {
      box.querySelector("#g-form").innerHTML = `<div class="row g-2 mt-1">
        <div class="col-md-4"><label class="form-label small mb-0">Número da guia (opcional)</label><input class="form-control form-control-sm" id="r-num"></div>
        <div class="col-md-4"><label class="form-label small mb-0">Data de emissão</label><input type="date" class="form-control form-control-sm" id="r-emis" value="${Guia.hoje()}"></div>
        <div class="col-md-4"><label class="form-label small mb-0">Vencimento</label><input type="date" class="form-control form-control-sm" id="r-venc" value="${esc(f.venc())}"></div>
        <div class="col-md-4"><label class="form-label small mb-0">Tipo</label><input class="form-control form-control-sm" value="${esc(f.tipo())}" readonly></div>
        <div class="col-md-4"><label class="form-label small mb-0">Código de receita</label><input class="form-control form-control-sm" id="r-cod" value="${esc(f.cod())}"></div>
        <div class="col-md-4"><label class="form-label small mb-0">Valor da guia (R$)</label><input class="form-control form-control-sm" value="${esc(f.valor())}" readonly></div>
        <div class="col-12 small text-muted">O registro fica só neste navegador e serve para o seu controle. Para mudar o valor, use Alterar acima e confirme.</div>
        <div class="col-12 text-end"><button class="btn btn-sm btn-brand" id="r-ok" type="button"><i class="bi bi-check-lg"></i> Registrar guia</button></div></div>`;
      box.querySelector("#r-ok").onclick = async () => {
        const valor = Guia.parseNum(f.valor());
        if (!(valor > 0)) { App.toast("Valor inválido.", "danger"); return; }
        const body = { escopo: ctx.escopo, competencia: ctx.competencia, invoice_id: ctx.invoice_id, tipo: f.tipo(), codigo_receita: box.querySelector("#r-cod").value,
          numero: box.querySelector("#r-num").value, data_emissao: box.querySelector("#r-emis").value, vencimento: box.querySelector("#r-venc").value, valor, confirmar_valor_alterado: f.alterado() };
        try {
          await API.req(`/api/companies/${cid}/guias`, { method: "POST", body });
          App.modalEl.hide(); App.toast(Math.abs(valor - ctx.valor) > 0.005 ? "Guia registrada com valor diferente do calculado." : "Guia registrada.", Math.abs(valor - ctx.valor) > 0.005 ? "warning" : "success");
          if (onChange) onChange();
        } catch (e) { App.toast(e.message, "danger"); }
      };
    };
    if (direto) box.querySelector("#g-sim").click();
  },

  // Lista dos registros de uma referência, com exclusão.
  async gerenciar(cid, alvo, onChange) {
    const ctx = await API.req(`/api/companies/${cid}/guias/preparo?${new URLSearchParams(alvo)}`);
    App.modal("Guias registradas", `<p class="small text-muted">Registros feitos por você neste navegador. Apagar um registro não cancela a guia no portal.</p>
      <table class="table table-sm small"><thead><tr><th>Tipo</th><th>Código</th><th>Nº</th><th>Emissão</th><th>Vencimento</th><th class="text-end">Valor</th><th></th></tr></thead><tbody>
      ${ctx.guias.map((x) => `<tr><td>${esc(x.tipo)}</td><td class="mono">${esc(x.codigo_receita || "—")}</td><td>${esc(x.numero || "—")}</td><td>${fdate(x.data_emissao)}</td><td>${fdate(x.vencimento)}</td>
        <td class="text-end">${money(x.valor)}${x.valor_alterado ? `<div class="text-muted">calculado ${money(x.valor_calculado)}</div>` : ""}</td><td class="text-end"><button class="btn btn-sm btn-outline-danger" data-del="${x.id}" title="Apagar registro"><i class="bi bi-trash"></i></button></td></tr>`).join("")}</tbody></table>
      ${ctx.divergente ? `<div class="alert alert-warning small py-2">O total registrado difere do calculado (${money(ctx.valor)}) em ${money(ctx.diferenca)}.</div>` : ""}`,
      '<button class="btn btn-outline-secondary btn-sm" data-bs-dismiss="modal">Fechar</button>');
    document.querySelectorAll("#modal [data-del]").forEach((b) => (b.onclick = async () => {
      if (!confirm("Apagar este registro de guia? A guia gerada no portal não é afetada.")) return;
      try { await API.req(`/api/companies/${cid}/guias/${b.dataset.del}`, { method: "DELETE" }); App.modalEl.hide(); App.toast("Registro apagado."); if (onChange) onChange(); } catch (e) { App.toast(e.message, "danger"); }
    }));
  },
};
