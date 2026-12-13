"""montage.py OUT.png COLS IMG1.png IMG2.png ...  - tile screenshots into one image (pure Python PNG I/O)"""
import sys, zlib, struct

def read_png(path):
    data = open(path, "rb").read(); pos = 8; idat = b""; w = h = 0; ct = 0
    while pos < len(data):
        n = struct.unpack(">I", data[pos:pos + 4])[0]; t = data[pos + 4:pos + 8]; c = data[pos + 8:pos + 8 + n]
        if t == b"IHDR": w, h, bd, ct = struct.unpack(">IIBB", c[:10])
        elif t == b"IDAT": idat += c
        pos += 12 + n
    bpp = {2: 3, 6: 4, 0: 1, 4: 2}[ct]
    raw = zlib.decompress(idat); stride = w * bpp; out = []; prev = bytearray(stride); i = 0
    for _ in range(h):
        f = raw[i]; line = bytearray(raw[i + 1:i + 1 + stride]); i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0; b = prev[x]; cc = prev[x - bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + ((a + b) >> 1)) & 255
            elif f == 4:
                p = a + b - cc; pa, pb, pc = abs(p - a), abs(p - b), abs(p - cc)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else cc)) & 255
        out.append([tuple(line[x * bpp:x * bpp + 3]) if bpp >= 3 else (line[x * bpp],) * 3 for x in range(w)])
        prev = line
    return w, h, out

def write_rgb(path, w, h, rows):
    raw = b"".join(b"\0" + bytes(v for px in r for v in px) for r in rows)
    def ch(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + ch(b"IDAT", zlib.compress(raw, 6)) + ch(b"IEND", b""))

def main():
    out, cols, files = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    imgs = [read_png(f) for f in files]
    w = max(i[0] for i in imgs); h = max(i[1] for i in imgs); gap = 4
    rows_n = (len(imgs) + cols - 1) // cols
    W = cols * w + (cols - 1) * gap; H = rows_n * h + (rows_n - 1) * gap
    canvas = [[(255, 0, 255)] * W for _ in range(H)]
    for k, (iw, ih, px) in enumerate(imgs):
        ox = (k % cols) * (w + gap); oy = (k // cols) * (h + gap)
        for y in range(ih): canvas[oy + y][ox:ox + iw] = px[y]
    write_rgb(out, W, H, canvas)

if __name__ == "__main__":
    main()
