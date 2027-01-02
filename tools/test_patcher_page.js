// test_patcher_page.js [NAME [PAGE.html]]   (node tools/test_patcher_page.js; language of a page with several: PAGE_LANG=de)
// Runs the script of the patcher page in Node with the stand-in for the browser page of tools/page_stub.js and
// compares what the page saves byte for byte with the build:
//   build/NAME_base.gba     translation only          (nothing ticked)
//   build/nc/DM3_OF.gba     + the 300 old cards       ("old cards" ticked)        newcards/make_share.py
//   build/nc/DM3_NCF.gba    + the 236 new cards       ("new cards" ticked, which ticks the old ones)
// from the Japanese ROM (Rev 1, and Rev 0 if it lies in the project folder) and from the translated ROM. It also checks
// which files are refused (Duel Masters 2, a ROM of an older page, packed, unknown), that a finished ROM only takes
// pictures, where pictures change the ROM, that only the pictures of ticked cards are used and loaded from the
// internet (a stand-in for fetch), and the browser without DecompressionStream. Language-neutral: texts are compared
// with the page's own texts.
const fs = require("fs"), path = require("path"), stub = require("./page_stub.js"), crc = stub.crc;
const B = path.dirname(__dirname), BUILD = path.join(B, "build"), NAME = process.argv[2] || "DM3_EN";
const page = stub.open(process.argv[3] || path.join(BUILD, "nc_share", "Duel Masters 3 English Patcher.html")), mk = (o = {}) => page.page({ px: true, ...o });
const roms = {};
for (const f of fs.readdirSync(B)) {
  if (!f.toLowerCase().endsWith(".gba")) continue;
  const b = fs.readFileSync(path.join(B, f)), c = crc(b);
  if (c === "D2B9CFB6") roms.rev1 = b; else if (c === "D65E3E03") roms.rev0 = b; else if (f.startsWith("Duel Masters 2")) roms.dm2 = b;
}
const rd = f => fs.readFileSync(path.join(BUILD, f)), have = f => fs.existsSync(path.join(BUILD, f));
const base = rd(NAME + "_base.gba"), ncf = rd("nc/DM3_NCF.gba"), of = rd("nc/DM3_OF.gba"), legacy = have(NAME + ".gba") ? rd(NAME + ".gba") : null;
let fails = 0, n = 0;
const check = (name, ok, more = "") => { n++; if (!ok) fails++; console.log((ok ? "PASS  " : "FAIL  ") + name + (ok ? "" : more)); };
const same = (name, out, want, p, file) => check(name + ": " + (out ? "CRC32 " + crc(out) : "nothing saved"),
  (want ? !!out && Buffer.compare(out, want) === 0 : !out) && (!file || p.st.name === file), "\n      [" + p.st.name + "] " + p.text());
(async () => {
  const { rev1, rev0, dm2 } = roms; let p = mk();
  const T = p.js("T"), N = p.js("N"), A = p.js("A"), says = (p, id, t) => p.el(id).textContent.replace(/\s+/g, " ").includes(t.replace(/\s+/g, " "));
  check("page opens: nothing ticked, button off, the ROM step is due", !p.el("old").checked && !p.el("nc").checked && p.el("go").disabled && p.steps() === "due later later later", ": " + p.steps());
  check("no Duel Masters 2 step", !p.el("p2") && !p.el("f2"));
  check("the picture button is off until cards are ticked", p.el("net3").disabled);
  // from the Japanese ROM
  for (const [label, jp] of [["Rev 1", rev1], ["Rev 0", rev0]]) {
    if (!jp) { console.log("SKIP  " + label + ": no such ROM in the project folder"); continue; }
    p = mk(); await p.pick(1, jp); check(label + ": steps after the ROM", p.steps() === "done due later due" && !p.el("go").disabled, ": " + p.steps());
    p.old(true); check("... the picture step is due once cards are ticked", p.steps() === "done due due due", ": " + p.steps()); p.old(false);
    same(label + ", nothing ticked", await p.go(), base, p, T.file);
    p = mk(); await p.pick(1, jp); p.old(true); check(label + " + old cards: the plan names them", says(p, "s3", T.get_nc_old) && p.el("app").dataset.old === "on" && p.el("app").dataset.nc === "off");
    same(label + " + old cards", await p.go(), of, p, T.file_nc_old);
    p = mk(); await p.pick(1, jp); p.nc(true); check(label + " + new cards: the old cards are ticked and locked", p.el("old").checked && p.el("old").disabled && says(p, "s3", T.get_nc));
    same(label + " + new cards", await p.go(), ncf, p, T.file_nc);
    p.nc(false); check("... new cards unticked again: the old cards stay ticked and can be unticked", p.el("old").checked && !p.el("old").disabled);
    same("... then made again", await p.go(), of, p, T.file_nc_old);
    p.old(false); same("... both unticked", await p.go(), base, p, T.file);
  }
  // from the translated ROM
  p = mk(); await p.pick(1, base); check("translated ROM, nothing ticked: button off, the line says what to do", p.el("go").disabled && says(p, "s3", T.patched_nc));
  same("translated ROM, nothing ticked", await p.go(), null, p);
  p.old(true); same("translated ROM + old cards", await p.go(), of, p, T.file_nc_old);
  p.nc(true); same("translated ROM + new cards", await p.go(), ncf, p, T.file_nc);
  // finished ROMs: only pictures
  for (const [label, rom, text] of [["ROM with old and new cards", ncf, T.has_nc], ["ROM with old cards", of, T.has_nc_of]]) {
    p = mk(); await p.pick(1, rom); check(label + ": accepted, button off without pictures", p.el("go").disabled && says(p, "s3", text) && says(p, "s1", T["ok_" + (rom === ncf ? "ncf" : "of")].split("\n")[0]), ": " + p.text());
    same(label + ", no pictures", await p.go(), null, p);
  }
  // refused files
  const refused = async (label, file, text) => { p = mk(); await p.pick(1, file); check(label + ": refused", !p.js("rom3") && p.el("go").disabled && says(p, "s1", text.split("\n")[0]), ": " + p.text()); };
  if (legacy && crc(legacy) === A.full_crc) await refused("ROM of an older page (with Duel Masters 2 pictures)", legacy, T.old_page); else console.log("SKIP  ROM of an older page: build/" + NAME + ".gba is not it");
  if (dm2) await refused("Duel Masters 2", dm2, T.is_dm2); else console.log("SKIP  Duel Masters 2: no such ROM in the project folder");
  await refused("a .zip file", Buffer.concat([Buffer.from([0x50, 0x4B, 3, 4]), Buffer.alloc(64)]), T.zip);
  await refused("an unknown file", Buffer.alloc(4096, 7), T.unknown3);
  { const b = Buffer.from(rev1); b[0x1000] ^= 1; await refused("a changed Duel Masters 3 ROM", b, T.changed3); }
  await refused("a file that cannot be read", Object.assign(Buffer.from(rev1), { unreadable: true }), T.unreadable.split("{0}")[0]);
  p = mk(); await p.pick(1, Buffer.alloc(4096, 7)); await p.pick(1, rev1); same("a good ROM after a refused one", await p.go(), base, p, T.file);
  p = mk(); await p.pick(1, rev1); p.old(true); await p.pick(1, Buffer.alloc(4096, 7)); check("a refused file empties the box", p.el("go").disabled && !p.js("rom3"));
  p = mk(); await p.drop(Buffer.alloc(64, 1), rev1); p.old(true); same("several files dropped: the ROM is found", await p.go(), of, p, T.file_nc_old);
  // pictures: file name = card name; old cards have ids below 697
  const o0 = N.old[0], o1 = N.old.find(c => c !== o0 && c[1].includes(",")) || N.old[1], c0 = N.cards[0];
  const px = { face: new Array(80 * 67 * 3).fill(90), small: new Array(26 * 16 * 3).fill(90) }, pic = (c, ext = ".png") => ({ name: c[1] + ext, type: "image/png", px });
  p = mk(); p.pics([pic(o0)]); check("a picture of an old card ticks the old cards only", p.el("old").checked && !p.el("nc").checked && p.js("pics.size") === 1);
  p.pics([pic(c0, ".jpg")]); check("a picture of a new card ticks the new cards; pictures add up", p.el("nc").checked && p.js("pics.size") === 2);
  p.pics([{ name: "holiday.png", type: "image/png", px }]); check("a picture that is no card's name is left out and named", p.js("pics.size") === 2 && says(p, "s4", "holiday.png"));
  p.el("x3").onclick(); check("Remove pictures", p.js("pics.size") === 0 && p.el("s4").textContent === "" && p.el("x3").hidden);
  // where pictures change the ROM: the free area, and the card's entries in three tables
  const changes = (out, want, ids) => {
    if (!out || out.length !== want.length) return "no ROM";
    const ok = new Set();
    for (const id of ids) { for (let k = 0; k < 8; k++) ok.add(N.pairs + 8 * (id - 1) + k); for (let k = 0; k < 4; k++) { ok.add(N.small + 4 * id + k); ok.add(N.thumb + 4 * (id - 1) + k); } }
    let inFree = 0;
    for (let i = 0; i < out.length; i++) if (out[i] !== want[i]) { if (i >= N.free[0]) inFree++; else if (!ok.has(i)) return "byte " + i.toString(16) + " changed"; }
    return inFree ? "" : "no picture data";
  };
  const withPics = async (label, rom, ticks, files, want, ids) => {
    p = mk(); await p.pick(1, rom); p.pics(files); ticks(p);
    const out = await p.go(), why = changes(out, want, ids);
    check(label + ": only the pictures' places differ from the build", !why, ": " + why + " | " + p.text());
    check("... the check line names the ROM before the pictures", says(p, "sum", crc(want)), ": " + p.el("sum").textContent);
    return out;
  };
  await withPics("Rev 1 + pictures of an old and a new card", rev1, () => {}, [pic(o0), pic(c0)], ncf, [o0[0], c0[0]]);
  await withPics("Rev 1 + pictures of two old cards", rev1, () => {}, [pic(o0), pic(o1)], of, [o0[0], o1[0]]);
  await withPics("... a new card's picture is not used when the new cards are unticked", rev1, q => q.nc(false), [pic(o0), pic(c0)], of, [o0[0]]);
  p = mk(); await p.pick(1, rev1); p.pics([pic(o0)]); p.old(false); same("a picture alone adds no cards (old cards unticked again)", await p.go(), base, p, T.file);
  await withPics("ROM with old and new cards + pictures", ncf, () => {}, [pic(o0), pic(c0)], ncf, [o0[0], c0[0]]);
  await withPics("ROM with old cards + a picture", of, () => {}, [pic(o1)], of, [o1[0]]);
  p = mk(); await p.pick(1, of); p.pics([pic(c0)]); check("ROM with old cards + a new card's picture: nothing to do", p.el("go").disabled);
  p = mk(); await p.pick(1, rev1); p.pics([{ name: o0[1] + ".png", type: "image/png" }, pic(o1)]);
  { const out = await p.go(); check("a picture that cannot be read is named, the other is used", !changes(out, of, [o1[0]]) && says(p, "r3", o0[1] + ".png"), ": " + p.text()); }
  // pictures from the internet
  { const calls = [], net = () => mk({ fetch: async (url, opt) => { calls.push([url, opt]); return { ok: true, blob: async () => Object.assign(new Blob(["x"], { type: "image/webp" }), url.startsWith(N.net.packs.base) ? { pack: packArt(url.length + Number(url.slice(-6, -5))) } : { px }) }; } });
    const packArt = k => ({ big: Uint8Array.from({ length: 40 * 88 * 3 }, (_, i) => (i * 7 + k * 31) & 255), icon: Uint8Array.from({ length: 32 * 72 * 3 }, (_, i) => (i * 5 + k * 17) & 255) });
    // the places of the pack pictures, and the same ROM without them
    const K = N.packs, unpack = (out, want) => { const o = Buffer.from(out); for (const [a, b] of [[K.art, K.art_end], [K.pk_art + 40, K.pk_art + 80], [K.set4 + 12 * K.frame, K.set4 + 12 * (K.frame + 5 + K.new)], [K.pk_art + 80, K.pk_art + 80 + 8 * K.new], [K.row3, K.row3 + 2 * 28 * 9], [K.grey3, K.grey3 + 4], [K.strip_pal, K.strip_pal + 32 * (5 + K.new)], [K.strip_hide, K.strip_hide + 2], [K.grey_art, K.grey_art + 4], [K.row2, K.row2 + 2 * 28 * 9]]) want.copy(o, a, a, b); return o; };
    const packsIn = (out, all) => out.readUInt16LE(K.strip_hide) === 1 && out.readUInt32LE(K.grey_art) > 0x08000000 && [0, 1, 2, 3, 4, 5, 6, 7].every(n => { const a = out.readUInt32LE(K.pk_art + 8 * (5 + n)) - 0x08000000; return n > 4 && !all ? a >= K.art_end : a >= K.art && a < K.art_end && p.js("lzDecode")(out, a).length === 5120; });
    const press = async q => { await q.el("net3").onclick(); }, nOld = N.net.cards.filter(c => c[0] < 697).length, nNew = N.net.cards.length - nOld;
    p = net(); await p.pick(1, rev1); check("nothing is loaded before the button is pressed", calls.length === 0);
    p.old(true); await press(p);
    check("old cards ticked: only their pictures are loaded (" + nOld + ")", calls.length === nOld + 5 && p.js("pics.size") === nOld && p.js("packs.size") === 5 && says(p, "s4", T.nc_net_packs) && !p.el("nc").checked, ": " + calls.length);
    check("... from the list's host, without cookies or referrer", calls.every(([u, o]) => (u.startsWith(N.net.base) || u.startsWith(N.net.packs.base)) && o.credentials === "omit" && o.referrerPolicy === "no-referrer"));
    calls.length = 0; p.nc(true); await press(p);
    check("new cards ticked too: a second press loads only theirs (" + nNew + ")", calls.length === nNew + K.new && p.js("packs.size") === 5 + K.new && p.js("pics.size") === nOld + nNew, ": " + calls.length);
    p.nc(false); const out = await p.go();
    check("... unticked again: the ROM gets the old cards' pictures only", !changes(unpack(out, of), of, N.net.cards.filter(c => c[0] < 697).map(c => c[0])) && says(p, "r3", String(nOld)), ": " + p.text());
    check("... and the five old booster packs", packsIn(out) && says(p, "r3", T.nc_net_packs));
    p.el("x3").onclick(); same("... Remove pictures takes them all out", await p.go(), of, p, T.file_nc_old);
    p = net(); await p.pick(1, ncf); await press(p); check("ROM with old and new cards: the packs get their pictures too", (o => o && packsIn(o, true) && !changes(unpack(o, ncf), ncf, N.net.cards.map(c => c[0])))(await p.go()));
    p = net(); await p.pick(1, rev1); p.pics([pic(o0)]); calls.length = 0; await press(p);
    check("the player's own picture is kept", calls.length === nOld + 4 && p.js("pics.get(" + o0[0] + ").name") === o0[1] + ".png");
    p = mk({ fetch: async () => { throw new Error("offline"); } }); await p.pick(1, rev1); p.old(true); await press(p);
    check("no internet: said so, nothing added", p.js("pics.size") === 0 && says(p, "s4", T.nc_net_fail.split("\n")[0]) && !p.el("net3").disabled);
    p = mk(); check("a browser without fetch: the button is not shown", p.el("net").hidden && p.el("or3").hidden);
  }
  // an old browser
  p = mk({ old: true }); await p.pick(1, rev1); check("a browser without DecompressionStream: said so, button off", p.el("go").disabled && says(p, "s3", T.too_old.replace(/<[^>]+>/g, "")), ": " + p.text());
  console.log(fails ? fails + " of " + n + " checks FAILED" : "all " + n + " checks passed");
  process.exit(fails ? 1 : 0);
})();
