"""screenscan.py DUMP.bin [ROM] - for a RAM dump (emu_run 'ram'), list per BG layer the LZ tilesets whose
tiles are in its charblock (with the tile offset) and where its tilemap rows come from in the ROM (raw or
LZ); list the LZ sheets found in OBJ VRAM."""
import sys, os, struct, json
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from vramview import layers, VOFF

_BLOCKS = None
def blocks(rom):
    global _BLOCKS
    if _BLOCKS is None:
        idx = json.load(open(os.path.join(B, "build", "lz_index.json")))
        _BLOCKS = {}
        for a in idx:
            r = lz77(rom, a)
            if r and len(r[0]) >= 64: _BLOCKS[a] = r[0]
    return _BLOCKS

def tilesets(V, base, size, rom, minmatch=8):
    """LZ blocks whose tiles appear in VRAM [base, base+size): (addr, vram tile offset, matched tiles)"""
    out = []
    reg = V[base:base + size]
    for a, d in blocks(rom).items():
        if len(d) % 32: continue
        nt = len(d) // 32
        # try to anchor on a distinctive tile
        cand = [t for t in range(min(nt, 64)) if len(set(d[t * 32:t * 32 + 32])) > 3]
        if not cand: continue
        t0 = cand[0]; tile = d[t0 * 32:t0 * 32 + 32]
        i = reg.find(tile)
        while i >= 0:
            if i % 32 == 0:
                off = i // 32 - t0
                n = sum(1 for t in range(nt) if 0 <= (off + t) * 32 < len(reg) and reg[(off + t) * 32:(off + t) * 32 + 32] == d[t * 32:t * 32 + 32])
                if n >= min(minmatch, nt): out.append((a, off, n, nt)); break
            i = reg.find(tile, i + 1)
    return out

def mapsource(V, L, rom):
    w = 64 if L["size"] & 1 else 32
    out = {}
    for row in range(32):
        seg = V[L["sb"] + row * 64:L["sb"] + row * 64 + 60]
        vals = struct.unpack("<30H", seg)
        if len(set(vals)) < 6: continue
        i = rom.find(seg)
        if i >= 0: out.setdefault(("raw", i - row * 60), []).append(row); continue
        for a, d in blocks(rom).items():
            o = d.find(seg)
            if o >= 0: out.setdefault((hex(a), o - row * 60), []).append(row); break
    return out

def main():
    d = open(sys.argv[1], "rb").read(); V = d[VOFF:VOFF + 0x18000]
    rom = open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(B, "Duel Masters 3.gba"), "rb").read()
    for L in layers(d):
        if not L["on"]: continue
        print("BG%d cb %04X sb %04X size %d" % (L["bg"], L["cb"], L["sb"], L["size"]))
        for a, off, n, nt in tilesets(V, L["cb"], 0x8000 if L["cb"] < 0x8000 else 0x10000 - L["cb"], rom):
            print("   tiles LZ 0x%X at tile %d (%d/%d)" % (a, off, n, nt))
        for (src, base), rows in mapsource(V, L, rom).items():
            print("   map rows %s from %s %s" % (rows, src, hex(base) if isinstance(base, int) else base))
    print("OBJ")
    for a, off, n, nt in tilesets(V, 0x10000, 0x8000, rom):
        print("   sheet LZ 0x%X at OBJ tile %d (%d/%d)" % (a, off, n, nt))

if __name__ == "__main__":
    main()
