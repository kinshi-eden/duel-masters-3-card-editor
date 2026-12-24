"""nc_page.py RELEASE.html NC_DATA.json OUT.html - the patcher page with the new cards (make_share.py).
Takes the release page of tools/make_patcher_html.py as it is and adds step 3, "the new cards": the patch
build/nc/DM3_NC.bps (applied to the complete ROM made with the Duel Masters 2 ROM) or, without that ROM,
build/nc/DM3_NCF.bps (applied to the ROM with the old cards but without their pictures: placeholder faces for them) and, optionally, the player's
own card pictures, put on the cards in the browser as build_new.py does it with its art (card face: the picture window
gets the picture, its colours from the palette entries the rest of the face does not use, k-means; multicoloured
faces: the whole face reduced to 111 colours; small duel picture: autocontrast, more colour, DM3's duel palette;
list thumbnail: the small picture in the card's thumbnail). The page holds no picture: only the patch (placeholder
pictures) and the numbers and tables of build/nc/DM3_NC.gba.json. Every replaced piece of the release page must
occur exactly once (else the release page changed and this script must be looked at)."""
import sys, json
src, data, out = sys.argv[1:4]
page = open(src, encoding="utf-8").read()
N = json.load(open(data))
def rep(a, b):
    global page
    assert page.count(a) == 1, "release page changed: %r found %d times" % (a[:60], page.count(a))
    page = page.replace(a, b)

rep("<title>Duel Masters 3 English Patcher</title>", "<title>Duel Masters 3 English Patcher + New Cards</title>")
rep("<h1>Duel Masters 3 English Patcher</h1>", "<h1>Duel Masters 3 English Patcher + New Cards</h1>")
rep("</style>", "details { margin-top:8px; font-size:13px; color:var(--mute); } details div { max-height:200px; overflow:auto; }\n</style>")
# the release page says that it does not have the new cards: this one has them
i = page.index('<p class="sub"><b>This page does not add the 236 new cards'); j = page.index("</p>\n", i) + 5
page = page[:i] + '<p class="sub"><b>This is the page with the %d new cards</b> (sets DM-09 to DM-12).</p>\n' % len(N["cards"]) + page[j:]
rep("every Free Duel rival. Without it you get the English translation of the game as it is. Skip this step if you\ndon't have the ROM.",
    "every Free Duel rival. Without it, and with the new cards ticked in step 3, the old cards get placeholder pictures.\nSkip this step if you don't have the ROM.")
rep('<div class="step"><h2>3. Create the English ROM</h2>', '''<div class="step"><h2>3. The new cards</h2>
<p>Adds %d newer cards (sets DM-09 to DM-12) with their English names and abilities. The cards come with placeholder
pictures. Without a Duel Masters 2 ROM in box 2 you still get the complete game: the old cards (sets 1-5) are then
added with placeholder pictures as well, together with the old booster packs and the ultimate decks. If you have pictures of the new cards yourself, pick them here, one
file per card, named after the card (for example "%s.png"): a whole card scan or just the artwork, JPG, PNG or
WebP. They are put on the cards here in your browser. On a phone pick them from Files / Downloads, not from the photo
gallery (it can hide the file names).</p>
<label><input type="checkbox" id="nc" checked> Add the new cards</label>
<p style="margin-top:10px">To get them in the game: DM Center &gt; Password, press R twice until the ABC tab (capital letters)
is lit, and enter <b>NEWCARDS</b>. You get four of every new card.</p>
<p style="margin-top:10px">Your pictures (optional): <input type="file" id="f3" multiple><br>
or a whole folder: <input type="file" id="f3d" webkitdirectory> <button id="x3" class="small" hidden>Remove</button></p>
<div class="st" id="s4"></div>
<details><summary>The names of the new cards</summary><div id="ncn"></div></details></div>

<div class="step"><h2>4. Create the English ROM</h2>''' % (len(N["cards"]), N["cards"][0][1]))
rep("\nconst $ = id => document.getElementById(id);", "\nconst N = " + json.dumps(N, separators=(",", ":")) + ";\nconst $ = id => document.getElementById(id);")

# box 1 may also hold the complete ROM (to add the new cards) or one with the new cards (to add pictures)
rep('[A.full_crc]: ["full", "Duel Masters 3, English with the old cards"] };',
    '[A.full_crc]: ["full", "Duel Masters 3, English with the old cards"],\n  [N.crc]: ["nc", "Duel Masters 3, English with the old and the new cards"],\n  [N.fill.crc]: ["ncf", "Duel Masters 3, English with the old and the new cards (placeholder pictures for both)"] };')

i = page.index("function ready() {"); j = page.index("\n}\n", i) + 3
page = page[:i] + r'''function ready() {
  $("x2").hidden = !(rom2 || seq[2] && $("s2").textContent);       // Remove: only while box 2 holds or shows a file
  $("x3").hidden = !pics.size && !$("s4").textContent;
  const nc = $("nc").checked;
  const has = kind === "nc" || kind === "ncf";                         // box 1 already holds the new cards
  const fill = nc && !rom2 && (kind === "rev0" || kind === "rev1" || kind === "patched");   // no DM2 ROM: placeholder pictures for the old cards too
  const ok = rom3 && (has ? nc && pics.size > 0 : kind === "full" ? nc : kind !== "patched" || rom2 || nc);
  $("go").disabled = busy || reading[1] || reading[2] || !ok;
  if (busy) return;                   // the running job writes step 4; it calls ready() when it ends
  if (typeof DecompressionStream === "undefined") { $("go").disabled = true; say("s3", "bad", "This browser is too old for this page. Use a current Chrome, Edge, Firefox or Safari (2023 or later)."); return; }
  if (reading[1] || reading[2]) { say("s3", "", "Wait until the file" + (reading[1] && reading[2] ? "s are" : " is") + " read..."); return; }
  const more = nc ? " + the new cards" + (pics.size ? " with " + pics.size + " of your pictures" : "") : ", WITHOUT the new cards (tick them in step 3)";
  const late = kind === "ncf" && rom2 ? "This ROM was made without Duel Masters 2; its old cards cannot get their original pictures any more. Put your Japanese Duel Masters 3 ROM in box 1 instead." : "";
  if (!rom3) say("s3", "", "");       // box 1 holds no usable ROM (any more): no stale "Ready" / result text
  else if (fill) say("s3", "", "Ready: " + (kind === "patched" ? "" : "English patch + ") + "old cards with placeholder pictures (no Duel Masters 2 ROM), booster packs and ultimate decks" + more + ".");
  else if (has && nc && pics.size) say("s3", "", "Ready: your " + pics.size + " card pictures (your ROM already has the new cards)." + (late && " " + late));
  else if (has) say("s3", late ? "" : "ok", late || "Your ROM already has the new cards. " + (nc ? "Pick pictures of them in step 3" : "Tick them in step 3 and pick pictures of them there") + " if you want to add some.");
  else if (kind === "full") say("s3", nc ? "" : "ok", nc ? "Ready:" + more.slice(2) + " (your ROM already has the old cards)." : "Your ROM is already complete. Tick the new cards in step 3 to add them.");
  else if (kind === "patched" && !rom2) say("s3", "", "Your ROM is already in English. Add the Duel Masters 2 ROM, or tick the new cards in step 3, to add the old cards, booster packs and ultimate decks.");
  else if (kind === "patched") say("s3", "", "Ready: old cards, booster packs and ultimate decks" + more + " (your ROM is already in English).");
  else say("s3", "", rom2 ? "Ready: English patch + old cards, booster packs and ultimate decks" + more + "." : "Ready: English patch (translation only, WITHOUT the new cards - tick them in step 3).");
}

// ---- the new cards: the player's pictures (file name = card name), composed as build_new.py does it
const pics = new Map();               // card id -> File
const ncName = s => s.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]/g, "");
const NCID = new Map(), NCSHORT = new Map();
for (const c of N.cards) { NCID.set(ncName(c[1]), c[0]); const k = ncName(c[2]); NCSHORT.set(k, NCSHORT.has(k) ? 0 : c[0]); }
function ncMatch(file) {
  let s = file.name.replace(/\.[a-z0-9]+$/i, "");
  for (let k = 0; k < 2; k++) {
    const n = ncName(s);
    if (NCID.has(n)) return NCID.get(n);
    if (NCSHORT.get(n)) return NCSHORT.get(n);
    if (/^\d{3}$/.test(s) && N.cards.some(c => c[0] === +s)) return +s;
    s = s.replace(/\s*[\(\[].*?[\)\]]\s*$/, "").replace(/[ _-]*(?:card|art|artwork|dm-?\d+.*)$/i, "");    // "Name (DM-09)", "Name_card"
  }
  return 0;
}
function ncPick(files) {
  pics.clear(); const other = [];
  for (const f of files) {
    if (!/\.(png|jpe?g|webp|gif|bmp)$/i.test(f.name) && !/^image\//.test(f.type || "")) continue;
    const id = ncMatch(f);
    if (id) pics.set(id, f); else other.push(f.name);
  }
  if (!files.length) say("s4", "", "");
  else say("s4", pics.size ? "ok" : "bad", pics.size + " of the " + N.cards.length + " new cards have a picture." +
    (other.length ? " Not the name of a new card (left out): " + other.slice(0, 8).join(", ") + (other.length > 8 ? " and " + (other.length - 8) + " more" : "") + "." : ""));
  if (pics.size) $("nc").checked = true;      // the pictures are only used together with the new cards
  if (!busy) say("r3", "", "");
  ready();
}

// 80 x 67 RGB (card face window) and 26 x 16 RGB (small duel picture) from an image file: a whole card scan (the
// shape of a card) is cut to its picture window as build_new.py WIKI_BOX does it, other pictures are used whole
// (cut to the window's shape)
function ncDraw(img, sx, sy, sw, sh, w, h) {
  const mk = (W, H) => { const c = typeof OffscreenCanvas !== "undefined" ? new OffscreenCanvas(W, H) : Object.assign(document.createElement("canvas"), { width: W, height: H }); return c; };
  let cur = img, cx = sx, cy = sy, cw = sw, ch = sh;
  while (cw / 2 >= w * 1.5 && ch / 2 >= h * 1.5) {      // halve step by step (a smooth downscale, close to Lanczos)
    const nw = Math.round(cw / 2), nh = Math.round(ch / 2), c = mk(nw, nh), g = c.getContext("2d");
    g.imageSmoothingQuality = "high"; g.drawImage(cur, cx, cy, cw, ch, 0, 0, nw, nh);
    cur = c; cx = 0; cy = 0; cw = nw; ch = nh;
  }
  const c = mk(w, h), g = c.getContext("2d");
  g.imageSmoothingQuality = "high"; g.drawImage(cur, cx, cy, cw, ch, 0, 0, w, h);
  const d = g.getImageData(0, 0, w, h).data, o = new Uint8Array(w * h * 3);
  for (let k = 0; k < w * h; k++) { o[3 * k] = d[4 * k]; o[3 * k + 1] = d[4 * k + 1]; o[3 * k + 2] = d[4 * k + 2]; }
  return o;
}
const ncSpell = (rom, card) => rom[N.db + 32 * card[0] + 2] === 1;      // (a spell has another picture window)
async function artPixels(file, card, spell) {
  const img = await createImageBitmap(file), W = img.width, H = img.height, [a0, b0, a1, b1] = spell ? N.wiki_box_sp : N.wiki_box;
  let sx, sy, sw, sh;
  if (Math.abs(W / H - 735 / 1037) < 0.03) { sx = a0 * W / 735; sy = b0 * H / 1037; sw = (a1 - a0) * W / 735; sh = (b1 - b0) * H / 1037; }
  else { const r = (a1 - a0) / (b1 - b0); if (W / H > r) { sh = H; sw = H * r; sx = (W - sw) / 2; sy = 0; } else { sw = W; sh = W / r; sx = 0; sy = (H - sh) / 2; } }
  const face = ncDraw(img, sx, sy, sw, sh, N.art_box[2], N.art_box[3]);
  const [fl, ft, fw] = card.slice(4), w_ = sw * fw, h_ = w_ * 16 / 26;
  const small = ncDraw(img, sx + sw * fl, sy + sh * ft, w_, h_, 26, 16);
  if (img.close) img.close();
  return { face, small };
}

// k-means as build_new.py face_for / multi_face (start: evenly spaced samples instead of random ones)
function kmeans(X, n, fixed, k, iters) {      // X: [r, g, b] * n; fixed: colours that stay; k free ones
  const C = new Float64Array((fixed.length / 3 + k) * 3); C.set(fixed);
  const f = fixed.length / 3;
  for (let j = 0; j < k; j++) { const s = Math.floor((j + 0.5) * n / k); C[3 * (f + j)] = X[3 * s]; C[3 * (f + j) + 1] = X[3 * s + 1]; C[3 * (f + j) + 2] = X[3 * s + 2]; }
  const lab = new Int32Array(n), m = C.length / 3;
  const label = () => { for (let i = 0; i < n; i++) { let b = 0, bd = Infinity; const r = X[3 * i], g = X[3 * i + 1], u = X[3 * i + 2];
    for (let j = 0; j < m; j++) { const dr = r - C[3 * j], dg = g - C[3 * j + 1], du = u - C[3 * j + 2], d = dr * dr + dg * dg + du * du; if (d < bd) { bd = d; b = j; } } lab[i] = b; } };
  for (let it = 0; it < iters; it++) {
    label();
    const S = new Float64Array(m * 3), cnt = new Int32Array(m);
    for (let i = 0; i < n; i++) { const j = lab[i]; cnt[j]++; S[3 * j] += X[3 * i]; S[3 * j + 1] += X[3 * i + 1]; S[3 * j + 2] += X[3 * i + 2]; }
    for (let j = f; j < m; j++) if (cnt[j]) for (let c = 0; c < 3; c++) C[3 * j + c] = S[3 * j + c] / cnt[j];
  }
  label();
  return { C, lab };
}
const c15 = (r, g, b) => Math.min(31, Math.round(Math.max(0, Math.min(255, r)) / 8)) | Math.min(31, Math.round(Math.max(0, Math.min(255, g)) / 8)) << 5 | Math.min(31, Math.round(Math.max(0, Math.min(255, b)) / 8)) << 10;
function ncFace(rom, card, art) {
  const id = card[0], e = N.pairs + 8 * (id - 1);
  const d = lzDecode(rom, u32(rom, e) - 0x08000000), pp = u32(rom, e + 4) - 0x08000000, pal = rom.slice(pp, pp + 224);
  const sp = ncSpell(rom, card), [x0, y0, w, h] = sp ? N.art_box_sp : N.art_box, L = N.lay, px = [];         // [byte, x, y] of every card pixel
  for (let j = 0; j < L.length; j += 3) for (let yy = 0; yy < 8; yy++) for (let xx = 0; xx < 8; xx++) px.push([L[j] * 32 + yy * 8 + xx, L[j + 1] - 128 + xx, L[j + 2] + yy]);
  const left = y => sp && y - y0 < N.arch.length ? N.arch[y - y0] : x0;                            // (build_new.py art_window)
  const inside = (x, y) => y >= y0 && y < y0 + h && x >= left(y) && x < x0 + w - (left(y) - x0);
  const rgb = v => { const c = v < 112 ? (pal[2 * v] | pal[2 * v + 1] << 8) & 0x7FFF : 0x7C1F; return [(c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8]; };
  const put = (v, c) => { pal[2 * v] = c & 255; pal[2 * v + 1] = c >> 8; };
  if (!card[3]) {                     // one civilization: the frame keeps its colours, the picture gets the others
    const fx = new Set([0]); for (const [o, x, y] of px) if (!inside(x, y)) fx.add(d[o]);
    const fixed = [...fx].sort((a, b) => a - b), free = [];
    for (let v = 1; v < 112; v++) if (!fx.has(v)) free.push(v);
    const F = []; for (const v of fixed.slice(1)) F.push(...rgb(v));
    const { C, lab } = kmeans(art, w * h, F, free.length, 25);
    const idx = fixed.slice(1).concat(free);
    free.forEach((v, j) => { const k = fixed.length - 1 + j; put(v, c15(C[3 * k], C[3 * k + 1], C[3 * k + 2])); });
    for (const [o, x, y] of px) if (inside(x, y)) d[o] = idx[lab[(y - y0) * w + (x - x0)]];
  } else {                            // multicoloured: the whole face in 111 new colours
    const use = [], X = [];
    for (const [o, x, y] of px) {
      if (inside(x, y)) { const a = 3 * ((y - y0) * w + (x - x0)); X.push(art[a], art[a + 1], art[a + 2]); use.push(o); }
      else if (d[o]) { X.push(...rgb(d[o])); use.push(o); }
    }
    const { C, lab } = kmeans(Float64Array.from(X), use.length, [], 111, 20);
    for (let j = 0; j < 111; j++) put(j + 1, c15(C[3 * j], C[3 * j + 1], C[3 * j + 2]));
    use.forEach((o, i) => { d[o] = 1 + lab[i]; });
  }
  return { d, pal };
}
// small duel picture (build_new.py small_for): autocontrast (2 % cut per channel), colour x 1.4, nearest colour of
// DM3's duel palette; piece 0 = the 24 x 16 picture, pieces 1 / 2 = turned for tapped cards
function ncSmall(src) {
  const n = 26 * 16, s = Float64Array.from(src);
  for (let ch = 0; ch < 3; ch++) {
    const hist = new Array(256).fill(0); for (let i = 0; i < n; i++) hist[src[3 * i + ch]]++;
    let cut = Math.floor(n * 2 / 100);
    for (let lo = 0; lo < 256 && cut > 0; lo++) { if (cut > hist[lo]) { cut -= hist[lo]; hist[lo] = 0; } else { hist[lo] -= cut; cut = 0; } }
    cut = Math.floor(n * 2 / 100);
    for (let hi = 255; hi >= 0 && cut > 0; hi--) { if (cut > hist[hi]) { cut -= hist[hi]; hist[hi] = 0; } else { hist[hi] -= cut; cut = 0; } }
    let lo = 0; while (lo < 256 && !hist[lo]) lo++;
    let hi = 255; while (hi >= 0 && !hist[hi]) hi--;
    if (hi > lo) { const sc = 255 / (hi - lo); for (let i = 0; i < n; i++) s[3 * i + ch] = Math.max(0, Math.min(255, Math.floor(src[3 * i + ch] * sc - lo * sc))); }
  }
  const A = new Uint8Array(n), I = N.small_idx, R = N.small_rgb;
  for (let i = 0; i < n; i++) {
    const r = s[3 * i], g = s[3 * i + 1], b = s[3 * i + 2], L = Math.round((r * 299 + g * 587 + b * 114) / 1000);
    const q = [r, g, b].map(v => Math.max(0, Math.min(255, Math.round(L + 1.4 * (v - L)))));
    let best = 0, bd = Infinity;
    for (let j = 0; j < I.length; j++) { const d = (q[0] - R[3 * j]) ** 2 + (q[1] - R[3 * j + 1]) ** 2 + (q[2] - R[3 * j + 2]) ** 2; if (d < bd) { bd = d; best = j; } }
    A[i] = I[best];
  }
  const at = (y, x) => A[y * 26 + x], out = [];
  for (const [y, x] of [[0, 8], [0, 16], [8, 0], [8, 8], [8, 16]]) for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) out.push(at(y + r, 1 + x + c));
  // np.rot90(A, -1)[i][j] = A[15 - j][i] (clockwise), np.rot90(A, 1)[i][j] = A[j][25 - i]; rows y + 1 .. y + 8
  const cw = (i, j) => at(15 - j, i), acw = (i, j) => at(j, 25 - i);
  for (const [J, pos] of [[cw, [[1, 0], [9, 0], [9, 8], [17, 0], [17, 8]]], [acw, [[1, 0], [1, 8], [9, 0], [9, 8], [17, 8]]]])
    for (const [y, x] of pos) for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) out.push(J(y + 1 + r, x + c));
  const o = Uint8Array.from(out);
  for (const j of N.small_clear) o[j] = 0;
  return o;
}
async function ncPictures(rom, files, tick) {
  const FR = crc32(rom) === N.fill.crc ? N.fill.free : N.free;     // (called on the verified ROM, before any picture)
  let q = FR[0], n = 0, k = 0; const bad = [];
  const room = (len) => { const a = q; q = (q + len + 3) & ~3; if (q > FR[1]) throw new Error("no room for more pictures"); return a; };
  for (let a = FR[0]; a < FR[1]; a += 4096) if (rom[a] !== 0xFF) throw new Error("the area for the pictures is not empty");
  for (const [id, f] of files) {
    const card = N.cards.find(c => c[0] === id);
    let px;
    try { px = await artPixels(f, card, ncSpell(rom, card)); } catch (e) { bad.push(f.name); continue; }
    const { d, pal } = ncFace(rom, card, Float64Array.from(px.face));
    const cd = lzEncode(d), p = room(224 + cd.length);
    rom.set(pal, p); rom.set(cd, p + 224);
    put32(rom, N.pairs + 8 * (id - 1), 0x08000000 + p + 224); put32(rom, N.pairs + 8 * (id - 1) + 4, 0x08000000 + p);
    const sm = ncSmall(px.small), sc = lzEncode(sm), sp = room(sc.length); rom.set(sc, sp); put32(rom, N.small + 4 * id, 0x08000000 + sp);
    const t = lzDecode(rom, u32(rom, N.thumb + 4 * (id - 1)) - 0x08000000), map = N.art_map[rom[N.db + 32 * id + 2] === 1 ? 1 : 0];
    for (let j = 0; j < map.length; j += 2) t[map[j]] = sm[map[j + 1]];
    const tc = lzEncode(t), tp = room(tc.length); rom.set(tc, tp); put32(rom, N.thumb + 4 * (id - 1), 0x08000000 + tp);
    n++;
    if (++k % 4 === 0) await tick(k / files.size);
  }
  return { n, bad };
}
''' + page[j:]

rep('$("x2").onclick = () => clear(2);', '''$("x2").onclick = () => clear(2);
$("nc").onchange = () => { if (!busy) say("r3", "", ""); ready(); };
$("f3").onchange = e => { $("f3d").value = ""; ncPick([...e.target.files]); };
$("f3d").onchange = e => { $("f3").value = ""; ncPick([...e.target.files]); };
$("x3").onclick = () => { $("f3").value = ""; $("f3d").value = ""; ncPick([]); };
if (typeof addEventListener === "function") addEventListener("pageshow", () => { const l = [...$("f3").files, ...$("f3d").files]; if (l.length && !pics.size) ncPick(l); });   // as for boxes 1 and 2, below
{ const l = $("ncn"); if (l) l.textContent = N.cards.map(c => c[1]).join(" \\u00b7 "); }''')

rep('$("r3").appendChild(document.createElement("br")); $("r3").appendChild(a);', '''$("r3").appendChild(document.createElement("br")); $("r3").appendChild(a);
    if (useNc) { const p = document.createElement("div"); p.textContent = "In the game: DM Center > Password, press R twice until the ABC tab (capital letters) is lit, and enter NEWCARDS to get four of every new card."; $("r3").appendChild(p); }''')
rep("const src3 = rom3, was = kind, src2 = rom2, at = picks;",
    "const src3 = rom3, was = kind, src2 = rom2, at = picks, useNc = $(\"nc\").checked, files = new Map(pics);")
i = page.index("    let rom = src3;\n"); j = page.index("    $(\"pg\").value = 1;\n", i)
old = page[i:j]
body = old.replace("    let rom = src3;\n", "").replace("    let note = \"English ROM created\";\n", "")
assert "let note" not in body and "let rom" not in body
body = "\n".join(("  " + l if l else l) for l in body.split("\n"))
page = page[:i] + '''    let rom = src3, note = "English ROM created";
    const fillOld = useNc && !src2 && (was === "rev0" || was === "rev1" || was === "patched");
    if (was === "full" || was === "nc" || was === "ncf") { rom = rom.slice(); note = "ROM created"; }
    else {
''' + body.rstrip(" ") + '''    }
    let pictures = "";
    if (fillOld) {
      // no Duel Masters 2 ROM: the old cards, booster packs and ultimate decks, then the new cards and the old
      // cards' placeholder faces in one patch
      say("s3", "", "Adding the old cards, booster packs and ultimate decks..."); await tick(0.25);
      rom = bpsApply(rom, await gunzip(A.extras_bps));
      if (crc32(rom) !== A.main_crc) throw new Error("the old cards did not come out right (CRC32 " + crc32(rom) + ")");
      say("s3", "", "Adding the new cards and the placeholder pictures..."); await tick(0.5);
      rom = bpsApply(rom, await gunzip(N.fill.bps));
      if (crc32(rom) !== N.fill.crc) throw new Error("the new cards did not come out right (CRC32 " + crc32(rom) + ")");
      note += " with the old cards (placeholder pictures), booster packs, ultimate decks and the new cards";
    } else if (useNc && was !== "nc" && was !== "ncf") {
      say("s3", "", "Adding the new cards..."); await tick(0.5);
      rom = bpsApply(rom, await gunzip(N.bps));
      if (crc32(rom) !== N.crc) throw new Error("the new cards did not come out right (CRC32 " + crc32(rom) + ")");
      note += " with the new cards";
    }
    const verified = crc32(rom);
    if (useNc && files.size) {
      say("s3", "", "Putting your pictures on the new cards...");
      const r = await ncPictures(rom, files, v => tick(0.55 + 0.45 * v));
      pictures = ", " + r.n + " of your pictures added" + (r.bad.length ? " (" + r.bad.length + " could not be read: " + r.bad.slice(0, 5).join(", ") + (r.bad.length > 5 ? ", ..." : "") + ")" : "");
    }
''' + page[j:]
rep('a.download = "Duel Masters 3 (English).gba";', 'a.download = useNc ? "Duel Masters 3 (English) (New Cards).gba" : "Duel Masters 3 (English).gba";')
rep('say("r3", "ok", note + ", verified (CRC32 " + crc32(rom) + ")"',
    'say("r3", "ok", note + ", verified (CRC32 " + verified + (pictures ? ", before your pictures" : "") + ")" + pictures')
open(out, "w", encoding="utf-8", newline="\n").write(page)
print("new-cards patcher page: %s (%d bytes)" % (out, len(page.encode())))
