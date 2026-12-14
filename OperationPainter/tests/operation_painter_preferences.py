"""Exercise the released preference and log ABI with an isolated LOCALAPPDATA."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CHILD = r'''
from lupa.lua54 import LuaRuntime
import sys
lua=LuaRuntime()
lua.execute("""
local function load(symbol)
    return assert(package.loadlib("./OperationPainterSelector.dll","painter_"..symbol))
end
local op,expected=...
local actual=load(op)(-1,4,3,2,1)
assert(actual==expected,op.." returned "..tostring(actual))
""",sys.argv[1],int(sys.argv[2]))
lua.execute("""
local log=dofile("operation_painter_log.lua")("./")
local action=...
if action=="normal" or action=="diagnostic" then
    log("READY","checked")
    log("READY","checked")
    log("BOUND","candidate tick=1")
    log("BOUND","candidate tick=2")
    log("ROUTE_ERROR","example\\nsecond line")
    log("SAVE_FAILED",string.rep("z",2000))
elseif action=="rotate" then
    log("SAVED","changed")
elseif action=="burst" then
    for i=1,500 do log("BODY_SLOTS","slot="..i) end
elseif action=="invalid" then
    local send=assert(package.loadlib("./OperationPainterSelector.dll","painter_log"))
    send(7)
    send("bad",0x4f504c47,513,0)
    send("bad",0x4f504c47,4,"bad")
    send("bad",123,3,0)
end
""",sys.argv[3])
'''


def check(dll):
    assert __debug__ and dll.is_file()
    with tempfile.TemporaryDirectory(dir=dll.parent,prefix="operation_painter_check_") as temp:
        work=Path(temp)
        shutil.copyfile(dll,work/"OperationPainterSelector.dll")
        shutil.copyfile(ROOT/"runtime/operation_painter_log.lua",work/"operation_painter_log.lua")
        env=dict(os.environ,LOCALAPPDATA=temp,TEMP=temp,TMP=temp,PYTHONDONTWRITEBYTECODE="1")
        def run(op,slot,action='none'):
            subprocess.run([sys.executable,'-B','-c',CHILD,op,str(slot),action],cwd=work,env=env,check=True)
        app=work/"OperationPainter"
        config=app/"OperationPainter_selection.ini"
        prior=work/"PainterSNII/selection.ini"
        log=app/"OperationPainter_runtime.log"
        rotated=[log.with_name(log.name+"."+str(n)) for n in (1,2,3)]
        cap=256*1024
        run("read",1,"invalid")
        assert not app.exists() and not prior.exists()
        prior.parent.mkdir()
        for suffix,expected in [('=I',1),('=II',4),('_4=II',2),('_4=III',3),('_4=IV',4),('_4=V',-1)]:
            original=('[Aircraft]\nPP0030_su33'+suffix+'\n').encode('ascii')
            prior.write_bytes(original)
            run('read',expected)
            assert not app.exists() and prior.read_bytes()==original
        prior.write_bytes(b'[Aircraft]\nPP0030_su33=II\nPP0030_su33_4=III\n')
        old=prior.read_bytes()
        run("read",3,"normal")
        lines=log.read_text("utf8").splitlines()
        assert len(lines)==3 and "READY checked" in lines[0]
        assert "ROUTE_ERROR example second line" in lines[1] and len(lines[2])<=535
        assert not config.exists()
        config.write_bytes(b'[Logging]\nDiagnostic=1\n[Other]\nKeep=1\n')
        run("read",3,"diagnostic")
        assert log.read_text("utf8").count("BOUND candidate")==1
        for command,slot,label in [('second',2,'II'),('third',3,'III'),('fourth',4,'IV'),('original',1,'I')]:
            run(command,slot)
            run("read",slot)
            assert {'PP0030_su33='+label,'Keep=1','Diagnostic=1'}<=set(config.read_text("ascii").splitlines())
            assert prior.read_bytes()==old
        for i in range(5):
            log.write_bytes(bytes([65+i])*(cap-1))
            run("read",1,"rotate")
            assert b"SAVED changed" in log.read_bytes()
            for j,h in enumerate(rotated[:min(i+1,3)]):
                assert h.read_bytes()==bytes([65+i-j])*(cap-1)
        assert set(app.iterdir())=={config,log,*rotated}
        run("read",1,"burst")
        assert 0<log.read_bytes().count(b"BODY_SLOTS")<500
        assert all(f.stat().st_size<=cap for f in (log,*rotated))
        config.write_bytes(b'[Aircraft]\nPP0030_su33=V\n')
        run("read",-1)
        assert prior.read_bytes()==old


if __name__=='__main__':
    check(Path(sys.argv[1]).resolve())
    print("PASS OperationPainter preferences, read-only legacy fallback, log level/rotation/throttling")
