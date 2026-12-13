"""maptrace.py ROM TRACEFILE - map traced text pointers to bank entries"""
import sys, os, json, struct, bisect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strtables import raw_string
sys.stdout.reconfigure(encoding="utf-8")
d = open(sys.argv[1], "rb").read()
meta = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "script_jp", "banks.json")))
spans = []
for m in meta:
    for k in range(m["count"]):
        p = struct.unpack("<I", d[m["table"] + 4 * k:m["table"] + 4 * k + 4])[0] - 0x08000000
        b, _ = raw_string(d, p)
        spans.append((p, p + len(b) + 1, "%06X:%03d" % (m["table"], k)))
spans.sort()
starts = [s[0] for s in spans]
from collections import Counter
hits = Counter(); order = []
for line in open(sys.argv[2]):
    a = int(line, 16) - 0x08000000
    i = bisect.bisect_right(starts, a - 1) - 1
    while i >= 0 and not (spans[i][0] <= a - 1 < spans[i][1]): i -= 1
    key = spans[i][2] if i >= 0 else "?%06X" % a
    if key not in hits: order.append(key)
    hits[key] += 1
banks = Counter(k.split(":")[0] for k in order)
print("banks used:", dict(banks))
print("entries in order:", " ".join(order))
