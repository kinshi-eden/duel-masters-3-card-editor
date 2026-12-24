// test_nc_page.js [PIXELS.json OUT.gba]   (node newcards/test_nc_page.js)
// Runs the script of build/nc_share/"Duel Masters 3 English Patcher (New Cards).html" (make_share.py) in Node, as
// tools/test_patcher_page.js does for the release page, and compares the results byte for byte with the build:
// "Add the new cards" is ticked when the page opens (as the page says it: id="nc" checked).
//   Rev 1 (+ Rev 0 if present) + Duel Masters 2 + new cards        -> build/nc/DM3_NC.gba
//   build/DM3_EN.gba (complete ROM) + new cards                     -> build/nc/DM3_NC.gba
//   Rev 1 + Duel Masters 2 without the new cards                    -> build/DM3_EN.gba (the release result)
//   Rev 1 / Rev 0 / English ROM + new cards without Duel Masters 2  -> build/nc/DM3_NCF.gba (placeholder old cards)
//   DM3_NC.gba in box 1 without pictures                            -> button off, and the message fits the boxes
//   file names: which ones find their card
// With PIXELS.json ({id: {face: [80*67*3], small: [26*16*3]}}, the pictures already cut and scaled, since Node has no
// canvas) the pictures are put on the cards and the ROM is written to OUT.gba for a look (render_nc_faces.py).
const fs = require("fs"), path = require("path"), vm = require("vm"), zlib = require("zlib");
const B = path.dirname(__dirname), BUILD = path.join(B, "build");
const page = fs.readFileSync(path.join(BUILD, "nc_share", "Duel Masters 3 English Patcher (New Cards).html"), "utf8");
const script = page.slice(page.indexOf("<script>") + 8, page.lastIndexOf("</script>"));
const crc = b => (zlib.crc32(b) >>> 0).toString(16).toUpperCase().padStart(8, "0");
const roms = {};
for (const f of fs.readdirSync(B)) {
  if (!f.toLowerCase().endsWith(".gba")) continue;
  const b = fs.readFileSync(path.join(B, f)), c = crc(b);
  if (c === "D2B9CFB6") roms.rev1 = b; else if (c === "D65E3E03") roms.rev0 = b; else if (f.startsWith("Duel Masters 2")) roms.dm2 = b;
}
const full = fs.readFileSync(path.join(BUILD, "DM3_EN.gba")), nc = fs.readFileSync(path.join(BUILD, "nc", "DM3_NC.gba"));
const ncf = fs.readFileSync(path.join(BUILD, "nc", "DM3_NCF.gba")), base = fs.readFileSync(path.join(BUILD, "DM3_EN_base.gba"));
function mk() {
  const els = {};
  const el = id => els[id] || (els[id] = { id, className: "", textContent: "", hidden: false, disabled: id === "go", value: 0, checked: id === "nc" && page.includes('<input type="checkbox" id="nc" checked>'), children: [],
                                           appendChild(c) { this.children.push(c); } });
  const st = { saved: null };
  const ctx = {
    document: { getElementById: el, createElement: () => ({ click() {}, set href(v) {}, className: "", textContent: "" }) },
    FileReader: class { readAsArrayBuffer(f) { this.result = f.buffer.slice(f.byteOffset, f.byteOffset + f.byteLength); setTimeout(() => this.onload(), 0); } },
    URL: { createObjectURL: blob => { st.saved = blob; return "blob:test"; }, revokeObjectURL: () => {} },
    atob, Blob, Response, DecompressionStream, setTimeout, Uint8Array, Uint32Array, Int32Array, Float64Array, Map, Set, Promise, Error, String, Math, console, Array, Infinity,
  };
  vm.createContext(ctx);
  vm.runInContext(script, ctx, { filename: "nc-page.js" });
  ctx.artPixels = async f => f.px;         // no canvas in Node: the test file carries its pixels
  const settle = async id => { for (let i = 0; i < 4000; i++) { await new Promise(r => setTimeout(r, 5)); if (els[id].textContent !== "" && els[id].textContent !== "Reading...") return; } };
  return {
    el, ctx,
    async pick(box, file) { el("s" + box).textContent = ""; el("f" + box).onchange({ target: { files: [file] } }); await settle("s" + box); },
    nc(on) { el("nc").checked = on; el("nc").onchange(); },
    pics(files) { el("f3").onchange({ target: { files } }); },
    async go() { st.saved = null; if (el("go").disabled) return null; await el("go").onclick(); return st.saved ? Buffer.from(await st.saved.arrayBuffer()) : null; },
    text() { return ["s1", "s2", "s3", "s4", "r3"].map(s => el(s).textContent).filter(Boolean).join(" | "); },
  };
}
let fails = 0;
function report(name, out, want, p, re, id = "s3") {      // re: what the line id must say
  const ok = (want ? !!out && Buffer.compare(out, want) === 0 : !out) && (!re || re.test(p.el(id).textContent));
  if (!ok) fails++;
  console.log((ok ? "PASS  " : "FAIL  ") + name + ": " + (out ? out.length + " bytes, CRC32 " + crc(out) : "nothing saved") + "\n      " + p.text());
}
(async () => {
  let p = mk(); await p.pick(1, roms.rev1); await p.pick(2, roms.dm2); report("Rev 1 + DM2, new cards as the page opens (ticked)", await p.go(), nc, p, /\+ the new cards\.$/);
  const pw = p.el("r3").children.some(c => /NEWCARDS/.test(c.textContent)); if (!pw) fails++; console.log((pw ? "PASS  " : "FAIL  ") + "the result names the password NEWCARDS");
  p = mk(); await p.pick(1, roms.rev1); report("Rev 1 alone, new cards as the page opens (placeholder old cards)", await p.go(), ncf, p);
  p = mk(); await p.pick(1, roms.rev1); await p.pick(2, roms.dm2); p.nc(true);
  report("Rev 1 + DM2 + new cards", await p.go(), nc, p);
  if (roms.rev0) { p = mk(); p.nc(true); await p.pick(1, roms.rev0); await p.pick(2, roms.dm2); report("Rev 0 + DM2 + new cards", await p.go(), nc, p); }
  p = mk(); await p.pick(1, full); p.nc(true); report("complete ROM + new cards", await p.go(), nc, p);
  p = mk(); await p.pick(1, full); p.nc(false); report("complete ROM, new cards not ticked", await p.go(), null, p);
  p = mk(); await p.pick(1, roms.rev1); await p.pick(2, roms.dm2); p.nc(false); report("Rev 1 + DM2, new cards not ticked (release result)", await p.go(), full, p, /WITHOUT the new cards/);
  p = mk(); await p.pick(1, roms.rev1); p.nc(true); report("Rev 1 + new cards without DM2 (placeholder old cards)", await p.go(), ncf, p);
  if (roms.rev0) { p = mk(); await p.pick(1, roms.rev0); p.nc(true); report("Rev 0 + new cards without DM2", await p.go(), ncf, p); }
  p = mk(); await p.pick(1, base); p.nc(true); report("English ROM + new cards without DM2", await p.go(), ncf, p);
  p = mk(); await p.pick(1, base); p.nc(false); report("English ROM alone, nothing ticked", await p.go(), null, p);
  p = mk(); await p.pick(1, roms.rev1); p.nc(false); report("Rev 1 alone, new cards not ticked (translation only)", await p.go(), base, p, /WITHOUT the new cards/);
  p = mk(); await p.pick(1, ncf); p.nc(true); report("ROM with placeholder old cards + new cards, no pictures", await p.go(), null, p, /has the new cards\. Pick pictures/);
  await p.pick(2, roms.dm2); report("... and DM2: too late for the original pictures", await p.go(), null, p, /made without Duel Masters 2/);
  p = mk(); await p.pick(1, nc); p.nc(true); report("ROM with new cards, no pictures", await p.go(), null, p, /has the new cards\. Pick pictures/);
  p.nc(false); report("ROM with new cards, not ticked", await p.go(), null, p, /Tick them in step 3 and pick pictures/);
  // file names
  p = mk(); const N = vm.runInContext("N", p.ctx), c0 = N.cards[0], c1 = N.cards.find(c => c[1].includes(",")) || N.cards[1];
  p.nc(false); p.pics([{ name: c0[1] + ".png", type: "image/png" }]);
  { const ok = p.el("nc").checked; if (!ok) fails++; console.log((ok ? "PASS  " : "FAIL  ") + "picking a picture ticks the new cards"); }
  const names = [[c0[1] + ".png", c0[0]], [c0[1].toUpperCase().replace(/ /g, "_") + ".JPG", c0[0]], [c0[1] + " (DM-09).webp", c0[0]],
                 [c1[1] + ".jpg", c1[0]], ["no such card.png", 0], [c0[0] + ".png", c0[0]]];
  for (const [n, want] of names) { const got = p.ctx.ncMatch({ name: n }); const ok = got === want; if (!ok) fails++; console.log((ok ? "PASS  " : "FAIL  ") + "name " + JSON.stringify(n) + " -> " + got); }
  if (process.argv[2]) {
    const px = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
    const files = Object.entries(px).map(([id, v]) => ({ name: N.cards.find(c => c[0] === +id)[1] + ".png", type: "image/png", px: { face: v.face, small: v.small } }));
    p = mk(); await p.pick(1, roms.rev1); await p.pick(2, roms.dm2); p.nc(true); p.pics(files);
    const t0 = Date.now(), out = await p.go();
    const ok = !!out && out.length === nc.length; if (!ok) fails++;
    console.log((ok ? "PASS  " : "FAIL  ") + files.length + " pictures in " + ((Date.now() - t0) / 1000).toFixed(1) + " s: " + p.text());
    if (out) fs.writeFileSync(process.argv[3], out);
    p = mk(); await p.pick(1, roms.rev1); p.nc(true); p.pics(files);
    const outf = await p.go(), okf = !!outf && outf.length === ncf.length && Buffer.compare(outf, ncf) !== 0; if (!okf) fails++;
    console.log((okf ? "PASS  " : "FAIL  ") + files.length + " pictures without DM2: " + p.text());
    if (outf) fs.writeFileSync(process.argv[3].replace(/\.gba$/, "") + "_nodm2.gba", outf);
  }
  console.log(fails ? fails + " FAILED" : "all passed"); process.exit(fails ? 1 : 0);
})();
