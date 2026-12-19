"""Check the manually accepted asset before loading any packaged code."""
import json,os,sys,zipfile,hashlib,tempfile,subprocess,re
from pathlib import Path
root=Path(__file__).resolve().parent
home=root.parent
sys.path[:0]=[str(root/k) for k in ('tools','tests')]
import operation_painter_runtime as rt
from operation_painter_state import replay
from lupa.lua54 import LuaRuntime
if not __debug__:raise RuntimeError('Do not use -O')
load=lambda path:json.loads(path.read_text('utf8'))
accepted=load(home/'baseline/accepted.json')
baseline=load(home/'baseline/candidate.json')
cfg=load(root/'config/models.json')
sha=lambda b:hashlib.sha256(b).hexdigest()
prefix=rt.PREFIX
def check(baseline=baseline,asset=None):
    os.chdir(root)
    for k,h in baseline['sources'].items():assert sha((home/k).read_bytes())==h,k
    asset=asset or home/'dist'/baseline['zip']
    assert sha(asset.read_bytes())==baseline['sha256']
    assert len(cfg)==35 and list(cfg)==baseline['order']
    cat=load(root/'config/OperationPainter_catalog.json')['models']
    assert {k:v['profiles'] for k,v in cfg.items()}=={k:v['profiles'] for k,v in cat.items()}
    assert sum(len(v['profiles']) for v in cfg.values())==baseline["options"]
    with zipfile.ZipFile(asset) as z,tempfile.TemporaryDirectory(dir=root) as tmp:
        wd=Path(tmp)
        assert not z.testzip() and len(z.namelist())==len(set(k.casefold() for k in z.namelist()))==len(baseline["files"])
        assert {k:sha(z.read(k)) for k in z.namelist()}==baseline['files']
        assert z.read(prefix+'main.lua')==(root/'entry.lua').read_bytes()
        assert re.findall(r'dofile\(dir.."([^/]+)/main.lua"',(root/'entry.lua').read_text())==list(cfg)
        pairs={k[:-5] for k in z.namelist() if k.endswith('.utoc')}
        assert len(pairs)==baseline["pairs"] and pairs=={k[:-5] for k in z.namelist() if k.endswith('.ucas')}
        assert all(k.startswith('IoStoreLoaderMod/OperationPainter/') and k.count('/')==2 for k in pairs)
        z.extractall(wd)
        (wd/'scratch').mkdir()
        env=dict(os.environ,LOCALAPPDATA=str(wd/'scratch'),TMP=tmp,TEMP=tmp)
        total=0
        for m,row in cfg.items():
            folder=wd/prefix/m
            count=len(row['profiles'])
            for k,b in rt.runtime_scripts(count,m!='PP0030_su33').items():
                assert (folder/Path(k).name).read_bytes()==b,(m,k)
            n,failed=replay(folder,m,False)
            assert n==count and not failed,(m,n,failed)
            total+=n
        for step in range(6):
            subprocess.run([sys.executable,'-B',str(root/'tests/operation_painter_state.py'),str(step)],cwd=wd,env=env,check=True)
        assert total==baseline['options']
        print('PASS',len(cfg),len(pairs),total,'state passes=6',baseline['sha256'])
if __name__=='__main__':check()
