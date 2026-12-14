"""Validate effective texture imports and construct independent cooked MIC graphs."""
import copy
from operation_painter_index import inheritance, rootmat
import operation_painter_assets as a

def inspect(path, lookup, origins):
    def read(key):
        p=lookup(key)
        assert p.path==key and a.export_hash(p)==a.ue_id(a.leaf(key))
        a.import_slots(p,lookup)
        return a.material(p)
    if not origins:
        return inheritance(path,read)
    # Check generated parents and textures against their actual stock owners.
    values,owners,chain={},{},[]
    while path!=rootmat:
        assert path not in chain
        chain.append(path)
        m=read(path)
        for k,value in m['params'].get('texture',{}).items():
            if k not in owners:
                owners[k],values[k]=path,value
        path=m['parent']
    return chain,values,owners

# Only the shared UDIM layout audited in Batch4. No inferred defaults.
MASK='/Game/Base/Texture/Common/T_UDIM_Mask'
FIELDS={'R_ColorFade_Weight','R_Roughness','G_Color_Weight','G_Color','B_Color_Weight','B_Roughness'}

def layer_plan(layers,tex,owners,donors,target,target_owners):
    import math,struct
    mask=tex.get('LayerMaskMap')
    assert mask==target.get('LayerMaskMap') or not (mask or target.get('LayerMaskMap')), 'mask mismatch'
    if not mask:return None,{}
    owner=owners['LayerMaskMap']
    assert mask==MASK and owner==target_owners['LayerMaskMap'] and donors[1]==owner
    assert owner in layers and owner.split('/Materials/')[0]==donors[0].split('/Materials/')[0]
    def effective(chain):
        result={}
        for src in chain:
            spans={}
            params=a.material(a.get(src),spans)['params']
            for kind in ('scalar','vector'):
                for name,v in params.get(kind,{}).items():
                    if name.startswith(('R_','G_','B_','A_')):
                        result.setdefault(name,(v,kind,src,spans.get((kind,name))))
        return result
    base=effective(layers); donor=effective(donors)
    assert base.keys()-donor.keys()=={'R_FadeColor'} and not donor.keys()-base.keys()
    assert FIELDS<=donor.keys()
    changes={}
    for name,(v,kind,src,span) in donor.items():
        old,other,path,loc=base[name]
        assert kind==other
        if old==v:continue
        assert name in FIELDS and path==owner and src==donors[0]
        assert span and loc and span[1]==loc[1] and int(span[1],16)
        assert kind==('vector' if name=='G_Color' else 'scalar')
        values=v if kind=='vector' else (v,)
        assert all(math.isfinite(x) for x in values)
        blob=struct.pack('<'+str(len(values))+'f',*values)
        assert a.get(src).exports[0][1][span[0]:span[0]+len(blob)]==blob
        changes[name]=(kind,loc[0],blob,v)
    return owner,changes

def variant(source,dest,donor,guards):
    layers,tex,owners=inspect(source,a.get,{})
    donors,target,to=inspect(donor,a.get,{})
    assert target['Normalmap']==tex['Normalmap']
    owner,patch=layer_plan(layers,tex,owners,donors,target,to)
    stop=max(layers.index(owners[k]) for k in a.PARAMS)
    if patch:stop=max(stop,layers.index(owner))
    generated,origins,redirect={},{},{}
    def lookup(key):
        return generated[key] if key in generated else a.get(key)
    expected_effective=dict(tex)
    for key in a.PARAMS:
        expected_effective[key]=target[key]
    for src in reversed(layers[:stop+1]):
        p=a.get(src)
        h=p.h
        assert h[0]==0 and h[4]==0x80002200 and h[9]-h[8]==72
        assert a.qk(p.d,h[8]+32)==a.MIC and a.qk(p.d,h[8])==0
        assert a.qk(p.d,h[8]+8)==len(p.d)-h[1]-4
        assert p.d[52:h[6]]==a.prefix(p.names) and p.d[h[12]:h[1]]==a.dependency_names(p.deps)
        path=dest if src==source else dest+'_Parent_'+a.sha(src.encode())[:16]
        assert path.startswith('/Game/OperationPainter/') and path not in generated
        changes={}
        original=a.material(p)
        expected=copy.deepcopy(original)
        parent=original['parent']
        if parent in redirect:
            changes[parent]=redirect[parent]
            expected['parent']=redirect[parent]
            expected['parent_hash']=f'{a.export_hash(lookup(redirect[parent])):016x}'
        for k in a.PARAMS:
            if owners[k]!=src:
                continue
            old,new=tex[k],target[k]
            assert old!=new and p.deps.count(old)==1
            _,idx,digest,_=original['texture_refs'][k]
            assert idx<0 and (-idx)*8<=h[8]-h[7]
            dep=p.deps.index(old)
            slot=a.import_slots(p)[dep]
            assert a.qk(p.d,h[7]+(-idx-1)*8)==((2<<62)|(dep<<32)|slot)
            assert int(digest,16)==a.export_hash(a.get(old))
            # Only rename a local stream name when actually serialized.
            assert [x for x in p.names if x.casefold()==a.leaf(old).casefold()] in ([],[a.leaf(old)])
            changes[old]=new
            expected['params']['texture'][k]=new
            off,i,_,guid=original['texture_refs'][k]
            expected['texture_refs'][k]=(off,i,f'{a.export_hash(a.get(new)):016x}',guid)
        assert not guards.intersection(a.ref(x).casefold() for x in [src,*p.deps,*changes.values()])
        blob=a.rewrite_imports(p,path,changes,lookup)
        payload=bytearray(p.d[h[1]:])
        if src==owner:
            assert p.exports[0][1]==payload[:-4]
            for name,(kind,off,raw,value) in patch.items():
                assert off+len(raw)<=len(payload)-4
                payload[off:off+len(raw)]=raw
                expected['params'][kind][name]=value
            blob=blob[:-len(payload)]+payload
        q=a.Package(blob)
        assert a.export_hash(q)==a.ue_id(a.leaf(path)) and q.path==path and a.package_id(path)==a.ue_id(path)
        assert q.deps==[changes.get(x,x) for x in p.deps]
        assert a.import_slots(q,lookup)==a.import_slots(p)
        assert q.d[q.h[1]:]==payload and q.d[q.h[7]:q.h[8]]==p.d[h[7]:h[8]]
        assert q.d[q.h[9]:q.h[12]]==p.d[h[9]:h[12]]
        assert q.d[52:q.h[6]]==a.prefix(q.names) and q.d[q.h[12]:q.h[1]]==a.dependency_names(q.deps)
        assert len(blob)==q.h[1]+len(q.exports[0][1])+4
        assert a.material(q)==expected
        generated[path],origins[path],redirect[src]=q,src,path
    chain,after,actual=inspect(dest,lookup,origins)
    assert [origins.get(x,x) for x in chain]==layers
    assert after==expected_effective and {k:origins.get(x,x) for k,x in actual.items()}==owners
    return generated,dict(source=source,chain=layers,owners=owners,effective=after,
                          path=dest,parent=a.material(generated[dest])['parent'],origins=origins,
                          hashes={k:a.sha(p.d) for k,p in generated.items()})
