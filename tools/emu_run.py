"""emu_run.py ROM PLAN [OUTDIR]
Runs mGBA (dev build, muted) with a generated Lua script that follows PLAN, then exits.
PLAN is a text file, one step per line ('#' comments):
  wait N                 run N frames
  press KEY [N]          hold KEY (A B START SELECT UP DOWN LEFT RIGHT L R) for N frames (default 4), then release + 8 frames
  mash KEY TIMES GAP     press KEY TIMES times, GAP frames apart
  shot NAME              screenshot to OUTDIR/NAME.png
  save NAME / load NAME  save state to / load state from OUTDIR/NAME.ss (load: use the state file of that name)
  quit
Screenshots and states go to OUTDIR (default: ../emu)."""
import sys, os, subprocess, glob

T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T)
MGBA = sorted(glob.glob(os.path.join(T, "mgba-dev", "*", "mGBA.exe")))[-1]

def lua_path(p): return os.path.abspath(p).replace("\\", "/")

TRACE_FILE = None

def build_lua(plan_lines, outdir):
    steps = []
    for raw in plan_lines:
        line = raw.split("#")[0].strip()
        if not line: continue
        p = line.split()
        op = p[0].lower()
        if op == "wait": steps.append('{"wait",%d}' % int(p[1]))
        elif op == "press":
            n = int(p[2]) if len(p) > 2 else 4
            steps.append('{"down","%s"}' % p[1].upper()); steps.append('{"wait",%d}' % n)
            steps.append('{"up","%s"}' % p[1].upper()); steps.append('{"wait",8}')
        elif op == "mash":
            for _ in range(int(p[2])):
                steps.append('{"down","%s"}' % p[1].upper()); steps.append('{"wait",4}')
                steps.append('{"up","%s"}' % p[1].upper()); steps.append('{"wait",%d}' % int(p[3]))
        elif op == "shot": steps.append('{"shot","%s"}' % lua_path(os.path.join(outdir, p[1] + ".png")))
        elif op == "save": steps.append('{"save","%s"}' % lua_path(os.path.join(outdir, p[1] + ".ss")))
        elif op == "load": steps.append('{"load","%s"}' % lua_path(os.path.join(outdir, p[1] + ".ss")))
        elif op == "quit": steps.append('{"quit"}')
        elif op == "mark": steps.append('{"mark","%s"}' % p[1])
        elif op == "ram": steps.append('{"ram","%s"}' % lua_path(os.path.join(outdir, p[1] + ".bin")))
        elif op == "dump": steps.append('{"dump","%s"}' % lua_path(os.path.join(outdir, p[1] + ".txt")))
        else: raise SystemExit("bad plan line: " + raw)
    steps.append('{"quit"}')
    return """
local steps = {%s}
local i, waitleft = 1, 0
-- key bit indices (GBA KEYINPUT order)
local K = {A=0, B=1, SELECT=2, START=3, RIGHT=4, LEFT=5, UP=6, DOWN=7, R=8, L=9}
local held = 0
-- The dev build's key/register API calls fail, so keys are injected into the game's own key RAM right
-- after its key routine (ROM 0x080039C8) stores it: 0x03003878/0x03003870 held, 0x03004E24 previous,
-- 0x03004A14 newly pressed.
emu:setBreakpoint(function()
  if held ~= 0 then
    local prev = emu:read16(0x03004E24)
    local cur = emu:read16(0x03003870) | held
    emu:write16(0x03003878, cur); emu:write16(0x03003870, cur)
    emu:write16(0x03004A14, cur & ~prev)
  end
end, 0x080039E8)
-- text trace: log the script pointer (state+0x2C) whenever the text engine reads a byte >= 0xE0
local TRACE = "%s"
if TRACE ~= "" then
  local seen = {}
  emu:setBreakpoint(function()
    local p = emu:read32(0x0201003C)
    local k = p >> 4
    if not seen[k] then seen[k] = true; local f = io.open(TRACE, "a"); f:write(string.format("%%08X\\n", p)); f:close() end
  end, 0x08004CC4)
end
-- code breakpoints (--bps=FILE with hex addresses): log each hit once per "mark" section
local BPS = {%s}
local BPLOG = "%s"
local bpseen = {}
local WATCH = {%s}
for _, a in ipairs(WATCH) do
  local ok, err = pcall(function()
    emu:setWatchpoint(function()
      if not bpseen["w" .. a] then bpseen["w" .. a] = true; local f = io.open(BPLOG, "a"); f:write(string.format("read %%08X\\n", a)); f:close() end
    end, a, C.WATCHPOINT_TYPE.READ)
  end)
  if not ok then local f = io.open(BPLOG, "a"); f:write("watch failed: " .. tostring(err) .. "\\n"); f:close() end
end
for _, a in ipairs(BPS) do
  emu:setBreakpoint(function()
    if not bpseen[a] then bpseen[a] = true; local f = io.open(BPLOG, "a"); f:write(string.format("%%08X\\n", a)); f:close() end
  end, a)
end
callbacks:add("frame", function()
  if waitleft > 0 then waitleft = waitleft - 1; return end
  while i <= #steps do
    local s = steps[i]; i = i + 1
    if s[1] == "wait" then waitleft = s[2] - 1; return
    elseif s[1] == "down" then held = held | (1 << K[s[2]])
    elseif s[1] == "up" then held = held & ~(1 << K[s[2]])
    elseif s[1] == "shot" then emu:screenshot(s[2])
    elseif s[1] == "save" then emu:saveStateFile(s[2], 31)
    elseif s[1] == "load" then emu:loadStateFile(s[2], 31)
    elseif s[1] == "mark" then
      bpseen = {}; if BPLOG ~= "" then local f = io.open(BPLOG, "a"); f:write("== " .. s[2] .. "\\n"); f:close() end
    elseif s[1] == "ram" then
      local f = io.open(s[2], "wb")
      f:write(emu:readRange(0x02000000, 0x40000)); f:write(emu:readRange(0x03000000, 0x8000))
      f:write(emu:readRange(0x06000000, 0x18000)); f:write(emu:readRange(0x05000000, 0x400)); f:write(emu:readRange(0x04000000, 0x60))
      f:write(emu:readRange(0x07000000, 0x400)); f:close()
    elseif s[1] == "dump" then
      local f = io.open(s[2], "a")
      local S = 0x02010010
      f:write(string.format("38=%%X 4C=%%X 50=%%X 54=%%X 60=%%X 64=%%X 88=%%X 8C=%%X 3C=%%X\\n", emu:read32(S+0x38), emu:read32(S+0x4C),
        emu:read32(S+0x50), emu:read32(S+0x54), emu:read32(S+0x60), emu:read32(S+0x64), emu:read32(S+0x88), emu:read32(S+0x8C), emu:read32(S+0x3C)))
      local map = emu:read32(S+0x8C); local ls = emu:read32(S+0x38)
      for row = 0, 5 do
        local line = ""
        for col = 0, 31 do line = line .. string.format("%%04X ", emu:read16(map + 2 * (ls + row * 32 + col - math.fmod(ls, 32)))) end
        f:write(line .. "\\n")
      end
      f:close()
    elseif s[1] == "quit" then os.exit(0) end
  end
end)
""" % (",".join(steps), lua_path(TRACE_FILE) if TRACE_FILE else "",
       ",".join("0x%X" % a for a in BPS), lua_path(BPLOG) if BPLOG else "", ",".join("0x%X" % a for a in WATCH))

BPS = []; BPLOG = None; WATCH = []

def main():
    global TRACE_FILE
    global BPS, BPLOG, WATCH
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for a in sys.argv[1:]:
        if a.startswith("--trace="): TRACE_FILE = a[8:]
        if a.startswith("--bps="): BPS = [int(x, 16) for x in open(a[6:]).read().split()]
        if a.startswith("--bplog="): BPLOG = a[8:]
        if a.startswith("--watch="): WATCH = [int(x, 16) for x in a[8:].split(",")]
    rom, plan = args[0], args[1]
    outdir = args[2] if len(args) > 2 else os.path.join(B, "emu")
    os.makedirs(outdir, exist_ok=True)
    lua = os.path.join(outdir, "_run.lua")
    open(lua, "w").write(build_lua(open(plan).read().splitlines(), outdir))
    # started on a separate desktop (hidden_proc): no window, no taskbar button, no focus change
    import hidden_proc
    p = hidden_proc.Popen([MGBA, "-C", "mute=1", "-C", "pauseOnFocusLost=0", "-C", "pauseOnMinimize=0",
                           "--script", lua_path(lua), os.path.abspath(rom)], cwd=os.path.dirname(MGBA))
    try: p.wait(timeout=900)
    except subprocess.TimeoutExpired: p.kill(); p.wait(); raise
    print("mGBA exit", p.returncode)

if __name__ == "__main__":
    main()
