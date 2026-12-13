"""Shared loader: card DB records (id 1-695) + English card text + names."""
import re, os
B = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_rom = os.path.join(B, "Duel Masters 3 (Japan).gba")      # Rev 0, for REC; NAME and TEXT below work without it
ROM = open(_rom, "rb").read() if os.path.exists(_rom) else b""
REC = lambda i: ROM[0x213E88 + 32 * i: 0x213E88 + 32 * i + 32]
t = open(os.path.join(B, "translation", "zz_cardtext.txt"), encoding="utf-8").read()
H = re.compile(r"^#### ([0-9A-F]{6}):(\d{3})\n((?:(?!#### ).*\n?)*)", re.M)
BASE = {"1DD300": 0, "1E1728": 256, "1E5234": 512}
TEXT = {}
for m in H.finditer(t):
    if m.group(1) in BASE:
        TEXT[BASE[m.group(1)] + int(m.group(2))] = re.sub(r"\n　", " ", m.group(3).strip())
NAME = {}
for b, base in (("1D7BFC", 0), ("1D8980", 256), ("1D9408", 512)):
    txt = open(os.path.join(B, "script_en", "bank_%s.txt" % b), encoding="utf-8").read()
    for m in re.finditer(r"^#### %s:(\d{3}) [^\n]*\n((?:(?!#### ).*\n?)*)" % b, txt, re.M):
        NAME[base + int(m.group(1))] = m.group(2).strip()
