// O ST AutoPR roda inteiro no navegador: o backend Python (motor tributário, leitor de XML,
// auditoria, relatórios) é executado pelo Pyodide. Nenhum XML sai do seu computador e não
// há servidor pago. Os dados ficam no armazenamento deste navegador (IndexedDB).
const PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
const DB_DIR = "/data";
const DB_PATH = DB_DIR + "/st_autopr.db";
// Pacotes em Python puro baixados do PyPI na primeira visita (depois o navegador guarda em cache).
const PY_PACKAGES = [
  "flask==3.1.3", "werkzeug==3.1.9", "jinja2==3.1.6", "itsdangerous==2.2.0", "click==8.5.1", "blinker==1.9.0",
  "flask-sqlalchemy==3.1.1", "pyjwt==2.10.1", "openpyxl==3.1.5", "et-xmlfile==2.0.0", "reportlab==4.4.3", "charset-normalizer",
];

const Local = {
  py: null, bridge: null, ready: null, user: null, pandasLoaded: false,
  status(msg) { const el = document.getElementById("boot-msg"); if (el) el.textContent = msg; },
  async boot() {
    Local.status("Carregando o Python no navegador…");
    await new Promise((ok, fail) => { const s = document.createElement("script"); s.src = PYODIDE_URL + "pyodide.js"; s.onload = ok; s.onerror = () => fail(new Error("Não foi possível baixar o Pyodide")); document.head.appendChild(s); });
    const py = await loadPyodide({ indexURL: PYODIDE_URL });
    Local.py = py;
    Local.status("Carregando bibliotecas (lxml, SQLAlchemy, pydantic)…");
    await py.loadPackage(["micropip", "lxml", "sqlalchemy", "pydantic", "sqlite3", "pillow", "markupsafe", "typing-extensions", "ssl"]);
    Local.status("Carregando Flask e os geradores de Excel e PDF…");
    const micropip = py.pyimport("micropip");
    await micropip.install(PY_PACKAGES);
    Local.status("Carregando o motor tributário…");
    const zip = await fetch("py/backend.zip", { cache: "no-cache" });
    if (!zip.ok) throw new Error("Pacote do backend não encontrado");
    py.unpackArchive(await zip.arrayBuffer(), "zip", { extractDir: "/st_autopr" });
    py.FS.writeFile("/st_autopr/bridge.py", await (await fetch("py/bridge.py", { cache: "no-cache" })).text());
    try { py.FS.mkdir(DB_DIR); } catch (e) {}
    py.FS.mount(py.FS.filesystems.IDBFS, {}, DB_DIR);
    await Local.sync(true);
    Local.status("Abrindo seus dados…");
    py.runPython("import sys\nif '/st_autopr' not in sys.path: sys.path.insert(0, '/st_autopr')");
    Local.bridge = py.pyimport("bridge");
    const u = Local.bridge.start(DB_PATH);
    Local.user = u.toJs({ dict_converter: Object.fromEntries }); u.destroy();
    await Local.sync(false);
  },
  sync(populate) { return new Promise((ok, fail) => Local.py.FS.syncfs(populate, (err) => (err ? fail(err) : ok()))); },
  async request(method, path, body) {
    await Local.ready;
    if (path.startsWith("/api/tax/import-excel") && !Local.pandasLoaded) {
      App.toast("Carregando o leitor de planilhas, aguarde…", "info");
      await Local.py.loadPackage("pandas"); Local.pandasLoaded = true;
    }
    let jsonBody = null, files = null;
    if (body instanceof FormData) {
      files = [];
      for (const [k, v] of body.entries()) if (v instanceof File) files.push([k, v.name, new Uint8Array(await v.arrayBuffer())]);
    } else if (typeof body === "string") jsonBody = body;
    else if (body) jsonBody = JSON.stringify(body);
    // dá tempo de a tela mostrar "processando" antes de o Python ocupar o navegador
    await new Promise((r) => setTimeout(r, 30));
    const pyFiles = files ? Local.py.toPy(files) : null;
    let res;
    try { res = Local.bridge.request(method, path, jsonBody, pyFiles); } finally { if (pyFiles) pyFiles.destroy(); }
    const out = res.toJs(); res.destroy();
    const [status, ctype, disposition, bytes] = out;
    if (method !== "GET") await Local.sync(false);
    return { status, ctype, disposition, bytes };
  },
  async backup() {
    await Local.ready; await Local.sync(false);
    const bytes = Local.py.FS.readFile(DB_PATH);
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([bytes], { type: "application/x-sqlite3" }));
    a.download = `st-autopr-backup-${new Date().toISOString().slice(0, 10)}.db`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  },
  async restore(file) {
    await Local.ready;
    const bytes = new Uint8Array(await file.arrayBuffer());
    if (new TextDecoder().decode(bytes.slice(0, 15)) !== "SQLite format 3") throw new Error("O arquivo não é um backup do ST AutoPR");
    Local.bridge.close_db();
    Local.py.FS.writeFile(DB_PATH, bytes); await Local.sync(false); sessionStorage.clear(); location.reload();
  },
  async wipe() {
    await Local.ready; Local.bridge.close_db();
    try { Local.py.FS.unlink(DB_PATH); } catch (e) {}
    await Local.sync(false); sessionStorage.clear(); location.reload();
  },
};
Local.ready = Local.boot();

const API = {
  token: "local",
  async req(path, opts = {}) {
    const r = await Local.request(opts.method || "GET", path, opts.body);
    if (opts.raw) { if (r.status >= 400) throw new Error("Falha na exportação"); return new Blob([r.bytes], { type: r.ctype }); }
    let data = null; try { data = JSON.parse(new TextDecoder().decode(r.bytes)); } catch (e) {}
    if (r.status >= 400) { const e = new Error((data && (data.error || "")) + (data && data.detalhes ? " — " + data.detalhes.join("; ") : "") || "Erro " + r.status); e.status = r.status; e.data = data; throw e; }
    return data;
  },
  setToken() {},
};
