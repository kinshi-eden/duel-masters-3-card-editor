"""todo.py BANK [BANK...] - list entries of the given banks that have Japanese text and are not yet in any
translation/*.txt patch (prints the Japanese entries in script format)."""
import sys, os, re, glob
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T)
sys.stdout.reconfigure(encoding="utf-8")
HDR = re.compile(r"^(#### ([0-9A-F]{6}):(\d{3})(?: .*)?)\n((?:(?!#### ).*\n?)*)", re.M)
done = set()
for f in glob.glob(os.path.join(B, "translation", "*.txt")):
    for m in re.finditer(r"^#### ([0-9A-F]{6}):(\d{3})", open(f, encoding="utf-8").read(), re.M):
        done.add((m.group(1), int(m.group(2))))
n = 0
for b in sys.argv[1:]:
    t = open(os.path.join(B, "script_jp", "bank_%s.txt" % b), encoding="utf-8").read()
    for m in HDR.finditer(t):
        body = m.group(4).rstrip("\n")
        if (m.group(2), int(m.group(3))) in done: continue
        if not re.search(r"[ぁ-んァ-ヶ一-龯]", re.sub(r"<[^>]*>", "", body)) or re.search(r"\[..\]", body): continue
        print(m.group(1)); print(body); n += 1
print("# %d entries to translate" % n, file=sys.stderr)
