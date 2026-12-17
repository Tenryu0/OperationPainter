"""Resolve actor configuration from stock table references and indexed packages."""
from functools import lru_cache
import sys,re
import operation_painter_index as ix
from operation_painter_runtime import ROOT

@lru_cache(None)
def sources():
    sys.path.insert(0,str(ROOT.parent))
    tables=[set(ix.get('/Game/Datatables/AI/DataInstance/'+t+'_WingmanAircraft').names)
            for t in ('DT','CDT')]
    composite=ix.get('/Game/Datatables/AI/DataInstance/CDT_WingmanAircraft')
    assert '/Game/Datatables/AI/DataInstance/DT_WingmanAircraft' in composite.deps
    tables[0]=set().union(*(ix.get(d).names for d in composite.deps))
    import json
    indexed={k:tuple(v) for k,v in json.loads((ROOT.parent/'evidence/actors.json').read_text('utf8')).items()}
    return tables,indexed

def actors(entry,body):
    tables,indexed=sources()
    result={}
    plane=entry['plane_id']
    full=re.fullmatch(r'PP0([0-9]{3}_[A-Za-z0-9_]+)',plane)
    if full and 'identity' not in entry:
        assert body.split('/')[-3]==plane, 'blueprint_body_owner'
    for role,prefix in [('player','BP_PlayerPlane_'),('display','BP_DisplayPlane_'),('wing','BP_WOP')]:
        def matches(s):
            leaf=s.rsplit('/',1)[-1]
            return (s.startswith('/Game/Blueprints/Vehicle/') and leaf.startswith(prefix)
                    and (leaf==entry['identity']['classes'][role] if 'identity' in entry
                         else leaf==prefix+('1'+full[1] if role=='wing' else plane) if full
                         else plane.casefold() in leaf.casefold().split('_')))
        if role=='display':
            paths=set(filter(matches,indexed))
        else:
            paths,other=[set(filter(matches,t)) for t in tables]
            assert paths==other,(role,paths,other)
        assert len(paths)==1,(role,paths)
        path,=paths
        pkg=ix.get(path)
        cls=path.rsplit('/',1)[-1]+'_C'
        assert pkg.path==path and pkg.deps.count(body.split('.')[0])==1,path
        if role!='display':assert all(cls in t for t in tables),path
        if role!='wing':
            assert indexed[path][0]==ix.package_id(path).to_bytes(8,'little').hex()+'00000001' and pkg.d,path
        i,=[i for i,(name,_) in enumerate(pkg.exports) if name==cls]
        assert ix.qk(pkg.d,pkg.h[8]+72*i+32)==0x6b62d0815847a520,path
        result[role]=path+'.'+cls
    return result
