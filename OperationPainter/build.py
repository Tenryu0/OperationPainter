"""Read-only source check by default. Reproduction outputs go to build/ only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify import cfg,baseline,load,sha,root,home,rt,prefix
import argparse,zipfile
import operation_painter_lrip as pipeline
import operation_painter_assets as assets
import operation_painter_verify as verify
from operation_painter_actors import actors
from operation_painter_index import resolve
out=home/'build'
anchor='PP0030_su33'
def check():
    assert list(cfg)==baseline['order'] and len(cfg)==35
    catalog=load(root/'config/OperationPainter_catalog.json')['models']
    plans={}
    ids=set()
    for m,c in cfg.items():
        assert c['model']==m and c['profiles']==catalog[m]['profiles']
        assert actors(c,c['body'])==c['actor'],m
        p=resolve(c,out/m)
        assert ids.isdisjoint(p['menu_ids'])
        ids.update(p['menu_ids'])
        plans[m]=p
    assert sum(len(p['profiles']) for p in plans.values())==baseline["options"]
    print('stock PASS',len(plans))
    return plans
def reproduce(plans):
    from operation_painter_layers import test_layers
    from operation_painter_layout_group import merged,validate
    assets.check_tool()
    builds,stats=pipeline.check_all(plans,anchor,baseline['versions'][anchor])
    files={prefix+'main.lua':(root/'entry.lua').read_bytes(),'OperationPainter/enabled.txt':b''}
    for m,p in plans.items():
        folder=out/m
        groups,variants,_=builds[m]
        refs=load(folder/'OperationPainter_index.json')['materials']
        if any(r['textures'].get('LayerMaskMap') for r in refs.values()):
            test_layers(p,builds[m],refs)
        if m==anchor:
            for r in p['rows'].values():
                assert set(r.pop('parents'))=={r['parent']}
        module=rt.build(p,variants,baseline['versions'][m],m==anchor,folder,False)
        for k,b in module.items():
            if k.startswith(prefix):files[prefix+m+'/'+k[len(prefix):]]=b
        for n,nodes in groups.items():
            pair,_=pipeline.pack_graph(m,p['profiles'][n-1]['roman'],nodes,folder)
            pair=merged(pair)
            assert files.keys().isdisjoint(pair)
            files.update(pair)
    assert set(files)==set(baseline['files'])
    different=[k for k,b in files.items() if sha(b)!=baseline['files'][k]]
    if different:raise ValueError(('unapproved files',different))
    archive=out/baseline['zip']
    data=verify.pack(files)
    assert sha(data)==baseline['sha256']
    archive.write_bytes(data)
    validate(archive,files,out)
    print('reproduction PASS',archive.name)
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['check','reproduce','layout'])
    action=cli.parse_args().action
    if action=='layout':
        from operation_painter_layout_group import validate
        out.mkdir(exist_ok=True)
        path=home/'dist'/baseline['zip']
        assert sha(path.read_bytes())==baseline['sha256']
        with zipfile.ZipFile(path) as z:validate(path,{k:z.read(k) for k in z.namelist()},out)
        print('layout PASS')
    else:
        plans=check()
        if action=='reproduce':reproduce(plans)
