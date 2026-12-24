// test_patcher_page.js [NAME]     (node tools/test_patcher_page.js DM3_P2)
// Runs the script of the patcher page ("Duel Masters 3 English Patcher.html", made by make_patcher_html.py) in Node
// with a minimal stand-in for the browser page, on the real files of the project folder, and compares every result
// byte for byte with the build (build/NAME_base.gba = English ROM, translation only; build/NAME.gba = with the old
// cards, old booster packs, ultimate decks and the pictures from Duel Masters 2, which the page adds only together
// with a Duel Masters 2 ROM):
//   Japanese ROM, Rev 1 or Rev 0                       -> NAME_base.gba
//   Rev 1 / Rev 0 / NAME_base.gba + Duel Masters 2     -> NAME.gba  (pictures + list thumbnails redone in JavaScript)
//   the same with the files picked in another order, replaced, or the button pressed twice
//   files that must be refused: Duel Masters 2 in box 1, a Duel Masters 3 ROM in box 2, modified / trimmed /
//   padded / empty files, a modified Duel Masters 2 ROM, the ROMs of another build, an already complete ROM
//   the messages: no "Ready" text is left when box 1 loses its ROM; a .zip file, a changed copy of Duel Masters 3 or
//   2 and Duel Masters 1 are named as what they are; a browser without DecompressionStream is told so at once
//   the button follows the files that are in the boxes: a file replaced while a ROM is being made, two picks in one
//   box whose reads overlap (either order), a second click during a run, a file that cannot be read
// and checks the page's data: the name edits hold no byte of a Duel Masters 2 picture (every stored byte differs
// from DM2's pixel at its offset), and the thumbnail templates are blank where the art goes.
// Cases whose input file is not in the project folder (Rev 0, Duel Masters 2, another build) are skipped and named.
// NAME defaults to DM3_EN (page in build/share); other names use build/<name>_share like build.py.
// Exit code 0 = every case passed.
const fs = require("fs"), path = require("path"), vm = require("vm"), zlib = require("zlib");
const NAME = process.argv[2] || "DM3_EN";
const B = path.dirname(__dirname), BUILD = path.join(B, "build");
const share = path.join(BUILD, NAME === "DM3_EN" ? "share" : NAME.toLowerCase().replace("dm3_", "") + "_share");
const page = fs.readFileSync(path.join(share, "Duel Masters 3 English Patcher.html"), "utf8");
const script = page.slice(page.indexOf("<script>") + 8, page.lastIndexOf("</script>"));

const crc = b => (zlib.crc32(b) >>> 0).toString(16).toUpperCase().padStart(8, "0");
const roms = {};
for (const f of fs.readdirSync(B)) {
  if (!f.toLowerCase().endsWith(".gba")) continue;
  const b = fs.readFileSync(path.join(B, f)), c = crc(b);
  if (c === "D2B9CFB6") roms.rev1 = b; else if (c === "D65E3E03") roms.rev0 = b;
  else if (f.startsWith("Duel Masters 2")) roms.dm2 = b;
}
const full = fs.readFileSync(path.join(BUILD, NAME + ".gba")), main = fs.readFileSync(path.join(BUILD, NAME + "_base.gba"));
if (!roms.rev1) { console.log("no Japanese Rev 1 ROM in " + B); process.exit(2); }
// the ROMs of another build (release <-> test build), if there is one: this page must not accept them
const OTHER = NAME === "DM3_EN" ? "DM3_P2" : "DM3_EN";
const opt = f => fs.existsSync(path.join(BUILD, f)) ? fs.readFileSync(path.join(BUILD, f)) : null;
let otherMain = opt(OTHER + "_base.gba"), otherFull = opt(OTHER + ".gba");
let otherWhy = otherMain ? "" : "no build/" + OTHER + "_base.gba";
if (otherMain && crc(otherMain) === crc(main)) { otherMain = null; otherWhy = "build/" + OTHER + "_base.gba is the same ROM as build/" + NAME + "_base.gba"; }
if (otherFull && (crc(otherFull) === crc(full) || crc(otherFull) === crc(main))) otherFull = null;

// one page instance: the elements the script touches, a FileReader, and a hook on the download
function mk(old) {               // old: a browser without DecompressionStream
  const els = {};
  const el = id => els[id] || (els[id] = { id, className: "", textContent: "", hidden: false, disabled: id === "go", value: 0, children: [],
                                           appendChild(c) { this.children.push(c); } });
  const st = { saved: null };
  const ctx = {
    document: { getElementById: el, createElement: () => ({ click() {}, set href(v) {}, className: "", textContent: "" }) },
    // a test file may carry .delay (ms until the read answers) and .unreadable (the read fails)
    FileReader: class { readAsArrayBuffer(f) {
      if (f.unreadable) { this.error = new Error("stub: not readable"); setTimeout(() => this.onerror(), f.delay || 0); return; }
      this.result = f.buffer.slice(f.byteOffset, f.byteOffset + f.byteLength); setTimeout(() => this.onload(), f.delay || 0); } },
    URL: { createObjectURL: blob => { st.saved = blob; return "blob:test"; }, revokeObjectURL: () => {} },
    atob, Blob, Response, DecompressionStream, setTimeout, Uint8Array, Uint32Array, Map, Promise, Error, String, Math, console,
  };
  if (old) delete ctx.DecompressionStream;
  vm.createContext(ctx);
  vm.runInContext(script, ctx, { filename: "patcher-page.js" });
  const settle = async id => { for (let i = 0; i < 4000; i++) { await new Promise(r => setTimeout(r, 5)); if (els[id].textContent !== "" && els[id].textContent !== "Reading...") return; } };
  return {
    el, ctx,
    async pick(box, file) { el("s" + box).textContent = ""; el("f" + box).onchange({ target: { files: [file] } }); await settle("s" + box); },
    pickNoWait(box, file) { el("f" + box).onchange({ target: { files: [file] } }); },
    remove(box) { if (box === 2) el("x2").onclick(); else el("f" + box).onchange({ target: { files: [] } }); },
    empty(box) { el("f" + box).onchange({ target: { files: [] } }); },
    async go() { st.saved = null; if (el("go").disabled) return null; await el("go").onclick(); return st.saved ? Buffer.from(await st.saved.arrayBuffer()) : null; },
    st, text() { return ["s1", "s2", "s3", "r3"].map(s => el(s).textContent).filter(Boolean).join(" | "); },
  };
}

let fails = 0, count = 0;
function report(name, out, want, p, extra) {
  // want: a Buffer = this exact file must be saved; null = nothing may be saved
  let ok = want ? !!out && Buffer.compare(out, want) === 0 : !out;
  if (ok && extra) ok = extra();
  count++; if (!ok) fails++;
  console.log((ok ? "PASS  " : "FAIL  ") + name + ": " + (out ? out.length + " bytes, CRC32 " + crc(out) : "nothing saved")
              + (want ? (ok ? " = build" : ", expected " + crc(want)) : (out ? ", expected a refusal" : "")) + "\n      " + p.text());
}
const skip = (what, why) => console.log("SKIP  " + what + ": " + why);
// steps: [box, file] in the order they are picked
async function run(name, steps, want, extra) {
  const p = mk();
  for (const [box, file] of steps) await p.pick(box, file);
  const out = await p.go();
  report(name, out, want, p, extra && (() => extra(p)));
  return p;
}

(async () => {
  const { rev1, rev0, dm2 } = roms;
  const M = NAME + "_base.gba", F = NAME + ".gba";
  await run("Rev 1 -> " + M, [[1, rev1]], main);
  if (rev0) await run("Rev 0 -> " + M, [[1, rev0]], main); else skip("Rev 0 cases", "no Rev 0 ROM in the project folder");
  await run(M + " alone (already English: nothing to do without Duel Masters 2)", [[1, main]], null);
  await run(F + " alone (already complete)", [[1, full]], null);
  const bad = Buffer.from(rev1); bad[0x1000] ^= 1;
  const says = (box, re) => p => re.test(p.el("s" + box).textContent) && p.el("s" + box).className === "st bad";
  await run("modified Rev 1 ROM", [[1, bad]], null, says(1, /^This is a changed copy of Duel Masters 3 /));
  await run("modified Rev 1 ROM in box 2", [[2, bad]], null, says(2, /^Unknown file .*Expected Duel Masters 2/));
  await run("empty file", [[1, Buffer.alloc(0)]], null, says(1, /^Unknown file/));
  await run("Rev 1 ROM, last byte missing", [[1, rev1.subarray(0, rev1.length - 1)]], null, says(1, /^Unknown file .*trimmed/));
  const zip = Buffer.concat([Buffer.from("PK\x03\x04"), rev1.subarray(4)]);
  await run(".zip file in box 1", [[1, zip]], null, says(1, /^This is a \.zip file/));
  await run("Rev 1 + .zip file in box 2 (box 2 refused, English ROM)", [[1, rev1], [2, zip]], main, says(2, /^This is a \.zip file/));
  const dm1 = Buffer.from(rev1); dm1.write("AA9J", 0xAC, "latin1");      // a stand-in: only the game code of the header counts
  await run("Duel Masters 1", [[1, dm1]], null, says(1, /^This is Duel Masters 1\./));
  { const p = mk(true), re = /^This browser is too old/, first = re.test(p.el("s3").textContent); await p.pick(1, rev1);
    report("browser without DecompressionStream: message at once, button off", await p.go(), null, p, () => first && re.test(p.el("s3").textContent) && p.el("go").disabled); }
  await run("Rev 1 ROM padded to 16 MB", [[1, Buffer.concat([rev1, Buffer.alloc(8388608, 0xff)])]], null);
  await run("Rev 1 + Rev 1 in box 2 (box 2 refused, English ROM)", [[1, rev1], [2, rev1]], main);
  await run("Rev 1 + " + F + " in box 2 (box 2 refused, English ROM)", [[1, rev1], [2, full]], main);
  if (otherMain) await run(OTHER + "_base.gba (another build) alone", [[1, otherMain]], null); else skip("ROMs of another build", otherWhy);
  if (dm2) {
    const t = Date.now();
    await run("Rev 1 + Duel Masters 2 -> " + F, [[1, rev1], [2, dm2]], full);
    console.log("      (" + ((Date.now() - t) / 1000).toFixed(1) + " s)");
    if (rev0) {
      await run("Rev 0 + Duel Masters 2 -> " + F, [[1, rev0], [2, dm2]], full);
      await run("Duel Masters 2 picked first, then Rev 0 -> " + F, [[2, dm2], [1, rev0]], full);
    }
    await run(M + " + Duel Masters 2 -> " + F, [[1, main], [2, dm2]], full);
    await run(F + " + Duel Masters 2 (already complete)", [[1, full], [2, dm2]], null);
    await run("Duel Masters 2 in box 1", [[1, dm2]], null);
    await run("Duel Masters 2 in both boxes", [[1, dm2], [2, dm2]], null);
    if (otherMain) await run(OTHER + "_base.gba (another build) + Duel Masters 2", [[1, otherMain], [2, dm2]], null);
    if (otherFull) await run(OTHER + ".gba (another build) + Duel Masters 2", [[1, otherFull], [2, dm2]], null);
    const bad2 = Buffer.from(dm2); bad2[0x300000] ^= 1;
    await run("Rev 1 + modified Duel Masters 2 (box 2 refused, English ROM)", [[1, rev1], [2, bad2]], main, says(2, /^This is a changed copy of Duel Masters 2 /));
    await run("modified Duel Masters 2 in box 1", [[1, bad2]], null, says(1, /^This is a changed copy of Duel Masters 2 /));
    await run(M + " + modified Duel Masters 2", [[1, main], [2, bad2]], null);
    await run("Duel Masters 2, then replaced by a modified one (English ROM)", [[1, rev1], [2, dm2], [2, bad2]], main);
    // box 1 loses its ROM: nothing to save and no "Ready" left in step 3
    await run("Rev 1, then replaced by Duel Masters 2 in box 1 (no stale text in step 3)", [[1, rev1], [1, dm2]], null,
              p => p.el("s3").textContent === "" && p.el("go").disabled);
    // the button twice: same result, and the files the user picked are not changed
    const keep = Buffer.from(main);
    const p = await run(M + " + Duel Masters 2, first click", [[1, main], [2, dm2]], full);
    report(M + " + Duel Masters 2, second click (inputs unchanged)", await p.go(), full, p, () => Buffer.compare(main, keep) === 0);
    // a file replaced while the ROM is being made: this run still saves the ROM of the files it started with, and
    // afterwards the button follows the boxes (box 1 unusable -> disabled, no "Ready"; the result line says so)
    const sleep = ms => new Promise(r => setTimeout(r, ms));
    const unknown = Buffer.from("not a ROM");
    let r = mk(); await r.pick(1, rev1); await r.pick(2, dm2);
    let job = r.go(); await sleep(30); r.pickNoWait(1, unknown);
    report("box 1 replaced by an unknown file during the run: the run's own result", await job, full, r,
           () => r.el("go").disabled && r.el("s3").textContent === "" && /chosen when you pressed/.test(r.el("r3").textContent) && /^Unknown file/.test(r.el("s1").textContent));
    report("... and the button afterwards (box 1 holds no usable ROM)", await r.go(), null, r, () => r.el("go").disabled);
    r = mk(); await r.pick(1, rev1); await r.pick(2, dm2);
    job = r.go(); await sleep(30); r.pickNoWait(2, unknown);
    report("box 2 replaced by an unknown file during the run: the run's own result", await job, full, r, () => !r.el("go").disabled && /translation only/.test(r.el("s3").textContent));
    report("... and the button afterwards (English ROM without the pictures)", await r.go(), main, r);
    // a second click while a ROM is being made does nothing (one ROM is saved, by the first click)
    r = mk(); await r.pick(1, rev1);
    job = r.go(); const during = r.el("go").disabled; const second = r.el("go").onclick(); const first = await job; await second;
    report("second click during a run is ignored", first, main, r, () => during && !r.el("go").disabled);
    // two picks in one box whose reads overlap: the later pick counts, whichever read answers first
    const slow = b => { const c = Buffer.from(b); c.delay = 200; return c; };
    r = mk(); r.pickNoWait(1, slow(rev1)); r.pickNoWait(1, unknown); await sleep(600);
    report("box 1: Rev 1 (slow read), then an unknown file (fast read)", await r.go(), null, r, () => r.el("go").disabled && /^Unknown file/.test(r.el("s1").textContent));
    r = mk(); r.pickNoWait(1, slow(unknown)); r.pickNoWait(1, rev1); await sleep(600);
    report("box 1: an unknown file (slow read), then Rev 1 (fast read)", await r.go(), main, r, () => /Rev 1/.test(r.el("s1").textContent));
    r = mk(); await r.pick(1, main); r.pickNoWait(2, slow(dm2)); r.pickNoWait(2, unknown); await sleep(600);
    report("box 2: Duel Masters 2 (slow read), then an unknown file (fast read)", await r.go(), null, r, () => r.el("go").disabled);
    // the button is off while a box is being read, and a file that cannot be read leaves a message, not "Reading..."
    r = mk(); await r.pick(1, rev1); r.pickNoWait(1, slow(rev1)); const off = r.el("go").disabled; await sleep(600);
    report("box 1 picked again: button off while it is read, on afterwards", await r.go(), main, r, () => off);
    r = mk(); await r.pick(1, rev1); const broken = Buffer.from(rev1); broken.unreadable = true; await r.pick(1, broken);
    report("box 1: a file that cannot be read", await r.go(), null, r, () => r.el("go").disabled && /could not be read/.test(r.el("s1").textContent) && r.el("s3").textContent === "");
    // the result line belongs to the files it was made from: another pick afterwards clears it
    r = mk(); await r.pick(1, rev1); const made = await r.go(); const had = /English ROM created/.test(r.el("r3").textContent); await r.pick(2, dm2);
    report("result line: shown after the run, cleared by the next pick", made, main, r, () => had && r.el("r3").textContent === "" && /Ready: English patch \+ old cards/.test(r.el("s3").textContent));
    // box 2 emptied (Remove button, or a change event without a file): back to the translation only
    r = mk(); await r.pick(1, rev1); await r.pick(2, dm2); const shown = !r.el("x2").hidden; r.remove(2);
    report("box 2 removed with its button: translation only", await r.go(), main, r,
           () => shown && r.el("x2").hidden && r.el("s2").textContent === "" && /translation only/.test(r.el("s3").textContent));
    r = mk(); await r.pick(1, rev1); await r.pick(2, dm2); r.empty(2);
    report("box 2 emptied by a change event without a file: translation only", await r.go(), main, r, () => r.el("x2").hidden);
    r = mk(); await r.pick(1, rev1); r.pickNoWait(2, Object.assign(Buffer.from(dm2), { delay: 300 })); r.remove(2);
    await new Promise(ok => setTimeout(ok, 500));
    report("box 2 removed while its file is still read: the read is dropped", await r.go(), main, r, () => r.el("s2").textContent === "");
    // box 2 still being read: the button waits for it (before, a click then made the translation-only ROM)
    r = mk(); await r.pick(1, rev1); r.pickNoWait(2, slow(dm2)); const wait2 = r.el("go").disabled && /^Wait until/.test(r.el("s3").textContent);
    const early = await r.go(); await r.el("go").onclick(); await sleep(600);
    report("box 2 still being read: button off, then the full ROM", await r.go(), full, r, () => wait2 && early === null && /Duel Masters 2 found/.test(r.el("s2").textContent));
    r = mk(); await r.pick(1, rev1); r.pickNoWait(2, slow(dm2)); r.remove(2);
    report("box 2 removed while it is read: button on again at once", await r.go(), main, r, () => /translation only/.test(r.el("s3").textContent));

    // the page's data: no byte of a Duel Masters 2 picture
    const q = mk(), A = vm.runInContext("A", q.ctx), lzDecode = vm.runInContext("lzDecode", q.ctx);
    const ed = Buffer.from(A.edits, "base64"), u32 = (b, o) => b.readUInt32LE(o);
    // name-bar colours: every colour code must occur in a picture of the ORIGINAL Duel Masters 3 ROM (bar templates
    // are rebuilt from those), so no colour in the data can come from Duel Masters 2
    const barColours = new Set();
    for (let id = 1; id <= 695; id++) {
      const pal = u32(rev1, 0x6AAA88 + 8 * (id - 1) + 4) - 0x08000000;
      for (let v = 0; v < 256; v++) barColours.add(rev1.readUInt16LE(pal + 2 * v) & 0x7FFF);
    }
    let i = 0, bytes = 0, same = 0, cards = 0, refs = 0;
    while (i < ed.length) {
      const id = ed.readUInt16LE(i), nr = ed.readUInt16LE(i + 2); i += 4; cards++;
      const pic = lzDecode(dm2, u32(dm2, A.dm2_table + 8 * (id - 1)) - 0x08000000);
      for (let r = 0; r < nr; r++) {
        const off = ed.readUInt16LE(i), len = ed[i + 2]; i += 3;
        for (let k = 0; k < len; k++, i += 2) {
          const code = ed.readUInt16LE(i);
          if (code & 0x8000) { refs++; if ((code & 0x4000) || (code & 0x3FFF) >= pic.length) same++; }   // a reference must be a valid offset
          else if (!barColours.has(code)) same++;                                                       // a colour must be one of the name-bar colours
        }
        bytes += len;
      }
    }
    const tt = Buffer.from(A.thumb_templates, "base64"), tc = Buffer.from(A.thumb_cards, "base64"); let art = 0;
    for (let k = 0; k < tc.length; k += 4) { const m = A.thumb_maps[tc[k + 3]]; for (let j = 0; j < m.length; j += 2) if (tt[tc[k + 2] * A.thumb_size + m[j]]) art++; }
    const ok = same === 0 && art === 0 && cards === A.cards; count++; if (!ok) fails++;
    console.log((ok ? "PASS  " : "FAIL  ") + "page data: " + cards + " cards, " + bytes + " changed pixels as codes (" + refs + " references into the player's own picture, the rest name-bar colours of Duel Masters 3), " + same + " invalid; "
                + art + " art pixels set in the thumbnail templates of " + tc.length / 4 + " cards");
  } else skip("old card pictures", "no Duel Masters 2 ROM in the project folder");
  console.log(fails ? fails + " of " + count + " case(s) FAILED" : "all " + count + " cases passed");
  process.exit(fails ? 1 : 0);
})();
