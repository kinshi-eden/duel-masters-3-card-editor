"""gdbwatch.py ROM STATE ADDR[,ADDR...] [--read] [--hits N] [--script LUA]
Starts mGBA (dev build, muted, minimized) with its GDB stub, loads STATE, sets write (or read) watchpoints
and prints the registers (r0-r15, cpsr) each time one triggers. Minimal GDB remote protocol client."""
import sys, os, socket, subprocess, time, glob, struct
T = os.path.dirname(os.path.abspath(__file__))
MGBA = sorted(glob.glob(os.path.join(T, "mgba-dev", "*", "mGBA.exe")))[-1]

class GDB:
    def __init__(self, port=2345):
        for _ in range(100):
            try: self.s = socket.create_connection(("127.0.0.1", port)); break
            except OSError: time.sleep(0.2)
        self.s.settimeout(30); self.buf = b""
    def send(self, data):
        pkt = b"$" + data.encode() + b"#%02x" % (sum(data.encode()) & 255)
        self.s.sendall(pkt); return self.recv()
    def recv(self):
        while True:
            while b"#" not in self.buf or len(self.buf) < self.buf.index(b"#") + 3:
                self.buf += self.s.recv(65536)
            if self.buf.startswith(b"+"): self.buf = self.buf[1:]; continue
            i = self.buf.index(b"$"); j = self.buf.index(b"#", i)
            data = self.buf[i + 1:j]; self.buf = self.buf[j + 3:]; self.s.sendall(b"+")
            return data.decode()
    def regs(self):
        g = self.send("g")
        return [struct.unpack("<I", bytes.fromhex(g[k * 8:k * 8 + 8]))[0] for k in range(16)]

KEYS = {"A": 1, "B": 2, "SELECT": 4, "START": 8, "RIGHT": 16, "LEFT": 32, "UP": 64, "DOWN": 128, "R": 256, "L": 512}

def run_keys(g, presses):
    """presses: list of (frame, key). Uses a breakpoint after the key routine (0x080039E8) to write the
    game's key RAM, like emu_run.py; returns when all presses are done."""
    g.send("Z1,80039e8,2"); frame = 0; todo = sorted(presses)
    while todo:
        g.send("c"); frame += 1
        k = sum(KEYS[key] for f, key in todo if f <= frame < f + 5)
        if k:
            cur = k
            g.send("M3003878,2:%04x" % (((cur & 255) << 8) | (cur >> 8)) if False else "M3003878,2:%02x%02x" % (cur & 255, cur >> 8))
            g.send("M3003870,2:%02x%02x" % (cur & 255, cur >> 8))
            g.send("M3004a14,2:%02x%02x" % (cur & 255, cur >> 8))
        todo = [(f, key) for f, key in todo if frame < f + 5]
    g.send("z1,80039e8,2")

def main():
    rom, state, addrs = sys.argv[1], sys.argv[2], [int(a, 16) for a in sys.argv[3].split(",")]
    kind = "3" if "--read" in sys.argv else ("4" if "--access" in sys.argv else "2")
    presses = []
    if "--keys" in sys.argv:   # --keys 30:RIGHT,90:LEFT
        for item in sys.argv[sys.argv.index("--keys") + 1].split(","):
            f, key = item.split(":"); presses.append((int(f), key))
    hits = int(sys.argv[sys.argv.index("--hits") + 1]) if "--hits" in sys.argv else 6
    extra = ["--script", sys.argv[sys.argv.index("--script") + 1]] if "--script" in sys.argv else []
    import hidden_proc
    p = hidden_proc.Popen([MGBA, "-C", "mute=1", "-C", "pauseOnFocusLost=0", "-g", "-t", os.path.abspath(state)] + extra
                         + [os.path.abspath(rom)], cwd=os.path.dirname(MGBA))
    try:
        g = GDB(); g.send("?")
        for a in addrs: print("watch %X:" % a, g.send("Z%s,%x,2" % (kind, a)))
        if presses:
            # remove the watchpoints while pressing keys? no: keep them, but stop on the first hit
            g.send("Z1,80039e8,2"); frame = 0; todo = sorted(presses); hitn = 0
            while frame < max(f for f, k in presses) + 120 and hitn < hits:
                r = g.send("c"); regs = g.regs()
                if regs[15] == 0x080039E8:
                    frame += 1
                    k = sum(KEYS[key] for f, key in todo if f <= frame < f + 5)
                    if k:
                        for a in ("3003878", "3003870", "3004a14"): g.send("M%s,2:%02x%02x" % (a, k & 255, k >> 8))
                    continue
                hitn += 1
                print("stop %s  pc=%08X lr=%08X  r0-r7=%s" % (r, regs[15], regs[14], " ".join("%08X" % x for x in regs[:8])))
                for a in addrs: g.send("z%s,%x,2" % (kind, a)); g.send("Z%s,%x,2" % (kind, a))
            g.send("D"); return
        for n in range(hits):
            r = g.send("c")
            regs = g.regs()
            print("stop %s  pc=%08X lr=%08X  r0-r7=%s" % (r, regs[15], regs[14], " ".join("%08X" % x for x in regs[:8])))
        g.send("D")
    except socket.timeout:
        print("timeout: no watchpoint hit")
    finally:
        p.kill()

if __name__ == "__main__":
    main()
