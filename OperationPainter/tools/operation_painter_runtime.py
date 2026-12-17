"""Emit the approved model's policy and native allowlists. Keep routing code fixed."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'OperationPainter/Scripts/'
TESTS = ROOT / 'tests'
NATIVE = ROOT / 'native'


def literal(v):
    if isinstance(v, dict):
        return '{\n' + ',\n'.join('[' + literal(k) + ']=' + literal(v[k]) for k in sorted(v)) + '\n}'
    if isinstance(v, list):
        return '{' + ','.join(map(literal, v)) + '}'
    if type(v) is int or isinstance(v, str) and all(ord(c) >= 32 for c in v):
        return json.dumps(v, ensure_ascii=False)
    raise ValueError('invalid Lua data')


def emit(plan, variants, version, legacy):
    data = {k:plan[k] for k in ('model','root','actor','body','protected','profiles')}
    data.update(version=version, slots=sorted(plan['rows']), rows={})
    assert re.fullmatch(r'PP\d{4}_[A-Za-z0-9_]+', data['model'])
    assert len({'parents' in r for r in plan['rows'].values()}) == 1
    order = list(range(2, len(data['profiles'])+1))
    assert sorted(variants) == order
    for s in data['slots']:
        r = plan['rows'][s]
        data['rows'][s] = dict(slot=s, id=r['id'], role=r['role'], source=r['source'],
                               parent=r['parent'], paths=[r['source']]+[variants[i][s]['path'] for i in order])
        if 'parents' in r:
            parents = r['parents']
            assert len(parents)==len(data['profiles']) and parents[0]==r['parent']
            for i in order:
                val=variants[i][s]
                assert val['parent']==parents[i-1] and val['source']==r['source']
            for name in parents:
                pkg,asset=name.split('.')
                assert pkg.startswith('/Game/') and pkg.rsplit('/',1)[1]==asset
            data['rows'][s]['parents']=parents
    def pred(ids):
        assert ids and len(ids) == len(set(ids))
        assert all(type(i) is int and 0 < i < 2**31 for i in ids)
        return '(' + ' || '.join(f'((n)=={i})' for i in sorted(ids)) + ')'
    story = [r['id'] for r in data['rows'].values()]
    assert set(story) < set(plan['menu_ids'])
    owners={i//1000000 for i in plan['menu_ids']}
    assert len(owners)==1 and min(owners)>0
    header = ('#pragma once\n'
              f'#define OP_PREF_KEY L"{data["model"]}"\n#define OP_LEGACY {int(legacy)}\n'
              f'#define OP_OWNER {min(owners)}\n'
              f'#define OP_MENU_IDS(n) {pred(plan["menu_ids"])}\n'
              f'#define OP_STORY_IDS(n) {pred(story)}\n')
    if len(data['profiles']) == 5:
        header += '#define OP_FIVE 1\n'
    return ('-- Operation Painter. Generated from the checked index.\nreturn '+literal(data)+'\n').encode(), header.encode()


def compile_runtime(evidence, header, scripts, test, image=None):
    pf = [Path(os.environ[x]) for x in ('ProgramFiles(x86)','ProgramFiles')]
    kit = next(p/'Windows Kits/10' for p in pf if (p/'Windows Kits/10').exists())
    sdk = max(p.name for p in (kit/'Lib').iterdir() if (p/'um/x64/kernel32.lib').is_file())
    vc = max(p for root in pf for p in root.glob('Microsoft Visual Studio/*/*/VC/Tools/MSVC/*')
             if (p/'bin/Hostx64/x64/cl.exe').exists())
    cl = vc/'bin/Hostx64/x64/cl.exe'
    with tempfile.TemporaryDirectory(dir=evidence, prefix='operation_painter_compiler_') as t:
        wd = Path(t)
        (wd/'operation_painter_model.h').write_bytes(header)
        env = dict(os.environ, TEMP=t,TMP=t,LOCALAPPDATA=t,PYTHONUTF8='1',
            INCLUDE=';'.join(map(str,[vc/'include',*(kit/'Include'/sdk/d for d in ('um','shared','ucrt'))])),
            LIB=';'.join(map(str,[vc/'lib/x64',kit/'Lib'/sdk/'um/x64',kit/'Lib'/sdk/'ucrt/x64'])))
        def run(*args):
            p = subprocess.run(args,env=env,cwd=t,capture_output=True)
            print('exec', *args, 'exit', p.returncode, (p.stdout+p.stderr).decode('utf8','replace')[-4000:])
            if p.returncode:
                label = Path(args[2]).name if args[0]==sys.executable else Path(args[0]).name
                raise RuntimeError(f'{label} exit={p.returncode}')
        flags = [cl,'/nologo','/O2','/MT','/W4','/WX','/std:c17','/utf-8','/Brepro','/I.']
        def dll(name,*inputs):
            run(*flags,'/LD',*inputs,'/link','/Brepro','/DYNAMICBASE','/NXCOMPAT','/OUT:'+name)
        if image:
            run(*flags,'/I'+str(NATIVE),TESTS/'compat.c','/link','/OUT:compat.exe')
            run(wd/'compat.exe',image)
            run(*flags,TESTS/'operation_painter_selector.c','/link','/OUT:selector.exe')
            run(wd/'selector.exe')
            return {}
        dll('OperationPainterPaths.dll',NATIVE/'operation_painter_paths.c')
        dll('OperationPainterSelector.dll',NATIVE/'operation_painter_selector.c',NATIVE/'operation_painter_preferences.c')
        if test:
            for name,blob in scripts.items():
                if name.endswith('.lua'):
                    (wd/Path(name).name).write_bytes(blob)
            run(*flags,TESTS/'operation_painter_selector.c','/link','/Brepro','/OUT:OperationPainterTest.exe')
            run(wd/'OperationPainterTest.exe')
            dll('OperationPainterFixture.dll','/DPATHS_FIXTURE',NATIVE/'operation_painter_paths.c')
            run(sys.executable,'-B',TESTS/'operation_painter_bridge.py',evidence,wd)
            run(sys.executable,'-B',TESTS/'operation_painter_preferences.py',wd/'OperationPainterSelector.dll')
            run(sys.executable,'-B','-c',"""from lupa.lua54 import LuaRuntime
l=LuaRuntime()
for sym in ('painter_focus','painter_edit'):
    assert l.execute('local f=assert(package.loadlib("OperationPainterSelector.dll",...)); local v=f(0,0x534e4949,-1,4,3,2,1);return v',sym)==-1
""")
        return {PREFIX+name:(wd/name).read_bytes() for name in ('OperationPainterSelector.dll','OperationPainterPaths.dll')}


def runtime_scripts(count, per_slot=False):
    """Specialize only five-slot inputs. Keep the accepted four-slot files byte-identical."""
    assert count in (3,4,5)
    files = {PREFIX+p.name:p.read_bytes() for p in (ROOT/'runtime').glob('*.lua')}
    if not per_slot:
        files[PREFIX+'operation_painter_route.lua'] = (ROOT/'tools/operation_painter_route_096.lua').read_bytes()
    if count == 5:
        def expand(module, before, after, hits=1):
            key = PREFIX+'operation_painter_'+module+'.lua'
            assert files[key].count(before)==hits, 'slot template changed: '+module
            files[key] = files[key].replace(before,after)
        expand('menu',b'count<=4,"profile_count"',b'count<=5,"profile_count"')
        expand('preferences',b'loadfn("fourth")}',b'loadfn("fourth"),loadfn("fifth")}')
        expand('preferences',b'(-1,4,3,2,1)',b'(-1,5,4,3,2,1)',2)
    return files


def build(plan, variants, version, legacy, evidence, test=True):
    profiles,header = emit(plan, variants, version, legacy)
    (evidence/'OperationPainter_model.h').write_bytes(header)
    (evidence/'OperationPainter_profiles.lua').write_bytes(profiles)
    (evidence/'OperationPainter_variants.json').write_text(json.dumps(variants,indent=2)+'\n','utf8')
    files = runtime_scripts(len(plan['profiles']), all('parents' in row for row in plan['rows'].values()))
    files[PREFIX+'operation_painter_profiles.lua'] = profiles
    files['OperationPainter/enabled.txt'] = b''
    files.update(compile_runtime(evidence, header, files, test))
    return files
