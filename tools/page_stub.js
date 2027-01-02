// page_stub.js : a minimal stand-in for the browser page, for the tests of the patcher page in Node.
// open(PAGE.html) reads the page; .page(options) runs its script on a fresh set of elements (one page instance).
// A page with several languages (make_patcher_html.py ... LANGS.json) is opened in one of them: open(PAGE.html, "de"),
// or the environment variable PAGE_LANG, else English. The stand-in then does what the page's first script does: it
// takes the elements of that language's <template> and gives the page script LANGS and LANG.
const fs = require("fs"), vm = require("vm"), zlib = require("zlib");
const crc = b => (zlib.crc32(b) >>> 0).toString(16).toUpperCase().padStart(8, "0");
class El {
  constructor(tag, id = "") { this.id = id; this.className = ""; this.hidden = / hidden\b/.test(tag); this.disabled = / disabled\b/.test(tag); this.checked = / checked\b/.test(tag);
    this.value = 0; this.files = []; this.dataset = {}; this.children = []; this.text = ""; const c = new Set(); this.classes = c;
    this.classList = { add: x => c.add(x), toggle: (x, on) => on ? c.add(x) : c.delete(x) }; }
  get textContent() { return this.text; }
  set textContent(t) { this.text = String(t); this.children = []; }
  append(...n) { this.children.push(...n); this.text += n.map(x => typeof x === "string" ? x : x.textContent).join(""); }
  setAttribute() {} removeAttribute() {} scrollIntoView() {} focus() {} click() {}
  getBoundingClientRect() { return { top: 0, bottom: 0 }; }
}
exports.crc = crc;
const sized = l => l.map(f => f.size === undefined && f.byteLength !== undefined ? Object.assign(f, { size: f.byteLength }) : f);      // (a Buffer stands for a file)
exports.open = (file, lang = process.env.PAGE_LANG || "en") => {
  const html = fs.readFileSync(file, "utf8").replace(/\r\n/g, "\n"), at = html.indexOf("<script>\nconst A = ");
  const script = html.slice(at + 8, html.indexOf("</script>", at)), tags = new Map();
  const lj = html.indexOf("\nvar LANGS = "), LANGS = lj < 0 ? null : JSON.parse(html.slice(lj + 13, html.indexOf(', LANG_KEY = "', lj)));
  if (LANGS && !LANGS[lang]) throw new Error("the page has no language " + lang);
  let part = html.slice(0, at);
  if (LANGS) { const a = part.indexOf('<template id="body-' + lang + '">'); part = part.slice(a, part.indexOf("</template>", a)); }
  for (const m of part.matchAll(/<[a-z0-9]+[^>]*\bid="(\w+)"[^>]*>/g)) { if (tags.has(m[1])) throw new Error("two elements with the id " + m[1]); tags.set(m[1], m[0]); }
  // old: a browser without DecompressionStream; px: pictures carry their pixels (Node has no canvas); fetch: the
  // page's fetch (without it the page has none, as a browser that cannot load from the internet)
  return { html, lang: LANGS ? lang : null, page({ old, px, fetch } = {}) {
    const els = {}, on = {}, st = { saved: null, name: null };
    const el = id => els[id] || (tags.has(id) ? els[id] = new El(tags.get(id), id) : null);      // (null for an id the page does not have, as in a browser)
    const ctx = {
      document: { getElementById: el, createElement: t => Object.assign(new El(""), { click() { if (this.download) st.name = this.download; } }), querySelectorAll: () => [], activeElement: null, body: {} },
      // a test file may carry .delay (ms until the read answers) and .unreadable (the read fails)
      FileReader: class { readAsArrayBuffer(f) {
        if (f.unreadable) { this.error = new Error("stub: not readable"); setTimeout(() => this.onerror(), f.delay || 0); return; }
        this.result = f.buffer.slice(f.byteOffset, f.byteOffset + f.byteLength); setTimeout(() => this.onload(), f.delay || 0); } },
      URL: { createObjectURL: blob => { st.saved = blob; return "blob:test"; }, revokeObjectURL: () => {} },
      addEventListener: (name, f) => { on[name] = f; }, matchMedia: () => ({ matches: true }), innerHeight: 1000,
      atob, Blob, Response, DecompressionStream, setTimeout, console,
    };
    if (LANGS) Object.assign(ctx, { LANGS, LANG: lang, LANG_KEY: "duel-masters-patcher-lang" });
    if (old) delete ctx.DecompressionStream;
    if (fetch) ctx.fetch = fetch;
    vm.createContext(ctx); vm.runInContext(script, ctx, { filename: "patcher-page.js" });
    if (px) ctx.artPixels = async f => { if (!f.px) throw new Error("stub: not a picture"); return f.px; };
    if (px) ctx.packPixels = async f => { if (!f.pack) throw new Error("stub: not a picture"); return f.pack; };
    const js = code => vm.runInContext(code, ctx);
    const settle = async () => { for (let i = 0; i < 4000 && js("reading[1] || reading[2]"); i++) await new Promise(r => setTimeout(r, 5)); };
    return {
      el, js, ctx, st, settle,
      async pick(box, ...files) { el("f" + box).onchange({ target: { files: sized(files) } }); await settle(); },
      pickNoWait(box, file) { el("f" + box).onchange({ target: { files: [file] } }); },
      async drop(...files) { await on.drop({ preventDefault() {}, dataTransfer: { types: ["Files"], files: sized(files), items: files.map(f => ({ webkitGetAsEntry: () => ({ isDirectory: !!f.folder }) })) } }); await settle(); },
      async reload(f1 = []) { el("f1").files = sized(f1); on.pageshow(); await settle(); await settle(); },
      remove(box) { el("f" + box).onchange({ target: { files: [] } }); },
      empty(box) { el("f" + box).onchange({ target: { files: [] } }); },
      nc(tick) { el("nc").checked = tick; el("nc").onchange(); }, old(tick) { el("old").checked = tick; el("old").onchange(); },
      pics(files) { el("f3").onchange({ target: { files } }); },
      async go() { st.saved = null; if (el("go").disabled) return null; await el("go").onclick(); return st.saved ? Buffer.from(await st.saved.arrayBuffer()) : null; },
      // the steps as the player sees them: "done due later later", and what the last one shows
      steps() { return ["p1", "p2", "p3", "p5", "p4"].filter(el).map(i => el(i).dataset.s).join(" "); }, run() { return el("app").dataset.run; },
      text() { return ["s1", "s2", "s3", "s4", "r3"].filter(el).map(s => el(s).textContent).filter(Boolean).join(" | ").replace(/\s*\n\s*/g, " / "); },
    };
  } };
};
