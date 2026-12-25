// test_nc_page.js [PIXELS.json OUT.gba]   (node newcards/test_nc_page.js)
// Runs the script of build/nc_share/"Duel Masters 3 English Patcher.html" (make_share.py) in Node with the stand-in for
// the browser page of tools/page_stub.js and compares the results byte for byte with the build. The box "Add the 236
// new cards" is not ticked when the page opens; without it the page must do what tools/test_patcher_page.js tests (run
// that with this page as its second argument).
//   Rev 1 (+ Rev 0 if present) + Duel Masters 2 + new cards        -> build/nc/DM3_NC.gba
//   build/DM3_EN.gba (complete ROM) + new cards                     -> build/nc/DM3_NC.gba
//   Rev 1 + Duel Masters 2 without the new cards                    -> build/DM3_EN.gba (the release result)
//   Rev 1 / Rev 0 / English ROM + new cards without Duel Masters 2  -> build/nc/DM3_NCF.gba (placeholder old cards)
//   DM3_NC.gba / DM3_NCF.gba in box 1 without pictures              -> button off, and the message fits the boxes
//   file names: which ones find their card; own pictures: which bytes change, unreadable ones, dropped ones
// With PIXELS.json ({id: {face: [80*67*3], small: [26*16*3]}}, the pictures already cut and scaled, since Node has no
// canvas) the pictures are put on the cards and the ROM is written to OUT.gba for a look (render_nc_faces.py).
const fs = require("fs"), path = require("path"), stub = require("../tools/page_stub.js"), crc = stub.crc;
const B = path.dirname(__dirname), BUILD = path.join(B, "build");
const page = stub.open(path.join(BUILD, "nc_share", "Duel Masters 3 English Patcher.html")), mk = () => page.page({ px: true });
const roms = {};
for (const f of fs.readdirSync(B)) {
  if (!f.toLowerCase().endsWith(".gba")) continue;
  const b = fs.readFileSync(path.join(B, f)), c = crc(b);
  if (c === "D2B9CFB6") roms.rev1 = b; else if (c === "D65E3E03") roms.rev0 = b; else if (f.startsWith("Duel Masters 2")) roms.dm2 = b;
}
const full = fs.readFileSync(path.join(BUILD, "DM3_EN.gba")), nc = fs.readFileSync(path.join(BUILD, "nc", "DM3_NC.gba"));
const ncf = fs.readFileSync(path.join(BUILD, "nc", "DM3_NCF.gba")), base = fs.readFileSync(path.join(BUILD, "DM3_EN_base.gba"));
let fails = 0;
function report(name, out, want, p, re, id = "s3") {      // re: what the line id must say
  const ok = (want ? !!out && Buffer.compare(out, want) === 0 : !out) && (!re || re.test(p.el(id).textContent));
  if (!ok) fails++;
  console.log((ok ? "PASS  " : "FAIL  ") + name + ": " + (out ? out.length + " bytes, CRC32 " + crc(out) : "nothing saved") + "\n      " + p.text());
}
const check = (name, ok, more = "") => { if (!ok) fails++; console.log((ok ? "PASS  " : "FAIL  ") + name + more); };
(async () => {
  const { rev1, rev0, dm2 } = roms, orig = /931 cards: the 236 new cards, all old cards with their pictures/, holder = /931 cards: the 236 new cards, all old cards \(300 of them with a “\?” as picture\)/;
  let p = mk(); check("the new cards are not ticked when the page opens", p.el("nc").checked === false && p.el("app").dataset.nc === "off");
  await p.pick(1, rev1); await p.pick(2, dm2); report("Rev 1 + DM2, new cards not ticked", await p.go(), full, p, /695 cards: all old cards with their pictures/);
  check("... the file name without (New Cards)", p.st.name === "Duel Masters 3 (English).gba", ": " + p.st.name);
  p = mk(); await p.pick(1, rev1); report("Rev 1 alone, new cards not ticked", await p.go(), base, p, /as it is, with its 395 cards/);
  p = mk(); await p.pick(1, rev1); await p.pick(2, dm2); p.nc(true); check("ticked: the last step names the new cards", orig.test(p.el("s3").textContent) && p.el("app").dataset.nc === "on");
  report("Rev 1 + DM2 + new cards", await p.go(), nc, p);
  check("... the file name with (New Cards)", p.st.name === "Duel Masters 3 (English) (New Cards).gba", ": " + p.st.name);
  check("the page names OLDCARDS too", /<li class="with-old">[^]*OLDCARDS/.test(page.html) && p.el("app").dataset.old === "on");
  check("the page names the password after the run, and only with the new cards", /<li class="with-nc">[^]*NEWCARDS/.test(page.html) && p.el("app").dataset.nc === "on");
  p = mk(); await p.pick(1, rev1); await p.pick(2, dm2); p.nc(true); p.nc(false); report("ticked and unticked again", await p.go(), full, p);
  if (rev0) { p = mk(); p.nc(true); await p.pick(1, rev0); await p.pick(2, dm2); report("Rev 0 + DM2 + new cards", await p.go(), nc, p); }
  p = mk(); await p.pick(1, full); p.nc(true); report("complete ROM + new cards", await p.go(), nc, p, null);
  p = mk(); await p.pick(1, full); await p.pick(2, dm2); p.nc(true); report("complete ROM + DM2 + new cards", await p.go(), nc, p);
  p = mk(); await p.pick(1, full); report("complete ROM, new cards not ticked", await p.go(), null, p, /except the new cards\. Tick them in step 3/);
  p = mk(); await p.pick(1, rev1); p.nc(true); check("ticked without DM2: placeholder pictures are named", holder.test(p.el("s3").textContent));
  report("Rev 1 + new cards without DM2 (placeholder old cards)", await p.go(), ncf, p);
  if (rev0) { p = mk(); await p.pick(1, rev0); p.nc(true); report("Rev 0 + new cards without DM2", await p.go(), ncf, p); }
  p = mk(); await p.pick(1, base); p.nc(true); report("English ROM + new cards without DM2", await p.go(), ncf, p);
  p = mk(); await p.pick(1, base); await p.pick(2, dm2); p.nc(true); report("English ROM + DM2 + new cards", await p.go(), nc, p);
  p = mk(); await p.pick(1, base); report("English ROM alone, nothing ticked", await p.go(), null, p, /already in English\. Tick the new cards in step 3, or add Duel Masters 2/);
  for (const tick of [false, true]) {
    p = mk(); await p.pick(1, ncf); p.nc(tick); report("ROM with placeholder old cards, no pictures, box " + (tick ? "ticked" : "not ticked"), await p.go(), null, p, /already has everything\. To put your own pictures/);
    await p.pick(2, dm2); report("... and DM2: too late for the original pictures", await p.go(), null, p, /300 of them with a “\?” as picture\. For the original pictures, start again/, "no2");
    p = mk(); await p.pick(1, nc); p.nc(tick); report("ROM with new cards, no pictures, box " + (tick ? "ticked" : "not ticked"), await p.go(), null, p, /already has everything\. To put your own pictures/);
  }
  // file names
  p = mk(); const N = p.js("N"), c0 = N.cards[0], c1 = N.cards.find(c => c[1].includes(",")) || N.cards[1];
  p.nc(false); p.pics([{ name: c0[1] + ".png", type: "image/png" }]);
  check("picking a picture ticks the new cards", p.el("nc").checked);
  p.pics([{ name: c1[1] + ".jpg", type: "image/jpeg" }]); check("pictures chosen one after the other add up", p.js("pics.size") === 2 && p.el("own").open);
  p.el("x3").onclick(); check("Remove pictures", p.js("pics.size") === 0 && p.el("s4").textContent === "" && p.el("x3").hidden);
  p = mk(); await p.pick(1, rev1); p.el("skip").onclick(); await p.drop({ name: "holiday.png", type: "image/png" });
  check("a dropped picture with another name: the reason is shown although the box is not ticked", !p.el("p3").classes.has("off") && p.el("own").open && !p.el("nc").checked && p.el("s4").className === "st bad" && !p.el("go").disabled);
  await p.drop({ name: "pics", type: "", folder: true, unreadable: true }); check("a dropped folder: the reason is shown, step 1 keeps its ROM", /^This is a folder/.test(p.el("s4").textContent) && p.steps() === "done done due due");
  p.pics([{ name: "holiday.png", type: "image/png" }]); check("a picture with another name is named", /^No picture found .*\n.*holiday\.png/.test(p.el("s4").textContent) && p.el("s4").className === "st bad");
  const names = [[c0[1] + ".png", c0[0]], [c0[1].toUpperCase().replace(/ /g, "_") + ".JPG", c0[0]], [c0[1] + " (DM-09).webp", c0[0]],
                 [c1[1] + ".jpg", c1[0]], ["no such card.png", 0], [c0[0] + ".png", c0[0]]];
  for (const [n, want] of names) { const got = p.ctx.ncMatch({ name: n }); check("name " + JSON.stringify(n), got === want, " -> " + got); }
  // own pictures (no canvas in Node: grey areas stand for the cut and scaled pictures): the four table entries of the card
  // point into the free space, nothing else in front of it changes; a picture that cannot be read is not counted
  const px = { face: new Array(80 * 67 * 3).fill(90), small: new Array(26 * 16 * 3).fill(90) }, word = (o, a) => o.readUInt32LE(a);
  p = mk(); await p.pick(1, nc); p.pics([{ name: c0[1] + ".png", type: "image/png", px }, { name: c1[1] + ".png", type: "image/png" }]);
  { const out = await p.go(); let words = 0; if (out) for (let a = 0; a < N.free[0]; a += 4) if (word(out, a) !== word(nc, a)) words++;
    const at = N.pairs + 8 * (c0[0] - 1); check("own picture on a ROM that has the new cards", !!out && words === 4 && [at, at + 4, N.small + 4 * c0[0], N.thumb + 4 * (c0[0] - 1)].every(a => word(out, a) >= N.free[0] + 0x08000000));
    check("... the picture that could not be read is named and not counted", /are on 1 of the new cards/.test(p.el("r3").textContent) && p.el("r3").textContent.includes(c1[1] + ".png") && p.js("pics.size") === 1 && /All 236 are added, 1 with/.test(p.el("said3").textContent)); }
  await p.drop({ name: c1[1] + ".png", type: "image/png", px }); check("a picture dropped after the run: step 3 opens again", p.js("pics.size") === 2 && p.steps() === "done done due due" && p.run() === "idle");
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
