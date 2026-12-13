import sys,os,json
sys.path.insert(0,os.path.dirname(os.path.abspath(sys.argv[0])))
from lzscan_lib import lz10
d=open(sys.argv[1],'rb').read()
pc=[bin(i).count('1') for i in range(256)]
def score(b,s):
    n=len(b)
    if n<512: return None
    z=sum(1 for x in b if x==0)/n
    nz=[x for x in b if x]
    if not nz: return None
    bits=sum(pc[x] for x in nz)/len(nz)
    tot=sum(pc[b[i]] for i in range(n-s)); 
    if tot==0: return None
    coh=sum(pc[b[i]&b[i+s]] for i in range(n-s))/tot
    return z,bits,coh
res=[]
W=0x800
for o in range(0,len(d),W):
    b=d[o:o+W]
    for s in (1,2):
        r=score(b,s)
        if r and 0.25<r[0]<0.8 and 1.5<r[1]<5 and r[2]>0.55: res.append(('raw',o,s,)+r)
blocks=json.load(open(sys.argv[2]))
for off,sz,cl in blocks:
    out=lz10(d,off)[0]
    for s in (1,2):
        r=score(out[:0x4000],s)
        if r and 0.25<r[0]<0.8 and 1.5<r[1]<5 and r[2]>0.55: res.append(('lz',off,s,)+r+(sz,))
res.sort(key=lambda r:-r[5])
for r in res[:40]: print(r[0],hex(r[1]),'stride',r[2],'zero%.2f bits%.2f coh%.2f'%r[3:6], r[6:] )
print(len(res),'candidates')
