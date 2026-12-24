"""merge.py PATCHFILE [PATCHFILE ...]
Applies translation patches to script_en/. A patch file holds entries in the script format, but the
header only needs the id:   #### 1EFF7C:008   followed by the English text (same tags as the Japanese).
Banks that don't exist yet in script_en/ are copied from script_jp/ first. Prints a warning when the
CMD tags of an entry differ from the Japanese original (order and values must stay the same)."""
import sys, os, re, json
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JP, EN = os.path.join(B, "script_jp"), os.path.join(B, "script_en")
HDR = re.compile(r"^#### ([0-9A-F]{6}):(\d{3})(?: .*)?$", re.M)

_WF = os.path.join(B, "build", "en_widths.json")
if not os.path.exists(_WF): raise SystemExit("build/en_widths.json is missing: run build.py once first, it makes the font width tables")
W = {int(k, 16): v for k, v in json.load(open(_WF)).items()}

def place(body):
    """{@N} pads with full-width (12 px) and normal (4 px) spaces up to pixel N of the current line"""
    out = []
    for line in body.split("\n"):
        # choice menus: <CMD 05/17/18/25..29 x1 y1 x2 y2 ...> draws a cursor at column x (8 px units) that wipes
        # 16 px; the n-th {@...} on that line is moved to x_n*8 + 16 so option words never touch the cursor
        ch = re.search(r"<CMD (?:05|06|17|18|19|25|26|27|28|29|2A|2B|2C|2D) ((?:[0-9A-F]{2} ?)+)>\s*$", line)
        if ch:
            xs = [int(v, 16) for v in ch.group(1).split()][0::2]
            it = iter(xs)
            line = re.sub(r"\{@\d*\}", lambda m: "{@%d}" % (next(it, 0) * 8 + 16), line)
        c = re.match(r"\{\^(\d+)\}(.*)$", line)          # {^N}text : centre text within N px
        if c:
            w = sum(12 if ch == "　" else W.get(ord(ch), 12)
                    for ch in re.sub(r"\{K[0-9A-F]{3}\}|\{F0[0-9A-F]{2}\}", "　", re.sub(r"<[^>]*>|\{@\d*\}", "", c.group(2))))
            line = "{@%d}%s" % (max(0, (int(c.group(1)) - w) // 2), c.group(2))
        res = ""; x = 0
        for part in re.split(r"(\{@\d*\}|<[^>]*>)", line):
            m = re.match(r"\{@(\d+)\}$", part)
            if m:
                gap = int(m.group(1)) - x
                if gap < 0: print("WARNING {@%s} is %d px too far left" % (m.group(1), -gap)); gap = 0
                res += "　" * (gap // 12) + " " * ((gap % 12) // 4); x += gap // 12 * 12 + (gap % 12) // 4 * 4
            else:
                res += part
                if not part.startswith("<"):
                    x += sum(12 if c == "　" else W.get(ord(c), 12)
                             for c in re.sub(r"\{K[0-9A-F]{3}\}|\{F0[0-9A-F]{2}\}", "　", part))
        out.append(res)
    return "\n".join(out)

def entries(text):
    ms = list(HDR.finditer(text)); out = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        out.append((m.group(1), int(m.group(2)), m.start(), m.end(), end, text[m.end() + 1:end].rstrip("\n")))
    return out

def main():
    # Always rebuilds script_en/ from script_jp/ + every patch in translation/ (sorted), or the files given.
    os.makedirs(EN, exist_ok=True)
    TR = os.path.join(B, "translation")
    files = sys.argv[1:] or sorted(os.path.join(TR, f) for f in os.listdir(TR) if f.endswith(".txt"))
    patches = {}
    for pf in files:
        for bank, idx, _, _, _, body in entries(open(pf, encoding="utf-8").read()):
            patches.setdefault(bank, {})[idx] = place(body)
    # translation memory: an untranslated entry whose Japanese is identical to a translated one gets the same
    # English (in any bank). Explicit patches always win.
    jp_all = {}
    for f in os.listdir(JP):
        if f.startswith("bank_") and f.endswith(".txt"):
            jp_all[f[5:11]] = {idx: body for _, idx, _, _, _, body in entries(open(os.path.join(JP, f), encoding="utf-8").read())}
    memory = {}
    for bank, items in patches.items():
        for idx, en in items.items():
            jp = jp_all.get(bank, {}).get(idx)
            if jp and len(jp) > 3: memory.setdefault(jp, en)
    tm = 0
    for bank, ents in jp_all.items():
        for idx, jp in ents.items():
            if jp in memory and idx not in patches.get(bank, {}):
                patches.setdefault(bank, {})[idx] = memory[jp]; tm += 1
    print("translation memory filled %d entries" % tm)
    for f in os.listdir(EN):
        if f.startswith("bank_") and f[5:11] not in patches: os.remove(os.path.join(EN, f))
    for bank, items in patches.items():
        fn = "bank_%s.txt" % bank
        src = os.path.join(JP, fn)
        text = open(src, encoding="utf-8").read()
        jp = {idx: body for _, idx, _, _, _, body in entries(open(os.path.join(JP, fn), encoding="utf-8").read())}
        out = []; last = 0; done = 0
        for b, idx, s, he, e, body in entries(text):
            if idx in items:
                cj = re.findall(r"<CMD [^>]*>", jp[idx]); ce = re.findall(r"<CMD [^>]*>", items[idx])
                if [c for c in cj if c != "<CMD 0A>"] != [c for c in ce if c != "<CMD 0A>"]:
                    print("WARNING %s:%03d command tags differ:\n  jp %s\n  en %s" % (bank, idx, cj, ce))
                out.append(text[last:he + 1]); out.append(items[idx] + "\n"); last = e; done += 1
        out.append(text[last:])
        open(os.path.join(EN, fn), "w", encoding="utf-8").write("".join(out))
        print("%s: %d entries merged" % (fn, done))

if __name__ == "__main__":
    main()
