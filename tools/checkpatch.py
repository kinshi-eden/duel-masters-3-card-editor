"""checkpatch.py PATCHFILE [...] - check translation patches against the Japanese script:
 - every entry id exists; <CMD ..> tags identical and in the same order as the Japanese
 - at least as many <wait> page breaks as the Japanese (extra pages are fine)
 - lines at most 228 px wide (VWF widths; <CMD 0A> = player name counted as 72 px)
 - at most 2 text lines per page (pages end at <wait>)
Prints problems; exit code 1 if any."""
import sys, os, re, json
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T)
sys.path.insert(0, T)
from insert import line_widths
HDR = re.compile(r"^#### ([0-9A-F]{6}):(\d{3})(?: .*)?$", re.M)

def entries(text):
    ms = list(HDR.finditer(text)); out = {}
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        out[(m.group(1), int(m.group(2)))] = text[m.end() + 1:end].rstrip("\n")
    return out

def main():
    bad = 0
    for f in sys.argv[1:]:
        pt = entries(open(f, encoding="utf-8").read())
        jpcache = {}
        for (bank, idx), en in pt.items():
            if bank not in jpcache:
                p = os.path.join(B, "script_jp", "bank_%s.txt" % bank)
                jpcache[bank] = entries(open(p, encoding="utf-8").read()) if os.path.exists(p) else {}
            jp = jpcache[bank].get((bank, idx))
            where = "%s:%03d" % (bank, idx)
            if jp is None: print(where, "no such entry"); bad += 1; continue
            if re.findall(r"<CMD [^>]*>", jp) != re.findall(r"<CMD [^>]*>", en):
                print(where, "CMD tags differ:", re.findall(r"<CMD [^>]*>", jp), "vs", re.findall(r"<CMD [^>]*>", en)); bad += 1
            if en.count("<wait>") < jp.count("<wait>"):
                print(where, "<wait> count %d (Japanese %d)" % (en.count("<wait>"), jp.count("<wait>"))); bad += 1
            plain = re.sub(r"\{@\d*\}", "", en)
            for w in line_widths(plain):
                if w > 228: print(where, "line %d px > 228:" % w, en.replace("\n", " / ")[:90]); bad += 1; break
            for page in re.split(r"<wait>\n?", en):
                n = len([l for l in page.split("\n") if re.sub(r"<[^>]*>|\{@\d*\}", "", l).strip()])
                if n > 2: print(where, "page with %d lines:" % n, page.replace("\n", " / ")[:90]); bad += 1
        print("%s: %d entries checked" % (f, len(pt)))
    print("problems:", bad)
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
