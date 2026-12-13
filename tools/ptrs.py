import sys,struct
from collections import Counter
d=open(sys.argv[1],'rb').read()
# find where kana-heavy text lives: score 4KB blocks by fraction of bytes in 0x61-0x8E / 0xB1-0xDD / F0-F3
blk=0x1000; rows=[]
for o in range(0,len(d),blk):
    b=d[o:o+blk]
    kana=sum(1 for x in b if 0x61<=x<=0x8E or 0xB1<=x<=0xDD)
    ctrl=sum(1 for x in b if x>=0xF0)
    rows.append((o,kana/blk,ctrl/blk))
txt=[r for r in rows if r[1]>0.35 and r[2]>0.03]
# merge into ranges
ranges=[]
for o,k,c in txt:
    if ranges and o-ranges[-1][1]<=blk: ranges[-1][1]=o+blk
    else: ranges.append([o,o+blk])
tot=0
for a,b in ranges:
    tot+=b-a; print("text-like 0x%06X-0x%06X (%d KB)"%(a,b,(b-a)//1024))
print("total text-like KB", tot//1024)
# pointers into those ranges
words=struct.unpack('<%dI'%(len(d)//4),d)
cnt=Counter()
for i,w in enumerate(words):
    if 0x08000000<=w<0x08000000+len(d):
        t=w-0x08000000
        for a,b in ranges:
            if a<=t<b: cnt[(i*4)//0x10000]+=1
print("pointer tables (64KB bins holding pointers into text):", [(hex(k*0x10000),v) for k,v in cnt.most_common(8)])
