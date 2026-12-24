"""extract.py ROM OUTDIR
Finds every string bank (pointer table whose entries point at strings) in the text area and
writes one UTF-8 script file per bank plus banks.json describing them.
Script format (one entry per string):
  #### <bank-hex>:<index> @<string-offset-hex> term=<terminator-hex>
  <decoded text>          (see codec.py: FA = newline, FB = <wait>+newline)
"""
import sys,os,struct,json,zlib
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from codec import decode
from strtables import raw_string
d=open(sys.argv[1],'rb').read(); out=sys.argv[2]
if len(d)==0x800000 and zlib.crc32(d)!=0xD2B9CFB6:     # (a translated ROM, 16 MB, may be read as well)
    raise SystemExit(sys.argv[1]+" is not the Japanese Rev 1 ROM (8,388,608 bytes, CRC32 D2B9CFB6)")
os.makedirs(out,exist_ok=True)
LO,HI=0x1A7000,0x210000
W=struct.unpack('<%dI'%(len(d)//4),d)
NEW_LO=0x7B6000  # inserted (translated) strings live here and above
def isptr(w): return 0x08000000+LO<=w<0x08000000+HI or 0x08000000+NEW_LO<=w<0x0A000000
banks=[]; i=LO//4
while i<HI//4:
    if isptr(W[i]):
        j=i
        while j<HI//4 and isptr(W[j]): j+=1
        n=j-i
        if n>=4:
            tgt=[W[k]-0x08000000 for k in range(i,j)]
            # every target must start a decodable string that ends before the table
            ok=all(t<i*4 or t>=NEW_LO for t in tgt) and any(t<i*4 for t in tgt)
            if ok: banks.append((i*4,tgt))
        i=j
    else: i+=1
# banks listed in the master table (0x20294C) are always included with their exact extent
from strtables import tables as master_tables
for addr, tgt in master_tables(d):
    if tgt and addr not in {a for a, _ in banks}:
        banks = [(a, t) for a, t in banks if not (addr <= a < addr + 4 * len(tgt))]
        banks.append((addr, tgt))
banks.sort()
meta=[]; total=0; seen=set()
for addr,tgt in banks:
    lines=[]
    for k,p in enumerate(tgt):
        b,term=raw_string(d,p)
        lines.append("#### %06X:%03d @%06X term=%02X\n%s\n"%(addr,k,p,term,decode(b)))
        seen.add(p)
    open(os.path.join(out,"bank_%06X.txt"%addr),"w",encoding="utf-8").write("".join(lines))
    meta.append({"table":addr,"count":len(tgt),"min":min(tgt),"max":max(tgt)})
    total+=len(tgt)
json.dump(meta,open(os.path.join(out,"banks.json"),"w"),indent=1)
print("banks",len(banks),"strings",total,"unique string offsets",len(seen))
