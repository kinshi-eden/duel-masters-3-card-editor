def lz10(d,off):
    size=d[off+1]|d[off+2]<<8|d[off+3]<<16
    if size<32 or size>0x80000: return None
    out=bytearray(); i=off+4
    try:
        while len(out)<size:
            flags=d[i]; i+=1
            for b in range(8):
                if len(out)>=size: break
                if flags&(0x80>>b):
                    x=d[i]<<8|d[i+1]; i+=2
                    n=(x>>12)+3; disp=(x&0xFFF)+1
                    if disp>len(out): return None
                    for _ in range(n): out.append(out[-disp])
                else:
                    out.append(d[i]); i+=1
        if len(out)!=size: return None
        return bytes(out[:size]), i-off
    except IndexError: return None
