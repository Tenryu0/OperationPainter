"""Operation Painter. Build only approved MIC variants and verify complete IoStore pairs.

The 0.9.5 Zen export/import algorithm and v3 package store are unchanged.
All original identifiers and protection decisions come from the checked plan.
"""
from pathlib import Path
import json
import re
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'phase2')]
from namehash import name_hash,ue_id
from reader import Package,get,paks,package_id,qk,uk,sha
from parse import MIC,material

from reader import settings
RT=Path(settings['retoc'])
RET_HASH='a145f3557ec60b163ed1b78b2f380232d2753fa30350c8013c98e171db3ae7e7'
MOUNT='../../../'
PARAMS=('Basecolor','Livemap')

def le(fmt,*args):return struct.pack('<'+fmt,*args)
def leaf(name):return name.rsplit('/',1)[-1]
def ref(name):return name+'.'+leaf(name)
def cid(code,kind):return le('QBBBB',code,0,0,0,kind).hex()
def names(items):
    data=''.join(items).encode('ascii')
    return (le('IIQ',len(items),len(data),0xc1640000)+
            b''.join(le('Q',name_hash(s)) for s in items)+
            b''.join(struct.pack('>H',len(s)) for s in items)+data)

def package(obj):
    path=obj.split('.',1)[0]
    assert path.startswith('/Game/') and obj==ref(path),obj
    return path

def asset_path(model,roman,slot):
    assert re.fullmatch(r'[A-Za-z0-9_]+',model)
    assert re.fullmatch(r'[IV]+',roman) and re.fullmatch(r'[0-9]{3}',slot)
    return f'/Game/OperationPainter/{model}/{roman}/Materials/MI_OperationPainter_{model}_{roman}_{slot}_Decal'

def container(model,roman):
    folder=f'OperationPainter_{model}_{roman}'
    stem=folder+'_P'
    return stem,f'IoStoreLoaderMod/{folder}/{stem}'

def export_hash(p):
    assert len(p.exports)==1 and p.exports[0][0]==leaf(p.path)
    value=qk(p.d,p.h[8]+56)
    assert value==ue_id(leaf(p.path))
    return value

def prefix(local):
    data=names(local)
    pad=(-52-len(data))%8
    return data+le('Q',pad)+bytes(pad)+le('Q',0)

def dependency_names(deps):
    return names(deps)+bytes(4*len(deps))

def import_slots(p,lookup=get):
    # Each imported asset specifies independent indices into the package-ID
    # array and the local public-hash array. Their order is not interchangeable.
    indices={}
    for (entry,) in struct.iter_unpack('<Q',p.d[p.h[7]:p.h[8]]):
        if entry>>62==2:
            dep=(entry>>32)&0x3fffffff
            h=entry&0xffffffff
            assert dep not in indices
            indices[dep]=h
    assert set(indices)==set(indices.values())==set(range(len(p.deps)))
    assert p.h[7]-p.h[6]==8*len(indices)
    for i,j in indices.items():
        assert qk(p.d,p.h[6]+8*j)==export_hash(lookup(p.deps[i])),p.deps[i]
    return indices


def rewrite_imports(stock,dest,replace,lookup):
    h,raw=stock.h,stock.d
    assert set(replace)<=set(stock.deps) and dest not in stock.deps
    renames={stock.path:dest,leaf(stock.path):leaf(dest)}
    renames.update({leaf(src):leaf(dst) for src,dst in replace.items() if leaf(src) in stock.names})
    assert all(stock.names.count(x)==1 for x in renames)
    local=[renames.get(x,x) for x in stock.names]
    deps=[replace.get(x,x) for x in stock.deps]
    assert len(set(deps))==len(stock.deps)
    assert set(deps)-set(stock.deps)==set(replace.values())
    # Change the two corresponding public import hashes, the stream names in
    # the local name batch and the one export's own identity. Keep every import
    # index including the two negative texture references at its original slot.
    tables=bytearray(raw[h[6]:h[12]])
    indices=import_slots(stock)
    for i,d in enumerate(stock.deps):
        if d in replace:
            struct.pack_into('<Q',tables,indices[i]*8,export_hash(lookup(replace[d])))
    struct.pack_into('<Q',tables,h[8]-h[6]+56,ue_id(leaf(dest)))
    head=list(h)
    first=prefix(local)
    delta=52+len(first)-h[6]
    for i in range(6,13): head[i]+=delta
    # h[5] is the original cooked coordinate origin. No bulk data or export
    # offsets in that coordinate space are changed. h[1] is the new Zen size.
    deps_blob=dependency_names(deps)
    head[1]=head[12]+len(deps_blob)
    data=le('13I',*head)+first+tables+deps_blob+raw[h[1]:]
    return data

def store_header(stem,ordered,variants):
    n=len(ordered)
    entries=bytearray()
    ids=bytearray()
    imports=bytearray()
    for i,slot in enumerate(ordered):
        ids+=le('Q',ue_id(package(variants[slot]['path'])))
        deps=variants[slot]['dependencies']
        # v3 imported-package offsets start at each 16-byte entry, not at
        # its offset word. See the local loader.c CheckHeader validation.
        entries+=le('4I',len(deps),16*(n-i)+len(imports),0,0)
        imports+=le(f'{len(deps)}Q',*(ue_id(d) for d in deps))
    return le('4sIQI',b'nCoI',3,ue_id(stem),n)+ids+le('I',len(entries)+len(imports))+entries+imports+bytes(32)

def check_store(stem,header,ordered,variants,listing):
    n=len(ordered)
    assert struct.unpack_from('<4sIQI',header)==(b'nCoI',3,ue_id(stem),n)
    start=24+8*n
    size=uk(header,start-4)
    assert len(header)==start+size+32 and header[-32:]==bytes(32)
    tail=16*n
    for i,slot in enumerate(ordered):
        asset=package(variants[slot]['path'])
        assert qk(header,20+8*i)==package_id(asset)
        count,off,sh,so=struct.unpack_from('<4I',header,start+i*16)
        assert sh==so==0 and i*16+off==tail and tail+8*count<=size
        expected=tuple(package_id(dep) for dep in variants[slot]['dependencies'])
        actual=struct.unpack_from(f'<{count}Q',header,start+tail)
        line,=[row for row in listing.splitlines() if cid(package_id(asset),1) in row]
        assert 'ExportBundleData' in line and asset[6:]+'.uasset' in line
        assert tuple(map(int,re.findall(r'FPackageId\((\d+)\)',line)))==expected==actual
        tail+=8*count
    assert tail==size
    return (tail-16*n)//8

def read16(n):return (n+15)&~15

def records(toc,cas,aligned,n_chunks):
    assert toc[:16]==b'-==--==--==--==-' and toc[16]==6
    size,n,count,stride,methods,_,chunk_size,_,partitions=struct.unpack_from('<9I',toc,20)
    assert (size,n,count,stride,methods,chunk_size,partitions)==(144,n_chunks,n_chunks,12,0,65536,1)
    assert all(struct.unpack_from('<I',toc,pos)[0]==0 for pos in (84,96))
    start=size+n*22
    result=[]
    prev=0
    for i in range(count):
        cid=toc[size+i*12:size+i*12+12]
        logical=size+12*n+i*10
        b=start+i*stride
        phys=int.from_bytes(toc[b:b+5],'little')
        length=int.from_bytes(toc[b+5:b+8],'little')
        assert int.from_bytes(toc[b+8:b+12],'little')==length and 0<length<=chunk_size
        assert int.from_bytes(toc[logical:logical+5],'big')==i*chunk_size
        assert int.from_bytes(toc[logical+5:logical+10],'big')==length
        assert phys==prev and phys+length<=len(cas)
        payload=cas[phys:phys+length]
        if cid[11]==6:assert payload[:4]==b'nCoI'
        else:assert cid[11]==1
        end=phys+read16(length)
        if aligned:
            assert phys%16==0 and end<=len(cas)
            assert cas[phys+length:end]==bytes(end-phys-length)
        result.append(dict(block=i,id=cid.hex(),toc_pos=b,offset=phys,size=length,
                           aligned_bytes=read16(length),end=end,sha256=sha(payload)))
        prev=end if aligned else phys+length
    assert prev==len(cas)
    assert sum(r['id'].endswith('06') for r in result)==1
    return result


def align(src,old,chunks,stem):
    # Guard with the computed chunk set, not sizes specific to one aircraft.
    before=records(src,old,False,len(chunks))
    assert qk(src,56)==ue_id(stem)
    assert {r['id']:r['sha256'] for r in before}=={k:sha(v) for k,v in chunks.items()}
    header,=[r for r in before if r['id'].endswith('06')]
    assert header['id']==cid(ue_id(stem),6) and qk(old,header['offset']+8)==ue_id(stem)
    toc=bytearray(src)
    cas=bytearray()
    for r in before:
        b,pos,n=r['toc_pos'],r['offset'],r['size']
        toc[b:b+5]=len(cas).to_bytes(5,'little')
        cas+=old[pos:pos+n]
        cas+=bytes((-n)%16)
    toc,cas=bytes(toc),bytes(cas)
    after=records(toc,cas,True,len(chunks))
    assert [(r['id'],r['size'],r['sha256']) for r in before]==[(r['id'],r['size'],r['sha256']) for r in after]
    assert all(i in {r['toc_pos']+j for r in before for j in range(5)} for i,(a,b) in enumerate(zip(src,toc)) if a!=b)
    return toc,cas,after

def run(wd,*args):
    p=subprocess.run([str(RT),*map(str,args)],cwd=wd,capture_output=True,timeout=120)
    text=(p.stdout+p.stderr).decode('utf8','replace').replace(str(wd),'.').strip()
    if p.returncode:
        raise RuntimeError(f'retoc {args[0]} failed: {text[:1200]}')
    return text

def stock_index():
    # One pass over audited local TOC identifiers only. No bulk payload reads.
    index=set()
    audit=json.loads((ROOT/'evidence/audit.json').read_text('utf8'))['stock_tocs']
    for name,facts in audit.items():
        data=(paks/name).read_bytes()
        assert data[:16]==b'-==--==--==--==-' and data[16]==6,name
        start,count=struct.unpack_from('<II',data,20)
        assert start>=100 and start+count*22<=len(data)
        index.update(qk(data,i) for i in range(start,start+count*12,12) if data[i+11]==1)
    return index,len(audit)

def manifest(variants):
    return {'chunk_paths':{cid(package_id(package(x['path'])),1):
            MOUNT+'Live/Content/'+package(x['path'])[6:]+'.uasset' for x in variants.values()},
            'version':'OnDemandMetaData','mount_point':MOUNT}

def readback(wd,stem,toc,cas,variants,records_expected):
    assert qk(toc,56)==ue_id(stem)
    assert records(toc,cas,True,len(variants)+1)==records_expected
    try:
        records(toc,cas[:-1],True,len(variants)+1)
    except AssertionError:
        pass
    else:
        raise ValueError('Accepted truncated UCAS')
    path=wd/(stem+'.utoc')
    path.write_bytes(toc)
    path.with_suffix('.ucas').write_bytes(cas)
    info=run(wd,'info',path)
    listing=run(wd,'list','--path','--store','--hash','--size',path)
    verification=run(wd,'verify',path)
    assert 'verified' in verification and listing.count('ExportBundleData')==len(variants)
    run(wd,'unpack-raw',path,wd/'round')
    raw={p.name:p.read_bytes() for p in (wd/'round/chunks').iterdir()}
    assert {k:sha(v) for k,v in raw.items()}=={r['id']:r['sha256'] for r in records_expected}
    m=manifest(variants)
    actual=json.loads((wd/'round/manifest.json').read_text('utf8'))
    assert actual['chunk_paths']==m['chunk_paths'] and actual['mount_point']==MOUNT
    ordered=sorted(variants,key=lambda s:int(variants[s]['package_id'],16))
    hc=cid(ue_id(stem),6)
    imports=check_store(stem,raw[hc],ordered,variants,listing)
    for x in variants.values():
        blob=raw[cid(package_id(package(x['path'])),1)]
        assert sha(blob)==x['sha256']
        parsed=Package(blob)
        assert parsed.path==package(x['path']) and parsed.deps==x['dependencies']
        assert sha(blob[parsed.h[1]:])==x['export_payload_sha256']
        assert ref(material(parsed)['parent'])==x['parent']
        assert export_hash(parsed)==int(x['public_hash'],16)
    return imports,'\n'.join([info,listing,verification])

def check_tool():
    if not __debug__:
        raise RuntimeError('Run Operation Painter without -O')
    if sha(RT.read_bytes())!=RET_HASH:
        raise RuntimeError('Unexpected retoc build')
