"""lzscan.py ROM DUMP.bin OUT.json - decompress every plausible GBA LZ77 (0x10) block in the ROM and report
which ones contain the given VRAM tiles (BG1 char base 0x8000 in an emu_run 'ram' dump)."""
import sys, os, struct, json
def lz77(rom, a, limit=0x20000):
    if rom[a] != 0x10: return None
    n = rom[a+1] | rom[a+2] << 8 | rom[a+3] << 16
    if n < 32 or n > limit or n % 4: return None
    out = bytearray(); p = a + 4
    try:
        while len(out) < n:
            flags = rom[p]; p += 1
            for k in range(8):
                if len(out) >= n: break
                if flags & (0x80 >> k):
                    b1, b2 = rom[p], rom[p+1]; p += 2
                    ln = (b1 >> 4) + 3; disp = ((b1 & 15) << 8 | b2) + 1
                    if disp > len(out): return None
                    if disp >= ln: e = len(out) - disp; out += out[e:e + ln]
                    else: out += (bytes(out[-disp:]) * (ln // disp + 1))[:ln]
                else: out.append(rom[p]); p += 1
    except IndexError: return None
    return bytes(out[:n]), p - a
def index(rom, path):
    """addresses of all plausible LZ77 blocks (cached in path)"""
    if os.path.exists(path): return json.load(open(path))
    out = [a for a in range(0, len(rom) - 4, 4) if rom[a] == 0x10 and lz77(rom, a)]
    json.dump(out, open(path, "w")); return out

if __name__ == "__main__":
    # lzscan.py ROM DUMP.bin OUT.json [CHARBASE_HEX TMIN_HEX TMAX_HEX]
    rom = open(sys.argv[1], "rb").read(); d = open(sys.argv[2], "rb").read(); V = d[0x48000:0x60000]
    cb, tmin, tmax = (int(x, 16) for x in sys.argv[4:7]) if len(sys.argv) > 6 else (0x8000, 0x100, 0x208)
    want = {}
    for t in range(tmin, tmax):
        b = V[cb + t*32: cb + t*32 + 32]
        if len(b) == 32 and len(set(b)) > 3: want[t] = b
    found = {}
    idx = index(rom, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "lz_index.json"))
    for a in idx:
        data, clen = lz77(rom, a)
        hits = [t for t, b in want.items() if data.find(b) >= 0 and data.find(b) % 32 == 0]
        if hits: found[hex(a)] = {"size": len(data), "clen": clen, "tiles": hits[:400], "n": len(hits)}
    json.dump(found, open(sys.argv[3], "w"), indent=0)
    print(len(want), "tiles wanted")
    for a, v in sorted(found.items(), key=lambda x: -x[1]["n"])[:12]: print(a, v["size"], v["clen"], v["n"], [hex(t) for t in v["tiles"][:10]])
