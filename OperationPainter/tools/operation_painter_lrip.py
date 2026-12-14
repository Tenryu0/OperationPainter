"""First article qualification. Candidate inputs never become approval records."""
import json, re, sys, zipfile, tempfile, time, traceback
from pathlib import Path
import operation_painter_index as ix
import operation_painter_runtime as rt
import operation_painter_verify as v
import operation_painter_assets as assets
from operation_painter_verify import load,sha
from operation_painter_runtime import ROOT,PREFIX
C=ROOT/'config'
E=ROOT.parent/'build'
def save(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n','utf8')

def graphs(plan,folder,stock):
    from operation_painter_inheritance import variant,inspect
    model=plan['model']
    refs=load(folder/'OperationPainter_index.json')['materials']
    guards={x.casefold() for g in plan['protected'].values() for x in g}
    groups,variants,observed={}, {}, {}
    for n,profile in enumerate(plan['profiles'],1):
        group,files={},{}
        for slot,r in plan['rows'].items():
            src=assets.package(r['source'])
            assert sha(ix.get(src).d)==r['sha256']
            if n==1:
                layers,tex,_=inspect(src,ix.get,{})
                parent=ix.obj(layers[1])
                assert parent==r['parent']
                r['parents']=[parent]
                path=src
            else:
                path=assets.asset_path(model,profile['roman'],slot)
                donor=refs[profile['donor']]['layers'][0]
                nodes,d=variant(src,path,donor,guards)
                tex=d['effective']
                parent=ix.obj(d['parent'])
                r['parents'].append(parent)
                assert d['chain']==refs[slot]['layers']
                for k,p in nodes.items():
                    assert k not in files and ix.package_id(k) not in stock
                    assert all(ix.package_id(dep) in stock or dep in nodes for dep in p.deps)
                    files[k]=p
                group[slot]=dict(source=r['source'],path=ix.obj(path),parent=parent,sha256=sha(nodes[path].d))
            assert all(ix.obj(tex[k])==profile[k] for k in ('Basecolor','Livemap','Normalmap'))
            assert all(tex.get(k)==val for k,val in refs[slot]['textures'].items() if k not in assets.PARAMS)
            observed[ix.obj(path)]=dict(parent=parent,t={k:ix.obj(x) for k,x in tex.items() if x})
        if n>1:
            groups[n]=files
            variants[n]=group
    return groups,variants,observed

def check_all(plans,anchor,version):
    from lupa.lua54 import LuaRuntime
    stock,_=assets.stock_index()
    builds={m:graphs(p,E/m,stock) for m,p in plans.items()}
    return check_routes(plans,anchor,version,builds)

def check_routes(plans,anchor,version,builds):
    from lupa.lua54 import LuaRuntime
    lua=LuaRuntime(unpack_returned_tuples=True)
    run=lua.execute("""
    return function(P,route,assets,foreign)
      local R={valid=function(x)return x~=nil end,isa=function()return true end,
        read=function(o,k)return o.t[k] end,path=function(o)return o.path end}
      local sys={}
      local bad
      function R.sys()return sys end
      function sys:MakeSoftObjectPath(k)return k end
      function sys:Conv_SoftObjPathToSoftObjRef(k)return k end
      function sys:LoadAsset_Blocking(k)
        local d=assert(assets[k])
        return {path=k,t=d.t,Parent={path=bad or d.parent}}
      end
      package.loadlib=function()return function()error("bridge")end end
      local M=route(P,R,function()end,'')
      local resolve
      for i=1,32 do
        local name,v=debug.getupvalue(M.check,i)
        if name=="resolve" then resolve=v end
      end
      assert(resolve)
      local passed,rejected,distinct=0,0,0
      for s,row in pairs(P.rows) do
        assert(#row.parents==#P.profiles)
        for n,path in ipairs(row.paths) do
          bad=nil
          local actual=assets[path].parent
          assert(actual==row.parents[n] and resolve(row,n).path==path)
          passed=passed+1
          local function reject(value)
            bad=value
            local ok,msg=pcall(resolve,row,n)
            assert(not ok and tostring(msg):find('mic_parent_'..s,1,true),msg)
            rejected=rejected+1
          end
          reject(actual..'_BadObject')
          reject('/Game/Wrong/'..actual:match('[^/]+$'))
          reject(foreign)
          for j,other in ipairs(row.parents) do
            if j~=n and other~=actual then reject(other) distinct=distinct+1 end
          end
        end
      end
      return passed,rejected,distinct
    end
    """)
    stats={}
    for m,plan in plans.items():
        groups,variants,observed=builds[m]
        data,_=rt.emit(plan,variants,version,m==anchor)
        scripts=rt.runtime_scripts(len(plan['profiles']),True)
        policy,route=[lua.execute(scripts[PREFIX+'operation_painter_'+k+'.lua']) for k in ('policy','route')]
        foreign=next(p['rows']['012']['parents'][1] for i,p in plans.items() if i!=m)
        passed,rejected,cross=run(policy(lua.execute(data)),route,lua.table_from(observed,recursive=True),foreign)
        assert passed==len(plan['rows'])*len(plan['profiles'])
        stats[m]=dict(passed=passed,rejected=rejected,distinct_cross_slot=cross)
        save(E/m/'OperationPainter_parents.json',{s:r['parents'] for s,r in plan['rows'].items()})
    save(E/'OperationPainter_all_routes.json',stats)
    return builds,stats

def pack_graph(model,roman,nodes,folder):
    a=assets
    stem,base=a.container(model,roman)
    ordered=sorted(nodes,key=a.ue_id)
    group,chunks={},{}
    for path in ordered:
        pkg=nodes[path]
        assert pkg.path==path and path.startswith('/Game/OperationPainter/'+model+'/'+roman+'/Materials/')
        group[path]=dict(path=ix.obj(path),package_id=f'{a.package_id(path):016x}',
            dependencies=pkg.deps,public_hash=f'{a.export_hash(pkg):016x}',sha256=sha(pkg.d),
            parent=ix.obj(ix.material(pkg)['parent']),export_payload_sha256=sha(pkg.d[pkg.h[1]:]))
        chunks[a.cid(a.package_id(path),1)]=pkg.d
    chunks[a.cid(a.ue_id(stem),6)]=a.store_header(stem,ordered,group)
    assert len(chunks)==len(nodes)+1
    with tempfile.TemporaryDirectory(dir=folder,prefix='operation_painter_graph_') as tmp:
        wd=Path(tmp)
        raw=wd/'raw'
        (raw/'chunks').mkdir(parents=True)
        for k,data in chunks.items():
            (raw/'chunks'/k).write_bytes(data)
        save(raw/'manifest.json',a.manifest(group))
        toc=wd/(stem+'.utoc')
        a.run(wd,'pack-raw',raw,toc)
        header,data,records=a.align(toc.read_bytes(),toc.with_suffix('.ucas').read_bytes(),chunks,stem)
        imports,log=a.readback(wd,stem,header,data,group,records)
        (folder/(stem+'_build.log')).write_text(log,'utf8')
    return {base+'.utoc':header,base+'.ucas':data},(stem,base,group,records,imports)
