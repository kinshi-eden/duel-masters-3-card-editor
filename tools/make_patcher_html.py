"""make_patcher_html.py [NAME [ADDON.json [OUT.html]]]
Builds the offline all-in-one patcher page shipped in the zip ("Duel Masters 3 English Patcher.html").
The player picks their Japanese Duel Masters 3 ROM (either release) and, optionally, their Duel Masters 2 ROM; the
page finds out which release it is by CRC32, applies the patches and saves one finished English ROM:
  Rev 1 (D2B9CFB6): main patch (build/DM3_EN.bps)
  Rev 0 (D65E3E03): Rev 0 -> Rev 1 converter (build/rev0_to_rev1.bps), then the main patch
  already patched (main_crc): nothing to patch
  + Duel Masters 2: the old card pictures, as oldart_gfx.py does it (big pictures with the English-name edits from
    build/oldcards_addon.json, recompressed by a byte-exact port of panel_gfx.compress; DM2's palettes; DM2's small
    duel pictures; the list thumbnails composed from frame templates of DM3 and the small pictures), checked
    against the full build's CRC32. tools/test_patcher_page.js runs the page script on real files (Node).
Patches are embedded gzip + base64 and decoded with the browser's DecompressionStream. Besides the patches the page
holds the old-card add-on data of oldart_gfx.py: the name edits (computed bytes that differ from DM2's picture, with
their offsets), the thumbnail frame templates (derived from Duel Masters 3's own thumbnails, art pixels blank) and
position maps. No data of a Duel Masters 2 picture is embedded.
Page logic (tested by tools/test_patcher_page.js): a box holds a usable ROM only after its file was read and
identified; a read that is overtaken by a later pick in the same box is dropped (per-box pick number). The button
is enabled by ready() alone, from the files that are in the boxes now, and is off while a file is being read or a
ROM is being made. A run works on the files that were in the boxes when the button was pressed. Step 3 shows two
lines: the state of the boxes (s3) and the result of the last run (r3, cleared when a box changes afterwards)."""
import sys, os, json, gzip, base64, zlib
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); BUILD = os.path.join(B, "build")
NAME = sys.argv[1] if len(sys.argv) > 1 else "DM3_EN"          # build name: build/NAME.bps is the main patch
ADDON = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BUILD, "oldcards_addon.json")
out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(BUILD, "share", "Duel Masters 3 English Patcher.html")
if NAME != "DM3_EN" and os.path.normcase(os.path.abspath(os.path.dirname(out))) == os.path.normcase(os.path.join(BUILD, "share")):
    raise SystemExit("patcher page: only the DM3_EN build may write into build/share")
a = json.load(open(ADDON))
if "packs" not in a: raise SystemExit("patcher page: %s has no pack data (oldpacks_art.py --addon did not run)" % ADDON)
def emb(f): return base64.b64encode(gzip.compress(open(os.path.join(BUILD, f), "rb").read(), 9, mtime=0)).decode()
main = open(os.path.join(BUILD, NAME + ".bps"), "rb").read()
# NAME.bps: Japanese Rev 1 -> the translation-only ROM (base_crc). NAME_extras.bps: that ROM -> the ROM with old
# cards, old booster packs and ultimate decks (main_crc), which the page applies only together with a Duel Masters 2
# ROM; the pictures from that ROM then give full_crc.
extras = open(os.path.join(BUILD, NAME + "_extras.bps"), "rb").read()
assert "%08X" % int.from_bytes(extras[-8:-4], "little") == a["main_crc"], "%s_extras.bps and %s are from different builds" % (NAME, ADDON)
assert main[-8:-4] == extras[-12:-8], "%s.bps and %s_extras.bps are from different builds" % (NAME, NAME)
D = dict(a, rev1_crc="D2B9CFB6", rev0_crc="D65E3E03", base_crc="%08X" % int.from_bytes(main[-8:-4], "little"),
         main_bps=emb(NAME + ".bps"), extras_bps=emb(NAME + "_extras.bps"), rev0_bps=emb("rev0_to_rev1.bps"))

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Duel Masters 3 English Patcher</title>
<style>
:root { --bg:#f6f5f1; --card:#fff; --ink:#1d1d1b; --mute:#6b6a64; --line:#dddbd3; --acc:#b4321e; --ok:#2f7a3b; --bad:#b4321e; }
@media (prefers-color-scheme: dark) { :root { --bg:#161614; --card:#20201d; --ink:#ecebe6; --mute:#9c9b94; --line:#34332f; --acc:#e0604a; --ok:#6cc07a; --bad:#ef7a66; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }
main { max-width:640px; margin:0 auto; padding:32px 16px 48px; }
h1 { font-size:22px; margin:0 0 4px; }
p.sub { color:var(--mute); margin:0 0 24px; }
.step { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:16px; margin-bottom:12px; }
.step h2 { font-size:15px; margin:0 0 4px; }
.step p { margin:0 0 10px; color:var(--mute); font-size:14px; }
.st { font-size:14px; margin-top:8px; min-height:1.5em; overflow-wrap:anywhere; }
.ok { color:var(--ok); } .bad { color:var(--bad); }
button, a.dl { font:inherit; background:var(--acc); color:#fff; border:0; border-radius:8px; padding:9px 18px; cursor:pointer; text-decoration:none; display:inline-block; }
button:disabled { opacity:.4; cursor:default; }
button.small { padding:4px 10px; font-size:13px; background:var(--mute); }
[hidden] { display:none !important; }
progress { width:100%; height:8px; margin-top:10px; }
input[type=file] { max-width:100%; }
</style>
</head>
<body>
<main>
<h1>Duel Masters 3 English Patcher</h1>
<noscript><p class="bad"><b>This page cannot work here: it is shown without JavaScript.</b> Android: open the file with Chrome or
Firefox (not "HTML Viewer"). iPhone / iPad: the Files preview cannot run it; use a computer, or an app that runs
local web pages (for example Documents by Readdle).</p></noscript>
<p class="sub">Turns your Japanese Duel Masters 3 ROM into the English version. Both Japanese releases work; the
page finds out which one you have. Everything runs here in your browser, offline; nothing is uploaded.</p>
<p class="sub"><b>This page does not add the 236 new cards (sets DM-09 to DM-12, password NEWCARDS).</b> For those use the
other page, "Duel Masters 3 English Patcher (New Cards).html", in the folder release/new-cards of
github.com/kinshi-eden/duel-masters-3-english.</p>

<div class="step"><h2>1. Your Duel Masters 3 ROM</h2>
<p>The Japanese Game Boy Advance ROM, unpatched (either release).</p>
<input type="file" id="f1"><div class="st" id="s1"></div></div>

<div class="step"><h2>2. Optional: your Duel Masters 2 ROM</h2>
<p>Duel Masters 2 - Kirifuda Shoubu Ver. (Japan). If you add it, the game also gets the cards of Sets 1-5 with
their pictures and English names, booster packs for those sets in the card shop, and a fifth "ultimate" deck for
every Free Duel rival. Without it you get the English translation of the game as it is. Skip this step if you
don't have the ROM.</p>
<input type="file" id="f2"> <button id="x2" class="small" hidden>Remove</button><div class="st" id="s2"></div></div>

<div class="step"><h2>3. Create the English ROM</h2>
<button id="go" disabled>Create English ROM</button>
<progress id="pg" max="1" value="0" hidden></progress>
<div class="st" id="s3"></div><div class="st" id="r3" style="min-height:0"></div></div>
</main>
<script>
const A = __DATA__;
const $ = id => document.getElementById(id);
// State. rom3 / kind / rom2 = the usable files of box 1 / box 2 (null while a box is empty, being read or holds a
// file that was refused). seq = number of the latest pick per box (a read that is no longer the latest is dropped),
// picks = number of all picks (tells a running job that the boxes changed), busy = a ROM is being made.
// Step 3 has two lines: s3 = what the button would do with the files that are in the boxes now (ready(), the only
// place that enables the button), r3 = the result of the last run (cleared when a box changes afterwards).
let rom3 = null, kind = null, rom2 = null, busy = false, picks = 0;
const seq = [0, 0, 0];
const reading = [false, false, false];   // a box whose latest file is still being read: Create waits for it

const CRCT = new Uint32Array(256);
for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; CRCT[n] = c >>> 0; }
function crcN(b) { let c = 0xFFFFFFFF; for (let i = 0; i < b.length; i++) c = CRCT[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
const hex = v => v.toString(16).toUpperCase().padStart(8, "0");
const crc32 = b => hex(crcN(b));
const u32 = (b, o) => (b[o] | b[o + 1] << 8 | b[o + 2] << 16 | b[o + 3] << 24) >>> 0;
const put32 = (b, o, v) => { b[o] = v & 255; b[o + 1] = v >>> 8 & 255; b[o + 2] = v >>> 16 & 255; b[o + 3] = v >>> 24 & 255; };
const b64 = s => Uint8Array.from(atob(s), ch => ch.charCodeAt(0));
async function gunzip(s) { return new Uint8Array(await new Response(new Blob([b64(s)]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer()); }

// BPS patch decoder (all four commands; checks the source, target and patch checksums)
function bpsApply(src, p) {
  let i = 4;
  const num = () => { let d = 0, s = 1; for (;;) { const x = p[i++]; d += (x & 0x7f) * s; if (x & 0x80) return d; s *= 128; d += s; } };
  if (String.fromCharCode(p[0], p[1], p[2], p[3]) !== "BPS1") throw new Error("not a BPS patch");
  if (crcN(p.subarray(0, p.length - 4)) !== u32(p, p.length - 4)) throw new Error("the patch data is damaged");
  if (crcN(src) !== u32(p, p.length - 12)) throw new Error("this patch does not fit the ROM");
  const ss = num(), ts = num(), ms = num(); i += ms;
  const out = new Uint8Array(ts); let o = 0, sr = 0, tr = 0; const end = p.length - 12;
  while (i < end) {
    const d = num(), cmd = d % 4, len = Math.floor(d / 4) + 1;
    if (cmd === 0) { out.set(src.subarray(o, o + len), o); o += len; }
    else if (cmd === 1) { out.set(p.subarray(i, i + len), o); i += len; o += len; }
    else {
      const v = num(), off = v & 1 ? -Math.floor(v / 2) : Math.floor(v / 2);
      if (cmd === 2) { sr += off; out.set(src.subarray(sr, sr + len), o); sr += len; o += len; }
      else { tr += off; for (let k = 0; k < len; k++) out[o++] = out[tr++]; }
    }
  }
  if (crcN(out) !== u32(p, p.length - 8)) throw new Error("the patched result does not match");
  return out;
}

// GBA LZ77 (type 0x10) decoder
function lzDecode(r, p) {
  if (r[p] !== 0x10) throw new Error("not LZ77 data at 0x" + p.toString(16));
  const n = r[p + 1] | r[p + 2] << 8 | r[p + 3] << 16, o = new Uint8Array(n);
  let i = p + 4, w = 0;
  while (w < n) {
    const f = r[i++];
    for (let k = 0; k < 8 && w < n; k++) {
      if (f & 0x80 >> k) {
        const v = r[i] << 8 | r[i + 1]; i += 2;
        const len = (v >> 12) + 3, d = (v & 0xFFF) + 1;
        for (let m = 0; m < len && w < n; m++, w++) o[w] = o[w - d];
      } else o[w++] = r[i++];
    }
  }
  return o;
}

// byte-exact port of panel_gfx.compress (the build's compressor): same matches, same output
function lzEncode(data) {
  const n = data.length, out = [0x10, n & 255, n >> 8 & 255, n >> 16 & 255], pos = new Map();
  const key = j => data[j] << 16 | data[j + 1] << 8 | data[j + 2];
  const add = j => { if (j + 3 <= n) { const k = key(j); let a = pos.get(k); if (!a) pos.set(k, a = []); a.push(j); } };
  let i = 0, nxt = 0;
  while (i < n) {
    const fp = out.length; out.push(0); let flags = 0;
    for (let k = 0; k < 8; k++) {
      if (i >= n) break;
      while (nxt < i) { add(nxt); nxt++; }
      let bl = 0, bd = 0;
      const c = i + 3 <= n ? pos.get(key(i)) : undefined;
      if (c) for (let q = c.length - 1; q >= 0; q--) {
        const d = i - c[q];
        if (d > 4096) break;
        if (d < 2) continue;
        let l = 0;
        while (l < 18 && i + l < n && data[i + l - d] === data[i + l]) l++;
        if (l > bl) { bl = l; bd = d; }
        if (l === 18) break;
      }
      if (bl >= 3) { flags |= 0x80 >> k; const v = (bl - 3) << 12 | (bd - 1); out.push(v >> 8, v & 255); i += bl; }
      else out.push(data[i++]);
    }
    out[fp] = flags;
  }
  while (out.length % 4) out.push(0);
  return Uint8Array.from(out);
}

// the old card pictures from Duel Masters 2 (redoes oldart_gfx.py)
// palette entry 1-111 of the 112-colour palette at p nearest to the 15-bit colour k; ties: the lowest index
// (the same as cardface_gfx.py nearest_index)
function nearestIndex(d, p, k) {
  let best = 1, bd = 1e9;
  for (let v = 1; v < 112; v++) {
    const c = (d[p + 2 * v] | d[p + 2 * v + 1] << 8) & 0x7FFF;
    const dist = Math.abs((c & 31) - (k & 31)) + Math.abs((c >> 5 & 31) - (k >> 5 & 31)) + Math.abs((c >> 10 & 31) - (k >> 10 & 31));
    if (dist < bd) { bd = dist; best = v; }
  }
  return best;
}
async function addOldCards(rom, d2, tick) {
  const ed = b64(A.edits);
  let p = 0, q = A.base, done = 0;
  while (p < ed.length) {
    const id = ed[p] | ed[p + 1] << 8, nr = ed[p + 2] | ed[p + 3] << 8; p += 4;
    const img2 = u32(d2, A.dm2_table + 8 * (id - 1)) - 0x08000000, pal2 = u32(d2, A.dm2_table + 8 * (id - 1) + 4) - 0x08000000;
    const pic = lzDecode(d2, img2);
    // each changed pixel is a code, resolved against this ROM's own picture (oldart_gfx.py): 0x8000 | S = the byte
    // at offset S of the unchanged picture, else the palette entry nearest to that 15-bit colour
    const src = pic.slice(), near = new Map();
    for (let r = 0; r < nr; r++) {
      const off = ed[p] | ed[p + 1] << 8, len = ed[p + 2]; p += 3;
      for (let k = 0; k < len; k++, p += 2) {
        const code = ed[p] | ed[p + 1] << 8;
        if (code & 0x8000) pic[off + k] = src[code & 0x3FFF];
        else { if (!near.has(code)) near.set(code, nearestIndex(d2, pal2, code)); pic[off + k] = near.get(code); }
      }
    }
    const c = lzEncode(pic);
    rom.set(c, q); const qp = (q + c.length + 3) & ~3;
    rom.set(d2.subarray(pal2, pal2 + 512), qp);
    put32(rom, A.table + 8 * (id - 1), 0x08000000 + q); put32(rom, A.table + 8 * (id - 1) + 4, 0x08000000 + qp);
    q = qp + 512;
    const mp = u32(d2, A.dm2_mini_table + 4 * (id - 1)) - 0x08000000;   // small duel picture, stored as is in DM2
    const mc = lzEncode(d2.slice(mp, mp + A.mini_size));
    rom.set(mc, q); put32(rom, A.mini_table + 4 * id, 0x08000000 + q); q += mc.length;
    if (++done % 10 === 0) await tick(0.9 * done / A.cards);
  }
  // list thumbnails (oldart_gfx.py thumb_templates): a frame template taken from Duel Masters 3 + the art pixels of
  // piece 0 of the card's small duel picture, stored after the pictures in card order
  const tt = b64(A.thumb_templates), tc = b64(A.thumb_cards), n = A.thumb_size;
  for (let k = 0; k < tc.length; k += 4) {
    const id = tc[k] | tc[k + 1] << 8, map = A.thumb_maps[tc[k + 3]];
    const t = tt.slice(tc[k + 2] * n, tc[k + 2] * n + n);
    const mp = u32(d2, A.dm2_mini_table + 4 * (id - 1)) - 0x08000000;
    for (let j = 0; j < map.length; j += 2) t[map[j]] = d2[mp + map[j + 1]];
    const c = lzEncode(t);
    rom.set(c, q); put32(rom, A.thumb_table + 4 * (id - 1), 0x08000000 + q); q += c.length;
    if (k % 160 === 0) await tick(0.9 + 0.1 * k / tc.length);
  }
  return done;
}

// the old booster packs' pictures from Duel Masters 2 (redoes oldpacks_art.py, same integer formulas)
function addOldPacks(rom, d2) {
  const P = A.packs, PW = 40, PH = 88;
  const g16 = (d, a) => d[a] | d[a + 1] << 8, p16 = (d, a, v) => { d[a] = v & 255; d[a + 1] = v >> 8 & 255; };
  const sheetXY = (x, y) => y < 32 ? [x, y] : y < 64 ? [48 + x, y - 32] : x < 32 ? [96 + x, y - 64] : [96 + x - 32, 16 + y - 64];
  const lum = c => (c & 31) * 3 + (c >> 5 & 31) * 6 + (c >> 10 & 31);
  const sheet2 = lzDecode(d2, P.d2_sheet);
  for (let a = P.art; a < P.art_end; a++) if (rom[a] !== 0xFF) throw new Error("the area for the pack pictures is not empty");
  let q = P.art;
  const icons = [];                   // per pack 72 x 32 15-bit colours, -1 = clear (the grey icons, below)
  for (let n = 0; n < 5; n++) {
    const m = P.d2_maps + n * P.d2_map_step, src = new Uint8Array(PW * PH);
    for (let ty = 0; ty < 11; ty++) for (let tx = 0; tx < 5; tx++) {
      const t = g16(d2, m + 2 * (ty * 5 + tx)) & 1023;
      for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) src[(ty * 8 + y) * PW + tx * 8 + x] = sheet2[t * 64 + y * 8 + x];
    }
    const remap = new Map([[0, 0]]), cols = [];
    for (let i = 0; i < PW * PH; i++) { const v = src[i]; if (!remap.has(v)) { cols.push(g16(d2, P.d2_pal + 2 * v) & 0x7FFF); remap.set(v, cols.length); } }
    if (cols.length > 63) throw new Error("a pack picture has too many colours");
    // opening screen
    const img = new Uint8Array(80 * 64);
    for (let y = 0; y < PH; y++) for (let x = 0; x < PW; x++) {
      const X = 4 + x, t = 1 + (y >> 3) * 6 + (X >> 3);
      img[t * 64 + (y & 7) * 8 + (X & 7)] = remap.get(src[y * PW + x]);
    }
    const op = u32(rom, P.pk_art + 8 * (5 + n) + 4) - 0x08000000, pal = rom.slice(op, op + 128);
    cols.forEach((c, i) => p16(pal, 2 * (i + 1), c));
    let c = lzEncode(img); rom.set(c, q); let gp = q; q = (q + c.length + 3) & ~3;
    rom.set(pal, q); put32(rom, P.pk_art + 8 * (5 + n), 0x08000000 + gp); put32(rom, P.pk_art + 8 * (5 + n) + 4, 0x08000000 + q); q += 128;
    // the selected pack's sprite
    const rec = P.set4 + 12 * (P.frame + n), sg = u32(rom, rec) - 0x08000000, sp = u32(rom, rec + 4) - 0x08000000;
    const sh = lzDecode(rom, sg), spal = rom.slice(sp, sp + 160);
    for (let y = 0; y < 72; y++) for (let x = 0; x < 32; x++) {
      const [sx, sy] = sheetXY(8 + x, 4 + y);
      sh[(sy >> 3) * 1024 + (sx >> 3) * 64 + (sy & 7) * 8 + (sx & 7)] = remap.get(src[Math.floor(y * 11 / 9) * PW + Math.floor(x * 5 / 4)]);
    }
    cols.forEach((c, i) => p16(spal, 2 * (i + 1), c));
    const ic = new Int32Array(72 * 32);
    for (let y = 0; y < 72; y++) for (let x = 0; x < 32; x++) {
      const v = remap.get(src[Math.floor(y * 11 / 9) * PW + Math.floor(x * 5 / 4)]); ic[y * 32 + x] = v ? cols[v - 1] : -1;
    }
    icons.push(ic);
    c = lzEncode(sh); rom.set(c, q); gp = q; q = (q + c.length + 3) & ~3;
    rom.set(spal, q); put32(rom, rec, 0x08000000 + gp); put32(rom, rec + 4, 0x08000000 + q); q += 160;
    // the strip's colours
    const s = [0, 0, 0]; let cnt = 0;
    for (let y = 0; y < 8; y++) for (let x = 0; x < PW; x++) {
      const v = remap.get(src[y * PW + x]);
      if (v) { const k = cols[v - 1]; s[0] += k & 31; s[1] += k >> 5 & 31; s[2] += k >> 10 & 31; cnt++; }
    }
    const body = cnt ? s.map(v => Math.floor(v / cnt)) : [16, 16, 16];
    const light = body.map(v => v + Math.floor((31 - v) / 2)), dark = body.map(v => Math.floor(v / 2));
    const bp = u32(rom, P.set4 + 12 * P.strip_src + 4) - 0x08000000 + 32;
    for (let k = 1; k < 16; k++) {
      const L = lum(g16(rom, bp + 2 * k));
      const [a, b, u] = 2 * L < 310 ? [dark, body, 2 * L] : [body, light, 2 * L - 310];
      const ch = [0, 1, 2].map(i => a[i] + Math.floor((b[i] - a[i]) * u / 310));
      p16(rom, P.strip_pal + 32 * n + 2 * k, ch[0] | ch[1] << 5 | ch[2] << 10);
    }
    if (q > P.art_end) throw new Error("the area for the pack pictures is full");
  }
  // the grey icons of the packs that are not selected (oldpacks_art.py grey_icons): palette 1 of the select screen
  const gp = []; for (let k = 0; k < 16; k++) gp.push(g16(rom, P.sel_pal + 32 + 2 * k));
  const cache = new Map(), tiles = [], index = new Map();
  const grey = c => { const L = lum(c); let best = 1, bd = 1 << 30; for (let k = 1; k < 16; k++) { const d = Math.abs(lum(gp[k]) - L); if (d < bd) { best = k; bd = d; } } return best; };
  if (u32(rom, P.grey_art) !== 0) throw new Error("the grey icon pointer is already set");
  icons.forEach((ic, n) => {
    for (let ty = 0; ty < 9; ty++) for (let tx = 0; tx < 4; tx++) {
      const t = new Uint8Array(32);
      for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) {
        const c = ic[(ty * 8 + y) * 32 + tx * 8 + x];
        let v = 0;
        if (c >= 0) { if (!cache.has(c)) cache.set(c, grey(c)); v = cache.get(c); }
        t[y * 4 + (x >> 1)] |= v << (4 * (x & 1));
      }
      const key = Array.from(t).join(",");
      if (!index.has(key)) { index.set(key, tiles.length); tiles.push(t); }
      p16(rom, P.row2 + 2 * (ty * 28 + 3 + 5 * n + tx), 0x1000 | (P.grey_tile + index.get(key)));
    }
  });
  if (P.grey_tile + tiles.length > 1024) throw new Error("the grey icons do not fit");
  const all = new Uint8Array(tiles.length * 32); tiles.forEach((t, i) => all.set(t, 32 * i));
  const gc = lzEncode(all); rom.set(gc, q); put32(rom, P.grey_art, 0x08000000 + q); q = (q + gc.length + 3) & ~3;
  if (q > P.art_end) throw new Error("the area for the pack pictures is full");
  if (g16(rom, P.strip_hide) !== 0 || g16(rom, P.strip_hide + 2) === 0) throw new Error("no strip tile list in this ROM");
  p16(rom, P.strip_hide, 1);
}
function read(file) { return new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(new Uint8Array(r.result)); r.onerror = () => no(r.error); r.readAsArrayBuffer(file); }); }
function say(id, cls, text) { const e = $(id); e.className = "st " + cls; e.textContent = text; }
function ready() {
  $("x2").hidden = !(rom2 || seq[2] && $("s2").textContent);       // Remove: only while box 2 holds or shows a file
  $("go").disabled = busy || reading[1] || reading[2] || !(rom3 && kind !== "full" && (kind !== "patched" || rom2));
  if (busy) return;                   // the running job writes step 3; it calls ready() when it ends
  if (typeof DecompressionStream === "undefined") { $("go").disabled = true; say("s3", "bad", "This browser is too old for this page. Use a current Chrome, Edge, Firefox or Safari (2023 or later)."); return; }
  if (reading[1] || reading[2]) { say("s3", "", "Wait until the file" + (reading[1] && reading[2] ? "s are" : " is") + " read..."); return; }
  if (!rom3) say("s3", "", "");       // box 1 holds no usable ROM (any more): no stale "Ready" / result text
  else if (kind === "patched" && !rom2) say("s3", "", "Your ROM is already in English. Add the Duel Masters 2 ROM to add the old cards, booster packs and ultimate decks.");
  else if (kind === "full") say("s3", "ok", "Your ROM is already complete. Nothing to do.");
  else if (kind === "patched") say("s3", "", "Ready: old cards, booster packs and ultimate decks (your ROM is already in English).");
  else if (rom3) say("s3", "", rom2 ? "Ready: English patch + old cards, booster packs and ultimate decks." : "Ready: English patch (translation only).");
}

// identify each file by its CRC32, whichever box it was put in
const KINDS = { [A.rev1_crc]: ["rev1", "Duel Masters 3, Japanese, Rev 1 (later release)"], [A.rev0_crc]: ["rev0", "Duel Masters 3, Japanese, Rev 0 (first release)"],
  [A.base_crc]: ["patched", "Duel Masters 3, already patched to English"], [A.full_crc]: ["full", "Duel Masters 3, English with the old cards"] };
async function pick(file, box) {
  const s = "s" + box, n = ++seq[box]; picks++;
  if (box === 1) { rom3 = null; kind = null; } else rom2 = null;     // nothing usable in this box until the file is read
  if (!busy) say("r3", "", "");                                      // the last result was for other files
  reading[box] = true; say(s, "", "Reading..."); ready();
  let b;
  try { b = await read(file); }
  catch (e) { if (n === seq[box]) { reading[box] = false; say(s, "bad", "This file could not be read" + (e && e.message ? " (" + e.message + ")" : "") + "."); ready(); } return; }
  if (n !== seq[box]) return;         // another file was picked in this box meanwhile: this read is out of date
  reading[box] = false;
  const c = crc32(b), gc = b.length > 0xC0 ? String.fromCharCode(...b.subarray(0xAC, 0xB0)) : "";      // gc: the game code in the ROM header
  if (c === A.dm2_crc) { if (box === 2) { rom2 = b; say(s, "ok", "Duel Masters 2 found (" + c + ")."); } else say(s, "bad", "This is Duel Masters 2. Put it in box 2 and your Duel Masters 3 ROM in box 1."); }
  else if (KINDS[c]) { if (box === 1) { rom3 = b; kind = KINDS[c][0]; say(s, "ok", KINDS[c][1] + " found (" + c + ")."); } else say(s, "bad", "This is a Duel Masters 3 ROM. Put it in box 1."); }
  else if (b.length > 3 && u32(b, 0) === 0x04034B50) say(s, "bad", "This is a .zip file. Unpack it first and pick the .gba file inside.");
  else if (box === 1 && gc === "BDUJ" && b.length >= 0x800000) say(s, "bad", "This is a changed copy of Duel Masters 3 (CRC32 " + c + "): already patched with another version of the patch or with your own pictures, or a bad dump. Start again from your original Japanese ROM.");
  else if (gc === "BD5J") say(s, "bad", "This is a changed copy of Duel Masters 2 (CRC32 " + c + "), for example an already translated one. Box 2 needs the original Japanese ROM, CRC32 " + A.dm2_crc + ".");
  else if (gc === "AA9J") say(s, "bad", "This is Duel Masters 1. This page is for Duel Masters 3.");
  else say(s, "bad", "Unknown file (CRC32 " + c + ", " + b.length.toLocaleString("en") + " bytes). " + (box === 1
    ? "Expected the Japanese Duel Masters 3 ROM: Rev 1 (" + A.rev1_crc + ") or Rev 0 (" + A.rev0_crc + "). Other copies (modified, trimmed or bad dumps) can't be patched."
    : "Expected Duel Masters 2 - Kirifuda Shoubu Ver. (Japan), CRC32 " + A.dm2_crc + "."));
  ready();
}
// a box is emptied by its Remove button (box 2) or by a change event without a file (some browsers send one when
// the file dialog is cancelled): its file no longer counts, and a read still running for it is dropped
function clear(box) {
  seq[box]++; picks++; reading[box] = false;
  if (box === 1) { rom3 = null; kind = null; } else rom2 = null;
  $("f" + box).value = ""; say("s" + box, "", "");
  if (!busy) say("r3", "", "");
  ready();
}
$("f1").onchange = e => e.target.files[0] ? pick(e.target.files[0], 1) : clear(1);
$("f2").onchange = e => e.target.files[0] ? pick(e.target.files[0], 2) : clear(2);
$("x2").onclick = () => clear(2);
// browsers keep the chosen files (Firefox also the button's state) when the page is reloaded or shown again
ready();
if (typeof addEventListener === "function") addEventListener("pageshow", () => { for (const n of [1, 2]) { const f = $("f" + n).files[0]; if (f && !reading[n] && !(n === 1 ? rom3 : rom2)) pick(f, n); } });

let lastUrl = null;
$("go").onclick = async () => {
  if (busy || $("go").disabled) return;
  // the job works on the files that are in the boxes now, whatever is picked while it runs
  const src3 = rom3, was = kind, src2 = rom2, at = picks;
  busy = true; ready(); say("r3", "", ""); $("pg").hidden = false; $("pg").value = 0;
  if (lastUrl) { URL.revokeObjectURL(lastUrl); lastUrl = null; }     // the ROM of the run before (16 MB)
  const tick = async v => { $("pg").value = v; await new Promise(r => setTimeout(r)); };
  try {
    let rom = src3;
    if (was === "rev0") { say("s3", "", "Converting Rev 0 to Rev 1..."); await tick(0.05); rom = bpsApply(rom, await gunzip(A.rev0_bps)); }
    if (was === "rev0" || was === "rev1") { say("s3", "", "Applying the English patch..."); await tick(0.15); rom = bpsApply(rom, await gunzip(A.main_bps)); }
    else rom = rom.slice();
    if (crc32(rom) !== A.base_crc) throw new Error("the English ROM does not match (CRC32 " + crc32(rom) + ")");
    let note = "English ROM created";
    if (src2) {
      // only with a Duel Masters 2 ROM: the old cards, old booster packs and ultimate decks, then that ROM's pictures
      say("s3", "", "Adding the old cards, booster packs and ultimate decks..."); await tick(0.25);
      rom = bpsApply(rom, await gunzip(A.extras_bps));
      if (crc32(rom) !== A.main_crc) throw new Error("the old cards did not come out right (CRC32 " + crc32(rom) + ")");
      say("s3", "", "Adding the old card pictures...");
      const n = await addOldCards(rom, src2, v => tick(0.3 + 0.7 * v));
      if (A.packs) addOldPacks(rom, src2);
      const c = crc32(rom);
      if (c !== A.full_crc) throw new Error("the old card pictures did not come out right (CRC32 " + c + ", expected " + A.full_crc + ")");
      note += " with the old cards (" + n + " pictures), booster packs and ultimate decks";
    }
    $("pg").value = 1;
    const url = lastUrl = URL.createObjectURL(new Blob([rom], { type: "application/octet-stream" }));
    const a = document.createElement("a"); a.className = "dl"; a.href = url;
    a.download = "Duel Masters 3 (English).gba"; a.textContent = "Save " + a.download;
    say("r3", "ok", note + ", verified (CRC32 " + crc32(rom) + ")" + (at !== picks ? ", from the files that were chosen when you pressed the button" : "") + ". ");
    $("r3").appendChild(document.createElement("br")); $("r3").appendChild(a);
    a.click();
  } catch (e) { say("r3", "bad", "Failed: " + e.message + ". Nothing was saved."); }
  $("pg").hidden = true;              // the bar belongs to the run only
  busy = false; ready();              // the button and the line above it follow the files that are in the boxes now
};
</script>
</body>
</html>
"""
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
open(out, "w", encoding="utf-8", newline="\n").write(PAGE.replace("__DATA__", json.dumps(D)))
print("patcher page: %s (%d bytes)" % (out, os.path.getsize(out)))
