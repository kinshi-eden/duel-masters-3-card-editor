import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(sys.argv[0])))
from codec import decode
sys.stdout.reconfigure(encoding='utf-8')
d=open(sys.argv[1],'rb').read()
for spec in sys.argv[2:]:
    a,n=spec.split(':'); a=int(a,16); n=int(n)
    print("=== 0x%X"%a); print(decode(d[a:a+n]))
