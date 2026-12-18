/* Versão de teste grátis: aviso de boas-vindas e botão "Dar opinião".
   O formulário de opinião é uma página à parte (ex.: Google Forms) que a pessoa abre em outra aba.
   Nada dos dados do app (notas, XMLs, cálculos, empresas) é enviado por aqui. */

// Cole aqui o link do formulário de opinião (Google Forms, por exemplo: https://forms.gle/...).
// Enquanto estiver vazio, o botão mostra que o formulário está sendo preparado.
const FORMULARIO_OPINIAO = "";

const Teste = {
  CHAVE: "stautopr.teste.boasvindas",

  link() { return /^https:\/\/[^\s"'<>]+$/.test(FORMULARIO_OPINIAO) ? FORMULARIO_OPINIAO : ""; },

  opiniao() {
    const url = Teste.link();
    const item = (ic, t) => `<div class="col-6 col-md-3"><div class="op-item"><i class="bi ${ic}"></i>${t}</div></div>`;
    App.modal(`<i class="bi bi-chat-heart text-brand"></i> Dê sua opinião sobre o ST AutoPR`, `
      <p class="mb-3">O ST AutoPR está em <b>teste grátis</b>, e o que você contar decide o que melhora primeiro.</p>
      <div class="small text-muted mb-2">O formulário pede:</div>
      <div class="row g-2 mb-3">
        ${item("bi-person", "Nome")}${item("bi-whatsapp", "WhatsApp")}${item("bi-building", "Empresa")}${item("bi-chat-text", "O que achou")}
      </div>
      <div class="alert alert-info small py-2 mb-0"><i class="bi bi-shield-lock"></i> O formulário abre em outra aba, fora do ST AutoPR.
        Nada das suas notas, XMLs ou cálculos é enviado: você escreve só o que quiser contar.</div>
      ${url ? "" : `<div class="alert alert-warning small py-2 mt-2 mb-0"><i class="bi bi-hourglass-split"></i> O formulário de opinião está sendo preparado. Volte em breve.</div>`}`,
      `<button class="btn btn-outline-secondary btn-sm" data-bs-dismiss="modal">Fechar</button>` + (url
        ? `<a class="btn btn-brand btn-sm" href="${esc(url)}" target="_blank" rel="noopener noreferrer"><i class="bi bi-box-arrow-up-right"></i> Abrir formulário</a>`
        : `<button class="btn btn-secondary btn-sm" type="button" disabled>Formulário em preparação</button>`));
  },

  boasVindas() {
    try { if (localStorage.getItem(Teste.CHAVE)) return; localStorage.setItem(Teste.CHAVE, "1"); } catch (e) { return; }
    const linha = (ic, t, d) => `<div class="bv-row"><div class="bv-ic"><i class="bi ${ic}"></i></div><div><div class="fw-semibold">${t}</div><div class="small text-muted">${d}</div></div></div>`;
    App.modal(`Bem-vindo ao ST AutoPR <span class="teste-pill align-middle ms-1"><i class="bi bi-stars"></i> TESTE GRÁTIS</span>`, `
      ${linha("bi-gift", "Grátis durante o teste", "Use à vontade, sem pagar nada e sem criar conta.")}
      ${linha("bi-hourglass-split", "Valores em validação", "Os cálculos ainda estão sendo conferidos. Use como apoio e confira antes de uma apuração oficial.")}
      ${linha("bi-shield-lock", "Seus dados ficam com você", "As notas e os cálculos ficam guardados só neste navegador.")}
      ${linha("bi-chat-heart", "Sua opinião conta", "Conte o que achou no botão Dar opinião, no topo ou no canto da tela.")}`,
      `<button class="btn btn-outline-brand btn-sm" id="bv-opiniao" type="button"><i class="bi bi-chat-heart"></i> Dar opinião</button><button class="btn btn-brand btn-sm" data-bs-dismiss="modal">Começar a testar</button>`);
    document.querySelector("#bv-opiniao").onclick = () => Teste.opiniao();
  },
};
