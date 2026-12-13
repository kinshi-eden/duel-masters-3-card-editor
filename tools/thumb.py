"""Minimal Thumb (ARMv4T) disassembler. thumb.py ROM START END"""
import sys,struct
R=['r0','r1','r2','r3','r4','r5','r6','r7','r8','r9','r10','r11','r12','sp','lr','pc']
def dis(d,a):
    h=struct.unpack('<H',d[a:a+2])[0]; op=h>>13
    if h>>11==3:
        o=(h>>9)&3; rn=(h>>6)&7; rs=(h>>3)&7; rd=h&7
        return ['add','sub','add','sub'][o]+f" {R[rd]},{R[rs]},"+(f"#{rn}" if o>=2 else R[rn]),2
    if op==0:
        o=(h>>11)&3; return f"{['lsl','lsr','asr'][o]} {R[h&7]},{R[(h>>3)&7]},#{(h>>6)&31}",2
    if op==1:
        o=(h>>11)&3; return f"{['mov','cmp','add','sub'][o]} {R[(h>>8)&7]},#0x{h&0xff:X}",2
    if h>>10==0x10:
        o=(h>>6)&15; ops=['and','eor','lsl','lsr','asr','adc','sbc','ror','tst','neg','cmp','cmn','orr','mul','bic','mvn']
        return f"{ops[o]} {R[h&7]},{R[(h>>3)&7]}",2
    if h>>10==0x11:
        o=(h>>8)&3; rd=(h&7)|((h>>4)&8); rs=(h>>3)&15
        return (f"{['add','cmp','mov'][o]} {R[rd]},{R[rs]}" if o<3 else f"bx {R[rs]}"),2
    if h>>11==9:
        off=(h&0xff)*4; addr=((a+4)&~3)+off; v=struct.unpack('<I',d[addr:addr+4])[0]
        return f"ldr {R[(h>>8)&7]},=0x{v:08X}  ; [{addr:X}]",2
    if h>>12==5:
        o=(h>>9)&7; ops=['str','strh','strb','ldrsb','ldr','ldrh','ldrb','ldrsh']
        return f"{ops[o]} {R[h&7]},[{R[(h>>3)&7]},{R[(h>>6)&7]}]",2
    if h>>13==3:
        b=(h>>12)&1; l=(h>>11)&1; off=((h>>6)&31)*(1 if b else 4)
        return f"{'ldr' if l else 'str'}{'b' if b else ''} {R[h&7]},[{R[(h>>3)&7]},#0x{off:X}]",2
    if h>>12==8:
        l=(h>>11)&1; return f"{'ldrh' if l else 'strh'} {R[h&7]},[{R[(h>>3)&7]},#0x{((h>>6)&31)*2:X}]",2
    if h>>12==9:
        l=(h>>11)&1; return f"{'ldr' if l else 'str'} {R[(h>>8)&7]},[sp,#0x{(h&0xff)*4:X}]",2
    if h>>12==10:
        return f"add {R[(h>>8)&7]},{'sp' if h&0x800 else 'pc'},#0x{(h&0xff)*4:X}",2
    if h>>8==0xB0:
        return f"{'sub' if h&0x80 else 'add'} sp,#0x{(h&0x7f)*4:X}",2
    if h>>12==11 and ((h>>9)&3)==2:
        regs=[R[i] for i in range(8) if h&(1<<i)]
        if h&0x100: regs.append('pc' if h&0x800 else 'lr')
        return f"{'pop' if h&0x800 else 'push'} {{{','.join(regs)}}}",2
    if h>>12==12:
        return f"{'ldmia' if h&0x800 else 'stmia'} {R[(h>>8)&7]}!,{{{','.join(R[i] for i in range(8) if h&(1<<i))}}}",2
    if h>>12==13:
        c=(h>>8)&15
        if c==15: return f"swi 0x{h&0xff:X}",2
        off=h&0xff; off=off-256 if off&0x80 else off
        return f"b{['eq','ne','cs','cc','mi','pl','vs','vc','hi','ls','ge','lt','gt','le','al','??'][c]} 0x{a+4+off*2:X}",2
    if h>>11==0x1C:
        off=h&0x7ff; off=off-2048 if off&0x400 else off; return f"b 0x{a+4+off*2:X}",2
    if h>>11==0x1E:
        h2=struct.unpack('<H',d[a+2:a+4])[0]
        if h2>>11==0x1F:
            off=((h&0x7ff)<<12)|((h2&0x7ff)<<1)
            if off&0x400000: off-=0x800000
            return f"bl 0x{a+4+off:X}",4
    return f".hword 0x{h:04X}",2
if __name__=='__main__':
    d=open(sys.argv[1],'rb').read(); a=int(sys.argv[2],16); e=int(sys.argv[3],16)
    while a<e:
        s,n=dis(d,a); print(f"{a:06X}: {s}"); a+=n
