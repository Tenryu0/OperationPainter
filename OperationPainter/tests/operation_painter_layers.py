from operation_painter_inheritance import inspect,layer_plan,MASK,FIELDS
import operation_painter_assets as a

def test_layers(plan,build,refs):
    groups,variants,_=build
    tested=0
    rejected=0
    def effective(layers,lookup):
        out={}
        for path in reversed(layers):
            params=a.material(lookup(path))['params']
            for kind in ('vector','scalar'):
                out.update(params.get(kind,{}))
        return out
    for n,group in groups.items():
        donor=refs[plan['profiles'][n-1]['donor']]['layers'][0]
        d,t,o=inspect(donor,a.get,{})
        args=inspect(refs['012']['layers'][0],a.get,{})
        for bad,owners in [(dict(t,LayerMaskMap=''),o),(dict(t,LayerMaskMap=MASK+'_wrong'),o),
                           (t,dict(o,LayerMaskMap=donor))]:
            try:layer_plan(*args,d,bad,owners)
            except AssertionError:rejected+=1
            else:raise AssertionError('accepted wrong layer input')
        def lookup(x):return group[x] if x in group else a.get(x)
        for slot,row in variants[n].items():
            assert slot!='051'
            origins={}
            cur=a.package(row['path'])
            for orig in refs[slot]['layers']:
                if cur not in group:break
                origins[cur]=orig
                cur=a.material(group[cur])['parent']
            layers,tex,_=inspect(a.package(row['path']),lookup,origins)
            assert [origins.get(x,x) for x in layers]==refs[slot]['layers']
            assert tex['LayerMaskMap']==MASK
            original=effective(refs[slot]['layers'],a.get)
            target=effective(d,a.get)
            result=effective(layers,lookup)
            assert result==dict(original,**{k:target[k] for k in FIELDS})
            assert all(tex[k]==v for k,v in refs[slot]['textures'].items() if k not in a.PARAMS)
            tested+=1
    assert tested==len(groups)*len(plan['rows']) and rejected==len(groups)*3
    return dict(passed=tested,rejected=rejected)
