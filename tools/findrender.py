import sys,struct,re
d=open(sys.argv[1],'rb').read()
def cmps(imm):
    return [m.start() for m in re.finditer(re.escape(bytes([imm]))+b'[\x28-\x2f]',d) if m.start()%2==0 and m.start()<0x200000]
sets={k:set(x//0x200 for x in cmps(k)) for k in (0xF0,0xFC,0xFF,0xFA,0xFB,0xF8)}
# windows of 0x200 (and neighbours) having F0, FC and FF compares
cand=[]
for w in sets[0xF0]:
    near=lambda k: any(x in sets[k] for x in (w-1,w,w+1))
    sc=sum(near(k) for k in (0xFC,0xFF,0xFA,0xFB,0xF8))
    if sc>=3: cand.append((sc,w*0x200))
cand.sort(reverse=True)
for sc,a in cand[:12]:
    lits=[]
    for o in range(a-0x200,a+0x600,4):
        v=struct.unpack('<I',d[o:o+4])[0]
        if 0x08000000<=v<0x08800000 and (v&3)==0: lits.append(hex(v))
    print(hex(a),'score',sc,'ROM literals nearby:',sorted(set(lits))[:20])
