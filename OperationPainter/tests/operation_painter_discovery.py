"""Exercise only the audited read-only folder discovery functions in an isolated fixture."""
from pathlib import Path
import tempfile,subprocess,hashlib,zipfile,json

from reader import settings
src=Path(settings['portable'])/'Feature-Settings.ps1'
raw=src.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='9445702eff0ff90713736b322a67f34489529de0fca84bb8a46254fe13328d01'
functions='\n'.join(raw.decode('utf-8-sig').splitlines()[67:95])
assert functions.count('function ')==2 and 'Install-SelectedUE4SS' not in functions
def check(archive,files,evidence):
    output={}
    with tempfile.TemporaryDirectory(dir=evidence,prefix='layout_') as temp:
        for case in ('nested','merged'):
            data=Path(temp)/case
            mods=data/'ue4ss-mods'
            loader=mods/'IoStoreLoaderMod'
            (loader/'dlls').mkdir(parents=True)
            (loader/'dlls/main.dll').write_bytes(b'fixture only')
            with zipfile.ZipFile(archive) as f:
                assert set(f.namelist())==set(files)
                f.extractall(mods if case=='merged' else mods/archive.stem)
            cmd=functions+'''
    $ErrorActionPreference="Stop"
    Get-AC8ExtraMods (Get-Location).Path | Where-Object { !$_.Problem } | Select-Object -ExpandProperty Name
    '''
            res=subprocess.run(['pwsh','-NoProfile','-NonInteractive','-Command',cmd],cwd=data,
                               check=True,capture_output=True).stdout.decode('utf8').splitlines()
            assert res==(['IoStoreLoaderMod','OperationPainter'] if case=='merged' else ['IoStoreLoaderMod'])
            containers=sorted({p.split('/')[1] for p in files if p.startswith('IoStoreLoaderMod/')})
            assert containers==['OperationPainter'] or (containers and all(k.startswith('OperationPainter_') for k in containers))
            present=all((mods/name).is_file() for name in files if name.startswith('IoStoreLoaderMod/'))
            assert present==(case=='merged')
            if present:
                for f,v in files.items():
                    assert (mods/f).read_bytes()==v
            output[case]={'enabled_candidates':res,'all_pairs_under_loader':present}
        manual=Path(temp)/'manual'/'ue4ss'/'Mods'
        with zipfile.ZipFile(archive) as f:
            f.extractall(manual)
        assert {p.relative_to(manual).as_posix():p.read_bytes() for p in manual.rglob('*') if p.is_file()}==files
        output['manual']={'all_files_identical':True,'root':'ue4ss/Mods'}
    return output
