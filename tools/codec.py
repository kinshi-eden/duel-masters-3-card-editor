"""Exact codec for Duel Masters 3 script bytes. decode() output round-trips through encode().
  plain character   canonical glyph (single byte; F0-escaped for codes >= 0xE0; F1-F3 for kanji)
  [xx]              single byte xx shown raw (duplicate/blank glyph, or an unescaped byte >= 0xE0)
  {F0xx}            F0 escape of a code < 0xE0
  {Kxxx}            F1-F3 code whose glyph is blank or a duplicate
  <CMD xx a b ..>   script command E0 xx with its argument bytes (hex); counts in ARGS (from the handlers)
  newline           FA line break;   <wait> + newline = FB (wait for button / next page)
  <nl2> <FC> <FD> <F6> <F7>   other controls
0x00 (full-width space) decodes as U+3000, 0x20 as an ordinary space. ASCII characters without
a table entry (lowercase etc.) encode as their own byte for the English VWF font.
String terminators (FC/FF/F8) are stored separately, not in the text."""
import re
import table as _t
T, K = _t.T, _t.K
# argument byte counts per command (index = byte & 0x3F), read from the handler code (table at ROM 0x202A5C)
ARGS = {0x00: 3, 0x05: 4, 0x06: 6, 0x0D: 2, 0x0E: 2, 0x0F: 2, 0x17: 4, 0x18: 4, 0x19: 6,
        0x25: 10, 0x26: 10, 0x27: 10, 0x28: 10, 0x29: 10, 0x2C: 4,
        0x10: 4, 0x11: 5, 0x2A: 4, 0x2B: 4, 0x2D: 4}
def cmd_len(cmdbyte):
    return 2 + ARGS.get(cmdbyte & 0x3F, 0)
CTRL = {0xF9: "<nl2>", 0xFC: "<FC>", 0xFD: "<FD>", 0xF6: "<F6>", 0xF7: "<F7>"}
CTRL_INV = {v: k for k, v in CTRL.items()}
SKIP = {0x1E, 0x1F, 0x3C, 0x40, 0x5F, 0x60, 0x90, 0x91, 0x92, 0x93, 0x94, 0x95, 0xA0, 0xA1, 0xA2, 0xA3, 0xB0}
CANON = {}
for code in range(0x00, 0xF8):
    c = T.get(code, " ")
    if code in SKIP:
        continue
    CANON.setdefault(c, ("b", code))
for code in sorted(k for k in K if len(K[k]) == 1):
    CANON.setdefault(K[code], ("k", code))
def _canon_b(code):
    return CANON.get(T.get(code)) == ("b", code)
def decode(b):
    s = []; i = 0
    while i < len(b):
        v = b[i]
        if v == 0xE0 and i + 1 < len(b):
            n = cmd_len(b[i + 1])
            s.append("<CMD " + " ".join("%02X" % x for x in b[i + 1:i + n]) + ">"); i += n
        elif v == 0xF0 and i + 1 < len(b):
            x = b[i + 1]
            s.append(T[x] if (x >= 0xE0 and _canon_b(x)) else "{F0%02X}" % x); i += 2
        elif v in (0xF1, 0xF2, 0xF3) and i + 1 < len(b):
            k = ((v - 0xF0) << 8) | b[i + 1]
            c = K.get(k)
            s.append(c if (c and CANON.get(c) == ("k", k)) else "{K%03X}" % k); i += 2
        elif v == 0xFA:
            s.append("\n"); i += 1
        elif v == 0xFB:
            s.append("<wait>\n"); i += 1
        elif v in CTRL:
            s.append(CTRL[v]); i += 1
        elif v < 0xE0 and _canon_b(v):
            s.append(T[v]); i += 1
        else:
            s.append("[%02X]" % v); i += 1
    return "".join(s)
ALIAS = {",": "、", "-": "ー", "…": "‥"}   # English typing conveniences
_TOK = re.compile(r"<CMD ([0-9A-F]{2}(?: [0-9A-F]{2})*)>|<wait>\n?|<nl2>|<FC>|<FD>|<F6>|<F7>|\[([0-9A-F]{2})\]|\{F0([0-9A-F]{2})\}|\{K([0-9A-F]{3})\}|(\n)|(.)", re.S)
def encode(s):
    out = bytearray()
    for m in _TOK.finditer(s):
        t = m.group(0)
        if m.group(1): out += bytes([0xE0] + [int(x, 16) for x in m.group(1).split()])
        elif t.startswith("<wait>"): out.append(0xFB)
        elif t in CTRL_INV: out.append(CTRL_INV[t])
        elif m.group(2): out.append(int(m.group(2), 16))
        elif m.group(3): out += bytes([0xF0, int(m.group(3), 16)])
        elif m.group(4):
            k = int(m.group(4), 16); out += bytes([0xF0 + (k >> 8), k & 0xFF])
        elif m.group(5): out.append(0xFA)
        else:
            ch = ALIAS.get(m.group(6), m.group(6))
            if ch not in CANON:
                if 0x20 <= ord(ch) < 0x7F:      # English: plain ASCII byte (drawn by the VWF font)
                    out.append(ord(ch)); continue
                if ch == "Ü":                 # U-umlaut lives at 0x7F in the English font
                    out.append(0x7F); continue
                raise ValueError("no glyph for %r" % ch)
            kind, code = CANON[ch]
            if kind == "k": out += bytes([0xF0 + (code >> 8), code & 0xFF])
            elif code >= 0xE0: out += bytes([0xF0, code])
            else: out.append(code)
    return bytes(out)
