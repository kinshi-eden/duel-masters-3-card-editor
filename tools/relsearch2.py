import sys,re,struct
sys.stdout.reconfigure(encoding='utf-8')
d=open(sys.argv[1],'rb').read()
G="あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん"
words=sys.argv[2:]
delta8=bytes(((d[i+1]-d[i])&0xFF) for i in range(len(d)-1))
arrs={}
for off in (0,1):
    for fmt in '<>':
        n=(len(d)-off)//2; a=struct.unpack(fmt+'%dH'%n,d[off:off+n*2])
        arrs[(off,fmt)]=(a,b''.join(struct.pack('<H',(a[i+1]-a[i])&0xFFFF) for i in range(len(a)-1)))
for w in words:
    c=[G.index(ch) for ch in w]
    p8=bytes(((c[k+1]-c[k])&0xFF) for k in range(len(c)-1))
    hs=[m.start() for m in re.finditer(re.escape(p8),delta8)]
    from collections import Counter
    if hs: print(w,'8bit',len(hs),Counter(d[h]-c[0] for h in hs).most_common(4),[hex(h) for h in hs[:5]])
    p16=b''.join(struct.pack('<H',(c[k+1]-c[k])&0xFFFF) for k in range(len(c)-1))
    for (off,fmt),(a,dl) in arrs.items():
        hs=[m.start() for m in re.finditer(re.escape(p16),dl) if m.start()%2==0]
        if hs: print(w,'16',fmt,off,len(hs),Counter(hex(a[h//2]-c[0]) for h in hs).most_common(4),[hex(off+h) for h in hs[:5]])
