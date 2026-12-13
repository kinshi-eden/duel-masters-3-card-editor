"""bps_any.py SOURCE TARGET OUT.bps
BPS encoder that also finds data that moved: besides SourceRead (same bytes at the same place) it uses SourceCopy
for target data found anywhere in the source (16-byte blocks indexed at every 4th source offset), TargetCopy for
runs of one byte and TargetRead for the rest. Used for the patch from Duel Masters 3 Rev 0 to the English ROM:
Rev 1 (the translation's base) changed code early in the ROM, so most later data sits a few bytes further on."""
import sys, struct, zlib

K = 16

def num(n):
    o = bytearray()
    while True:
        x = n & 0x7F; n >>= 7
        if n == 0: o.append(0x80 | x); return bytes(o)
        o.append(x); n -= 1

def common(a, i, b, j, limit):
    """length of the common prefix of a[i:] and b[j:], at most limit"""
    n = 0; step = 4096
    while n < limit:
        s = min(step, limit - n)
        if a[i + n:i + n + s] == b[j + n:j + n + s]: n += s; step *= 2
        elif s == 1: break
        else: step = max(1, s // 2)
    return n

def encode(src, dst):
    idx = {}
    for p in range(0, len(src) - K + 1, 4):
        k = src[p:p + K]
        if k.count(k[0]) == K: continue           # one repeated byte: TargetCopy does these
        idx.setdefault(k, p)
    out = bytearray(b"BPS1") + num(len(src)) + num(len(dst)) + num(0)
    n = len(dst); t = 0; sp = 0; tp = 0; lit = -1; delta = None
    def flush(end):
        nonlocal out, tp, lit
        k = lit
        while k < end:
            r = k
            while r < end and dst[r] == dst[k]: r += 1
            if r - k >= 16:
                out += num((0 << 2) | 1) + dst[k:k + 1]
                off = k - tp; tp = k + (r - k - 1)
                out += num(((r - k - 2) << 2) | 3) + num((abs(off) << 1) | (off < 0)); k = r
            else:
                e = k
                while e < end:
                    r2 = e
                    while r2 < end and dst[r2] == dst[e]: r2 += 1
                    if r2 - e >= 16: break
                    e = r2
                out += num(((e - k - 1) << 2) | 1) + dst[k:e]; k = e
        lit = -1
    while t < n:
        # 1. same place in the source
        L = common(src, t, dst, t, min(len(src), n) - t) if t < len(src) else 0
        if L >= 4 or (L and lit < 0 and L == n - t):
            if lit >= 0: flush(t)
            out += num(((L - 1) << 2) | 0); t += L; continue
        # 2. somewhere else in the source: the last shift first, then the index
        best, bs = 0, 0
        if delta is not None and 0 <= t + delta < len(src):
            best = common(src, t + delta, dst, t, min(len(src) - t - delta, n - t)); bs = t + delta
        if best < K:
            for j in range(4):
                p = idx.get(bytes(dst[t + j:t + j + K]))
                if p is None or p - j < 0: continue
                l = common(src, p - j, dst, t, min(len(src) - p + j, n - t))
                if l > best: best, bs = l, p - j
        if best >= 8:
            if lit >= 0: flush(t)
            off = bs - sp
            out += num(((best - 1) << 2) | 2) + num((abs(off) << 1) | (off < 0))
            sp = bs + best; delta = bs - t; t += best; continue
        if lit < 0: lit = t
        t += 1
    if lit >= 0: flush(n)
    out += struct.pack("<III", zlib.crc32(src) & 0xffffffff, zlib.crc32(dst) & 0xffffffff, 0)
    out[-4:] = struct.pack("<I", zlib.crc32(bytes(out[:-4])) & 0xffffffff)
    return bytes(out)

def apply(src, p):
    """BPS decoder (all four commands), used to check every patch this script writes"""
    def rd(i):
        d, s = 0, 1
        while True:
            x = p[i]; i += 1; d += (x & 0x7f) * s
            if x & 0x80: return d, i
            s <<= 7; d += s
    assert p[:4] == b"BPS1"; i = 4
    ss, i = rd(i); ts, i = rd(i); ms, i = rd(i); i += ms
    out = bytearray(ts); o = sr = tr = 0; end = len(p) - 12
    while i < end:
        d, i = rd(i); cmd, ln = d & 3, (d >> 2) + 1
        if cmd == 0: out[o:o + ln] = src[o:o + ln]; o += ln
        elif cmd == 1: out[o:o + ln] = p[i:i + ln]; i += ln; o += ln
        else:
            v, i = rd(i); v = -(v >> 1) if v & 1 else v >> 1
            if cmd == 2: sr += v; out[o:o + ln] = src[sr:sr + ln]; sr += ln; o += ln
            else:
                tr += v
                for _ in range(ln): out[o] = out[tr]; o += 1; tr += 1
    return bytes(out)

if __name__ == "__main__":
    src = open(sys.argv[1], "rb").read(); dst = open(sys.argv[2], "rb").read()
    p = encode(src, dst)
    assert apply(src, p) == dst, "patch check failed"
    open(sys.argv[3], "wb").write(p)
    print("%s: %d bytes (checked)" % (sys.argv[3], len(p)))
