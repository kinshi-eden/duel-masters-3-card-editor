// test_patcher_page.js [NAME [PAGE.html]]     (node tools/test_patcher_page.js DM3_P2)
// Runs the script of the patcher page ("Duel Masters 3 English Patcher.html", made by make_patcher_html.py) in Node
// with a minimal stand-in for the browser page (page_stub.js), on the real files of the project folder, and compares every result
// byte for byte with the build (build/NAME_base.gba = English ROM, translation only; build/NAME.gba = with the old
// cards, old booster packs, ultimate decks and the pictures from Duel Masters 2, which the page adds only together
// with a Duel Masters 2 ROM):
//   Japanese ROM, Rev 1 or Rev 0                       -> NAME_base.gba
//   Rev 1 / Rev 0 / NAME_base.gba + Duel Masters 2     -> NAME.gba  (pictures + list thumbnails redone in JavaScript)
//   the same with the files picked in another order, replaced, or the button pressed twice
//   a file picked in the wrong step goes to the right one: Duel Masters 2 in box 1, Duel Masters 3 in box 2 while
//   box 1 is empty; both files chosen or dropped together, in any order
//   files that must be refused: a second Duel Masters 3 ROM in box 2, modified / trimmed / padded / empty files, a modified Duel Masters 2 ROM, the ROMs of another build, an already complete ROM
//   the messages: the last step says nothing any more when box 1 loses its ROM; a .zip, .7z or .rar file, a changed copy of Duel Masters 3 or
//   2 and Duel Masters 1 are named as what they are; a browser without DecompressionStream is told so at once
//   loose files (dropped, or several at once): save files are left out, a refused one never takes the place of a good
//   ROM, and every one gets an answer the player can see
//   the button follows the files that are in the boxes: a file replaced while a ROM is being made, two picks in one
//   box whose reads overlap (either order), a second click during a run, a file that cannot be read
//   the steps: which one is open, finished or still closed
// and checks the page's data: the name edits hold no byte of a Duel Masters 2 picture (every stored byte differs
// from DM2's pixel at its offset), and the thumbnail templates are blank where the art goes.
// Cases whose input file is not in the project folder (Rev 0, Duel Masters 2, another build) are skipped and named.
// NAME defaults to DM3_EN (page in build/share); other names use build/<name>_share like build.py. PAGE.html tests
// another page of the same build: the page with the new cards must do all of this too while they are not ticked.
// Exit code 0 = every case passed.
const fs = require("fs"), path = require("path"), stub = require("./page_stub.js"), crc = stub.crc;
const NAME = process.argv[2] || "DM3_EN";
const B = path.dirname(__dirname), BUILD = path.join(B, "build");
const share = path.join(BUILD, NAME === "DM3_EN" ? "share" : NAME.toLowerCase().replace("dm3_", "") + "_share");
const page = stub.open(process.argv[3] || path.join(share, "Duel Masters 3 " + (NAME === "DM3_IT" ? "Italian" : "English") + " Patcher.html"));
const mk = old => page.page({ old }), NC = page.html.includes('id="nc"');
// the messages are compared with the page's own texts, so that this also tests the Italian page: line1(key) = the first
// line of a text, is(p, id, key) = the element says this
const T = mk().js("T"), line1 = k => T[k].split("\n")[0], is = (p, id, k) => p.el(id).textContent.startsWith(line1(k));
const named = (b, name) => Object.assign(Buffer.from(b), { name });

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
// steps: [box, file, ...] in the order they are picked
async function run(name, steps, want, extra) {
  const p = mk();
  for (const [box, ...files] of steps) await p.pick(box, ...files);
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
  const says = (box, k) => p => is(p, "s" + box, k) && p.el("s" + box).className === "st bad";
  await run("modified Rev 1 ROM", [[1, bad]], null, says(1, "changed3"));
  await run("modified Rev 1 ROM in box 2", [[2, bad]], null, says(2, "is_dm3"));
  await run("empty file", [[1, Buffer.alloc(0)]], null, says(1, "unknown3"));
  await run("Rev 1 ROM, last byte missing", [[1, rev1.subarray(0, rev1.length - 1)]], null, p => says(1, "unknown3")(p) && /CRC32 [0-9A-F]{8}, 8.388.607 byte.*\n.*CRC32 D2B9CFB6 \(Rev 1\).*D65E3E03/.test(p.el("s1").textContent));
  const zip = Buffer.concat([Buffer.from("PK\x03\x04"), rev1.subarray(4)]);
  await run(".zip file in box 1", [[1, zip]], null, says(1, "zip"));
  await run("Rev 1 + .zip file in box 2 (box 2 refused, English ROM)", [[1, rev1], [2, zip]], main, says(2, "zip"));
  for (const [sign, head] of [[".7z", "7z\xBC\xAF"], [".rar", "Rar!"]])
    await run(sign + " file in box 1", [[1, Buffer.concat([Buffer.from(head, "latin1"), rev1.subarray(4)])]], null, p => says(1, "packed")(p) && p.el("c1a").textContent === sign);
  const dm1 = Buffer.from(rev1); dm1.write("AA9J", 0xAC, "latin1");      // a stand-in: only the game code of the header counts
  await run("Duel Masters 1", [[1, dm1]], null, says(1, "is_dm1"));
  { const p = mk(true), once = is(p, "s3", "too_old"); await p.pick(1, rev1);
    report("browser without DecompressionStream: message at once, button off", await p.go(), null, p, () => once && is(p, "s3", "too_old") && p.el("go").disabled && p.run() === "old"); }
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
    const moved = p => is(p, "s1", "moved2") && is(p, "s2", "ok_dm2");
    await run("Duel Masters 2 in box 1: kept for step 2", [[1, dm2]], null, p => moved(p) && p.steps().startsWith("due done later"));
    await run("Duel Masters 2 in box 1, then Rev 1 in box 1 -> " + F, [[1, dm2], [1, rev1]], full);
    await run("Rev 1, then Duel Masters 2 in box 1: box 1 keeps Rev 1 -> " + F, [[1, rev1], [1, dm2]], full, p => /Rev 1/.test(p.el("s1").textContent));
    await run("Rev 1 in box 2 while box 1 is empty: goes to box 1", [[2, rev1]], main, p => p.el("s2").textContent === "" && p.steps().startsWith("done due"));
    await run("both files chosen together -> " + F, [[1, rev1, dm2]], full);
    await run("both files chosen together, Duel Masters 2 first -> " + F, [[1, dm2, rev1]], full);
    { let d = mk(); await d.drop(dm2, rev1); report("both files dropped on the page -> " + F, await d.go(), full, d);
      d = mk(); await d.drop(rev1); await d.drop(dm2); report("the files dropped one after the other -> " + F, await d.go(), full, d);
      d = mk(); await d.reload([rev1], [dm2]); report("page reloaded with both files still chosen -> " + F, await d.go(), full, d); }
    const bad2 = Buffer.from(dm2); bad2[0x300000] ^= 1;
    // loose files: other files next to the ROMs, and drops when step 2 is already finished
    { const sav = named(Buffer.alloc(65536, 7), "Duel Masters 3.sav"), other = named(Buffer.alloc(0x800000, 5), "Other game.gba"), left = p => p.el("r3").className === "st bad" && p.el("r3").textContent.startsWith(line1("kept").replace("{0}", "Other game.gba")) && p.el("r3").textContent.includes(line1("unknown3"));
      await run("the whole ROM folder chosen (save file between the ROMs) -> " + F, [[1, rev1, dm2, sav]], full);
      await run("... with six other files in front -> " + F, [[1, sav, sav, sav, sav, sav, sav, dm2, rev1]], full);
      let d = mk(); await d.drop(rev1, dm2); await d.drop(other); const kept = left(d); report("both ROMs there, another game dropped: left out, says so -> " + F, await d.go(), full, d, () => kept);
      await d.drop(sav); report("a save file dropped after the run: both ROMs stay -> " + F, await d.go(), full, d);
      d = mk(); await d.pick(1, rev1); d.el("skip").onclick(); await d.drop(bad2); const open = d.steps().startsWith("done due") && says(2, "changed2")(d); report("a changed Duel Masters 2 dropped after the skip: step 2 opens and says so", await d.go(), main, d, () => open);
      d = mk(); await d.pick(1, full); await d.drop(rev1); const turned = /Rev 1/.test(d.el("s1").textContent) && d.steps().startsWith("done due"); await d.drop(dm2); report("complete ROM, then the Japanese ROM and Duel Masters 2 dropped -> " + F, await d.go(), full, d, () => turned);
      d = mk(); await d.pick(1, full); await d.drop(rev1, dm2); report("... both dropped together -> " + F, await d.go(), full, d);
      d = mk(); await d.pick(1, full); await d.drop(dm2); report("complete ROM, Duel Masters 2 dropped: says that it is not needed", await d.go(), null, d, () => d.el("r3").textContent === T.old_in);
      d = mk(); await d.pick(1, main); d.el("skip").onclick(); await d.drop(rev1); report("English ROM, step 2 skipped, the Japanese ROM dropped: goes to step 1", await d.go(), main, d, () => /Rev 1/.test(d.el("s1").textContent) && d.el("s2").textContent === "");
      d = mk(); await d.pick(1, rev1, dm2); d.el("f1").files = [rev1, dm2]; d.el("f1").value = "x"; d.remove(2); report("Duel Masters 2 removed after both were chosen in step 1: the browser cannot bring it back", await d.go(), main, d, () => d.el("f1").value === "");
      d = mk(); d.el("f1").value = "x"; d.el("f1").onclick({ target: d.el("f1") }); report("the file field is emptied when it is opened (the same file can be chosen again)", null, null, d, () => d.el("f1").value === ""); }
    // the finished ROM is checked before it is saved
    { const d = mk(); await d.pick(1, rev1); await d.pick(2, dm2); d.js('A.full_crc = "00000000"'); report("a wrong result is not saved, and the step says so", await d.go(), null, d, () => d.run() === "fail" && is(d, "r3", "failed") && !d.el("go").disabled); }
    await run("Duel Masters 2 in both boxes", [[1, dm2], [2, dm2]], null);
    if (otherMain) await run(OTHER + "_base.gba (another build) + Duel Masters 2", [[1, otherMain], [2, dm2]], null);
    if (otherFull) await run(OTHER + ".gba (another build) + Duel Masters 2", [[1, otherFull], [2, dm2]], null);
    await run("Rev 1 + modified Duel Masters 2 (box 2 refused, English ROM)", [[1, rev1], [2, bad2]], main, says(2, "changed2"));
    await run("modified Duel Masters 2 in box 1", [[1, bad2]], null, says(1, "changed2_in1"));
    await run(M + " + modified Duel Masters 2", [[1, main], [2, bad2]], null);
    await run("Duel Masters 2, then replaced by a modified one (English ROM)", [[1, rev1], [2, dm2], [2, bad2]], main);
    // box 1 loses its ROM: nothing to save and no "You get" left in the last step
    await run("Rev 1, then replaced by an unknown file (no stale text in the last step)", [[1, rev1], [1, Buffer.from("not a ROM")]], null,
              p => p.el("s3").textContent === "" && p.el("go").disabled && p.steps().startsWith("due later"));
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
           () => r.el("go").disabled && r.el("s3").textContent === "" && r.el("r3").textContent.includes(T.at_start) && is(r, "s1", "unknown3"));
    report("... and the button afterwards (box 1 holds no usable ROM)", await r.go(), null, r, () => r.el("go").disabled);
    r = mk(); await r.pick(1, rev1); await r.pick(2, dm2);
    job = r.go(); await sleep(30); r.pickNoWait(2, unknown);
    report("box 2 replaced by an unknown file during the run: the run's own result", await job, full, r, () => !r.el("go").disabled && r.el("s3").textContent === T.get);
    report("... and the button afterwards (English ROM without the pictures)", await r.go(), main, r);
    // a second click while a ROM is being made does nothing (one ROM is saved, by the first click)
    r = mk(); await r.pick(1, rev1);
    job = r.go(); const during = r.el("go").disabled; const second = r.el("go").onclick(); const first = await job; await second;
    report("second click during a run is ignored", first, main, r, () => during && !r.el("go").disabled);
    // two picks in one box whose reads overlap: the later pick counts, whichever read answers first
    const slow = b => { const c = Buffer.from(b); c.delay = 200; return c; };
    r = mk(); r.pickNoWait(1, slow(rev1)); r.pickNoWait(1, unknown); await sleep(600);
    report("box 1: Rev 1 (slow read), then an unknown file (fast read)", await r.go(), null, r, () => r.el("go").disabled && is(r, "s1", "unknown3"));
    r = mk(); r.pickNoWait(1, slow(unknown)); r.pickNoWait(1, rev1); await sleep(600);
    report("box 1: an unknown file (slow read), then Rev 1 (fast read)", await r.go(), main, r, () => /Rev 1/.test(r.el("s1").textContent));
    r = mk(); await r.pick(1, main); r.pickNoWait(2, slow(dm2)); r.pickNoWait(2, unknown); await sleep(600);
    report("box 2: Duel Masters 2 (slow read), then an unknown file (fast read)", await r.go(), null, r, () => r.el("go").disabled);
    // the button is off while a box is being read, and a file that cannot be read leaves a message, not "Reading..."
    r = mk(); await r.pick(1, rev1); r.pickNoWait(1, slow(rev1)); const off = r.el("go").disabled; await sleep(600);
    report("box 1 picked again: button off while it is read, on afterwards", await r.go(), main, r, () => off);
    r = mk(); await r.pick(1, rev1); const broken = Buffer.from(rev1); broken.unreadable = true; await r.pick(1, broken);
    report("box 1: a file that cannot be read", await r.go(), null, r, () => r.el("go").disabled && is(r, "s1", "unreadable") && r.el("s3").textContent === "");
    // the result line belongs to the files it was made from: another pick afterwards clears it
    r = mk(); await r.pick(1, rev1); const made = await r.go(); const had = r.el("r3").textContent.startsWith(line1("saved") + "\n“" + T.file + "”, 16 MB") && r.st.name === T.file && r.el("sum").textContent.includes(crc(main)) && r.run() === "done"; await r.pick(2, dm2);
    report("result line: shown after the run, cleared by the next pick", made, main, r, () => had && r.el("r3").textContent === "" && r.el("s3").textContent === T.get_dm2 && r.run() === "idle");
    // box 2 emptied (Remove button, or a change event without a file): back to the translation only
    r = mk(); await r.pick(1, rev1); await r.pick(2, dm2); const shown = !r.el("x2").hidden; r.remove(2);
    report("box 2 removed with its button: translation only", await r.go(), main, r,
           () => shown && r.el("x2").hidden && r.el("s2").textContent === "" && r.el("s3").textContent === T.get);
    r = mk(); await r.pick(1, rev1); await r.pick(2, dm2); r.empty(2);
    report("box 2 emptied by a change event without a file: translation only", await r.go(), main, r, () => r.el("x2").hidden);
    r = mk(); await r.pick(1, rev1); r.pickNoWait(2, Object.assign(Buffer.from(dm2), { delay: 300 })); r.remove(2);
    await new Promise(ok => setTimeout(ok, 500));
    report("box 2 removed while its file is still read: the read is dropped", await r.go(), main, r, () => r.el("s2").textContent === "");
    // box 2 still being read: the button waits for it (before, a click then made the translation-only ROM)
    r = mk(); await r.pick(1, rev1); r.pickNoWait(2, slow(dm2)); const wait2 = r.el("go").disabled && r.el("s3").textContent === T.wait;
    const early = await r.go(); await r.el("go").onclick(); await sleep(600);
    report("box 2 still being read: button off, then the full ROM", await r.go(), full, r, () => wait2 && early === null && is(r, "s2", "ok_dm2"));
    r = mk(); await r.pick(1, rev1); r.pickNoWait(2, slow(dm2)); r.remove(2);
    report("box 2 removed while it is read: button on again at once", await r.go(), main, r, () => r.el("s3").textContent === T.get);

    // the steps: one after the other, "continue without it", and back
    const tail = (a, b) => NC ? a : b, seen = [];
    r = mk(); const step = want => seen.push(r.steps() + " " + r.run() + (r.steps() + " " + r.run() === want ? "" : " (expected " + want + ")"));
    step("due later " + tail("later later", "later") + " idle"); await r.pick(1, rev1); step("done due " + tail("later later", "later") + " idle");
    r.el("skip").onclick(); step("done done " + tail("due due", "due") + " idle"); r.el("again2").onclick(); step("done due " + tail("later later", "later") + " idle");
    r.el("skip").onclick(); const made2 = await r.go(); step("done done " + tail("done due", "due") + " done"); await r.pick(1, main);
    step("done done " + tail("due due", "due") + " idle"); await r.pick(1, full); step("done done " + tail("due due idle", "due none"));
    report("the steps open and close in order", made2, main, r, () => !seen.some(s => s.includes("expected")));
    if (seen.some(s => s.includes("expected"))) console.log("      " + seen.join("\n      "));

    // the page's data: no byte of a Duel Masters 2 picture
    const q = mk(), A = q.js("A"), lzDecode = q.js("lzDecode");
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
