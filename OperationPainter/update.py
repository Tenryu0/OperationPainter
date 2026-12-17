"""Audit a game update and reuse verified MICs. Never overwrite the accepted ZIP."""
import sys,json,zipfile,re,contextlib,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build as b
import verify as v
import operation_painter_inheritance as inh
from operation_painter_layers import test_layers
from operation_painter_layout_group import GROUP,validate
from operation_painter_runtime import PREFIX
a=b.assets
out=b.home/'build/update'
b.out=b.pipeline.E=out
version='0.9.13'
def inspect(m,p,z,stock):
    refs=v.load(out/m/'OperationPainter_index.json')['materials']
    assert refs['051']['excluded'] and '051' not in p['rows'] and len(p['rows'])==11
    groups,variants,observed={},{},{}
    for n,profile in enumerate(p['profiles'],1):
        nodes={}
        if n>1:
            roman=profile['roman']
            key=GROUP+a.container(m,roman)[0]
            toc,cas=[z.read(key+ext) for ext in ('.utoc','.ucas')]
            for r in a.records(toc,cas,True,a.uk(toc,24)):
                if r['id'].endswith('06'):continue
                blob=a.Package(cas[r['offset']:r['offset']+r['size']])
                assert blob.path.startswith('/Game/OperationPainter/'+m+'/'+roman+'/Materials/')
                assert a.cid(a.package_id(blob.path),1)==r['id'] and a.package_id(blob.path) not in stock
                nodes[blob.path]=blob
            groups[n]=nodes
            variants[n]={}
        def lookup(k):return nodes[k] if k in nodes else a.get(k)
        used=set()
        for slot,row in p['rows'].items():
            path=a.package(row['source']) if n==1 else a.asset_path(m,roman,slot)
            chain,t,_=inh.inspect(path,lookup,{path:path})
            orig=refs[slot]
            assert len(chain)==len(orig['layers'])
            for x,y in zip(chain,orig['layers']):
                if x in nodes:used.add(x)
                else:assert x==y
            assert all(a.ref(t[k])==profile[k] for k in ('Basecolor','Livemap','Normalmap'))
            assert {k:x for k,x in t.items() if k not in a.PARAMS}=={k:x for k,x in orig['textures'].items() if k not in a.PARAMS}
            parent=a.ref(chain[1])
            if n==1:
                assert row['parent']==parent
                row['parents']=[parent]
            else:
                row['parents'].append(parent)
                variants[n][slot]=dict(source=row['source'],path=a.ref(path),parent=parent,sha256=v.sha(nodes[path].d))
            observed[a.ref(path)]=dict(parent=parent,t={k:a.ref(x) for k,x in t.items() if x})
        assert set(nodes)==used
    result=groups,variants,observed
    if any(r['textures'].get('LayerMaskMap') for r in refs.values()):test_layers(p,result,refs)
    return result

def run():
    base=v.accepted
    source=b.home/'dist'/base['zip']
    assert v.sha(source.read_bytes())==base['sha256']
    game=a.paks.parents[1]
    acf=game.parents[2]/'appmanifest_2288340.acf'
    buildid=re.search(r'"buildid"\s+"(\d+)"',acf.read_text('utf8'))[1] if acf.exists() else 'unknown'
    out.mkdir(exist_ok=True,parents=True)
    plans=b.check()
    ids=plans[b.anchor]['menu_ids']
    assert all(i//1000000==30 for i in ids)
    fixture=('#define OP_OWNER 30\n#define OP_MENU_IDS(n) ('+' || '.join(f'(n)=={i}' for i in ids)+')\n').encode()
    b.rt.compile_runtime(out,fixture,{},False,image=game/'Binaries/Win64/AceCombat8.exe')
    stock,_=a.stock_index()
    with zipfile.ZipFile(source) as z:
        files={k:z.read(k) for k in z.namelist()}
        assert {k:v.sha(x) for k,x in files.items()}==base['files']
        builds={m:inspect(m,p,z,stock) for m,p in plans.items()}
    _,stats=b.pipeline.check_routes(plans,b.anchor,version,builds)
    print('route PASS',sum(x['passed'] for x in stats.values()),flush=True)
    for m,p in plans.items():
        folder=out/m
        old=m==b.anchor
        if old:
            for r in p['rows'].values():assert set(r.pop('parents'))=={r['parent']}
        variants=builds[m][1]
        data,header=b.rt.emit(p,variants,version,old)
        prefix=PREFIX+m+'/'
        assert data==files[prefix+'operation_painter_profiles.lua'].replace(base['versions'][m].encode(),version.encode())
        with (folder/'compile.log').open('w',encoding='utf8') as log, contextlib.redirect_stdout(log):
            module=b.rt.build(p,variants,version,old,folder,False)
        for k,x in module.items():
            if k.startswith(PREFIX):files[prefix+k[len(PREFIX):]]=x
    report=copy.deepcopy(base)
    report.update(zip='OperationPainter_0.9.13_Grouped.zip',manual_acceptance=False,build=buildid,checks=stats,
        versions={m:version for m in plans},files={k:v.sha(x) for k,x in files.items()})
    report['sources']={k:v.sha((b.home/k).read_bytes()) for k in [*base['sources'],'OperationPainter/native/operation_painter_compat.h']}
    assert all(report['files'][k]==h for k,h in base['files'].items() if k.startswith(GROUP))
    archive=out/report['zip']
    data=b.verify.pack(files)
    archive.write_bytes(data)
    report['sha256']=v.sha(data)
    validate(archive,files,out)
    v.check(report,archive)
    (b.home/'dist'/report['zip']).write_bytes(data)
    (b.home/'baseline/candidate.json').write_text(json.dumps(report,indent=2),'utf8')
if __name__=='__main__':run()
