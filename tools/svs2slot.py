"""svs2slot.py IN.svs OUT.ss : UO gpSP kai savestate (PSP) -> mGBA savestate, with the PSP screen as thumbnail.
Copies IO, palette, OAM, VRAM, IWRAM, EWRAM, r0-r15/CPSR and only sp/lr of the IRQ/SVC banks (copying more
crashes). Templates: psp/mgba_ss4.bin (raw mGBA state) and psp/ss4_wrapper.ss (chunk wrapper, extdata).
Install as build/DM3_EN.ssN = mGBA slot N. A state saved inside a BIOS call (pc < 0x4000) resets in mGBA;
PSP slot 4 (inside CpuFastSet) was fixed by hand, see NOTES.md."""
import sys, os, struct, zlib, io
from PIL import Image
S = os.path.dirname(os.path.abspath(__file__))
src, out = sys.argv[1:3]
svs = open(src, "rb").read()
st = bytearray(open(os.path.join(S, "psp", "mgba_ss4.bin"), "rb").read())
st[0x400:0x800] = svs[0x738B3:0x73CB3]; st[0x800:0xC00] = svs[0x734B3:0x738B3]; st[0xC00:0x1000] = svs[0x730B3:0x734B3]
st[0x1000:0x19000] = svs[0x5B0B3:0x730B3]; st[0x19000:0x21000] = svs[0x130B3:0x1B0B3]; st[0x21000:0x61000] = svs[0x1B0B3:0x5B0B3]
regs = struct.unpack_from("<16I", svs, 0x12C10); struct.pack_into("<16I", st, 0x20, *regs)
struct.pack_into("<I", st, 0x60, struct.unpack_from("<I", svs, 0x12C60)[0])
for bank, a in ((2, 0x12D44), (3, 0x12D7C)):
    r = struct.unpack_from("<7I", svs, a); struct.pack_into("<II", st, 0x70 + bank * 28 + 20, r[5], r[6])
px = struct.unpack_from("<%dH" % (240 * 160), svs, 8)
img = Image.new("RGB", (240, 160)); img.putdata([((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3) for c in px])
b = io.BytesIO(); img.save(b, "PNG"); png = b.getvalue()

def chunks(d):
    p = 8
    while p < len(d):
        n, t = struct.unpack(">I4s", d[p:p + 8]); yield t, d[p + 8:p + 8 + n]; p += 12 + n

def chunk(t, c): return struct.pack(">I", len(c)) + t + c + struct.pack(">I", zlib.crc32(t + c) & 0xffffffff)

o = png[:8]
for t, c in chunks(png):
    if t in (b"IHDR", b"IDAT"): o += chunk(t, c)
for t, c in chunks(open(os.path.join(S, "psp", "ss4_wrapper.ss"), "rb").read()):
    if t == b"gbAs": o += chunk(t, zlib.compress(bytes(st)))
    elif t == b"gbAx": o += chunk(t, c)
o += chunk(b"IEND", b"")
open(out, "wb").write(o)
print(out, "pc=%08X" % regs[15], "(inside a BIOS call: resets in mGBA)" if regs[15] < 0x4000 else "")
