"""Final release layout only. Keep per-model outputs and their logical paths intact."""
from pathlib import Path
import json,os,tempfile,subprocess,zipfile,sys
from operation_painter_verify import sha,pack
import operation_painter_assets as assets
from operation_painter_discovery import src,check

ROOT=Path(__file__).resolve().parents[1]
LOADER=src.parent/'ue4ss-mods/IoStoreLoaderMod'
GROUP='IoStoreLoaderMod/OperationPainter/'

def merged(files):
    result={}
    for key,data in files.items():
        if key.startswith('IoStoreLoaderMod/'):
            _,folder,file=key.split('/')
            assert folder.startswith('OperationPainter_') and file in (folder+'_P.utoc',folder+'_P.ucas')
            key=GROUP+file
        assert key not in result
        result[key]=data
    assert len(result)==len({k.casefold() for k in result})
    return result

def scanner(wd):
    # Compile the stock directory/plan functions alone. No hooks or game access.
    base=LOADER/'source/src'
    raw=(base/'loader.c').read_bytes()
    assert sha(raw)=='27225379d7c9869ef20045d882b0dcfc6d3373669b3b0c7038eb6d17c1d7397a'
    assert sha((base/'win32_min.h').read_bytes())=='486763079b0045117b623259812d665a22f24d339f2cfd5b75aeb3c296231d68'
    assert sha((LOADER/'dlls/main.dll').read_bytes())=='fe79479b7346c8d30170e81d3dd759cc44c241c37bed10ce58939a1bebb08789'
    s=raw.decode('utf8').splitlines()
    code=r'''
#define __attribute__(x)
#define __asm__(x)
#include "win32_min.h"
#include <string.h>
#include <stdio.h>
static const wchar_t *g_modRoot;
static void Log(const wchar_t *f,...) { (void)f; }
'''+'\n'.join(s[65:68]+s[226:342]+s[382:885])+r'''
int wmain(int argc,wchar_t**argv){
 if(argc!=2)return 1;
 g_modRoot=argv[1];
 ContainerList plan; ModList mods;
 BuildPlan(&plan,&mods,NULL);
 if(mods.n!=1 || WICmp(mods.v[0].name,L"OperationPainter"))return 2;
 for(size_t i=0;i<plan.n;i++){
    if(plan.v[i].skip || WICmp(plan.v[i].mod,L"OperationPainter"))return 3;
    wprintf(L"%ls\n", FileNamePart(plan.v[i].path));
 }
 CL_Free(&plan); ML_Free(&mods); return 0;
}
'''
    pf=[Path(os.environ[x]) for x in ('ProgramFiles(x86)','ProgramFiles')]
    kit=next(p/'Windows Kits/10' for p in pf if (p/'Windows Kits/10').exists())
    sdk=max(p.name for p in (kit/'Lib').iterdir() if (p/'um/x64/kernel32.lib').exists())
    vc=max(p for root in pf for p in root.glob('Microsoft Visual Studio/*/*/VC/Tools/MSVC/*') if (p/'bin/Hostx64/x64/cl.exe').exists())
    env=dict(os.environ,TMP=str(wd),TEMP=str(wd),
        INCLUDE=';'.join(map(str,[base,vc/'include',*(kit/'Include'/sdk/d for d in ('um','shared','ucrt'))])),
        LIB=';'.join(map(str,[vc/'lib/x64',kit/'Lib'/sdk/'um/x64',kit/'Lib'/sdk/'ucrt/x64'])))
    (wd/'scan.c').write_text(code,'utf8')
    proc=subprocess.run([vc/'bin/Hostx64/x64/cl.exe','/nologo','/std:c17','/utf-8','scan.c','kernel32.lib'],env=env,cwd=wd,capture_output=True)
    if proc.returncode:raise RuntimeError((proc.stdout+proc.stderr).decode('utf8','replace')[:1000])
    return wd/'scan.exe'

def validate(archive,files,evidence):
    report=check(archive,files,evidence)
    with tempfile.TemporaryDirectory(dir=evidence,prefix='operation_painter_scan_') as t:
        wd=Path(t)
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None and sorted(z.namelist())==sorted(files)
            for k in files:assert z.read(k)==files[k]
            z.extractall(wd)
        root=wd/'IoStoreLoaderMod'
        exe=scanner(wd)
        names=sorted((Path(k).name for k in files if k.endswith('.utoc')),key=str.upper)
        assert names and {k for k in files if k.startswith('IoStoreLoaderMod/')}=={
            GROUP+stem[:-5]+ext for stem in names for ext in ('.utoc','.ucas')}
        states={}
        for state,sign in [('default',''),('disabled','-'),('enabled','+')]:
            if sign:(root/'loadorder.txt').write_text(sign+'OperationPainter\n','ascii')
            actual=subprocess.check_output([exe,root],cwd=wd,text=True).splitlines()
            assert actual==([] if sign=='-' else names),(state,actual)
            states[state]=len(actual)
        assets.check_tool()
        containers={}
        ids=set()
        for name in names:
            path=root/'OperationPainter'/name
            toc=path.read_bytes()
            assert assets.qk(toc,56)==assets.ue_id(path.stem)
            rec=assets.records(toc,path.with_suffix('.ucas').read_bytes(),True,assets.uk(toc,24))
            for item in rec:
                assert item['id'] not in ids
                ids.add(item['id'])
            assert 'verified' in assets.run(wd,'verify',path)
            containers[name]=len(rec)-1
        report.update(loader='1.3.1',group='OperationPainter',plan=states,packages=containers,
                      in_game_mounted=False,verification='stock BuildPlan and retoc, isolated')
    return report
