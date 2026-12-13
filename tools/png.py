import zlib,struct
def write_png(path,w,h,pix):  # pix: bytes, 8-bit gray, row-major
    raw=b''.join(b'\0'+pix[y*w:(y+1)*w] for y in range(h))
    def chunk(t,data): return struct.pack('>I',len(data))+t+data+struct.pack('>I',zlib.crc32(t+data)&0xffffffff)
    open(path,'wb').write(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b''))

def read_png(path):
    """minimal PNG reader (no Pillow; the build runs python -I): returns (w, h, rows, palette) where rows[y][x]
    is a palette index for indexed images (bit depth 1-8) or an (r, g, b, a) tuple for gray / RGB / RGBA (8 bit)"""
    import zlib, struct
    d = open(path, "rb").read(); assert d[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    p = 8; idat = b""; pal = []; trns = b""
    while p < len(d):
        n, t = struct.unpack(">I4s", d[p:p + 8]); c = d[p + 8:p + 8 + n]; p += 12 + n
        if t == b"IHDR": w, h, bd, ct, _, _, il = struct.unpack(">IIBBBBB", c)
        elif t == b"PLTE": pal = [tuple(c[i:i + 3]) for i in range(0, len(c), 3)]
        elif t == b"tRNS": trns = c
        elif t == b"IDAT": idat += c
    assert il == 0, "interlaced PNG not supported"
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ct]
    if ct != 3: assert bd == 8, "only 8-bit gray/RGB/RGBA"
    bpp = max(1, ch * bd // 8); stride = (w * ch * bd + 7) // 8
    raw = zlib.decompress(idat); out = []; prev = bytearray(stride); i = 0
    for y in range(h):
        f = raw[i]; line = bytearray(raw[i + 1:i + 1 + stride]); i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0; b = prev[x]; c2 = prev[x - bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c2), abs(a - c2), abs(a + b - 2 * c2)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c2)) & 255
        prev = line; row = []
        for x in range(w):
            if ct == 3:
                bit = x * bd; v = (line[bit // 8] >> (8 - bd - bit % 8)) & ((1 << bd) - 1); row.append(v)
            elif ct == 0: g = line[x]; row.append((g, g, g, 255))
            elif ct == 4: g = line[2 * x]; row.append((g, g, g, line[2 * x + 1]))
            elif ct == 2: row.append(tuple(line[3 * x:3 * x + 3]) + (255,))
            else: row.append(tuple(line[4 * x:4 * x + 4]))
        out.append(row)
    return w, h, out, pal
