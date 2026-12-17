"""Read selected AC8 cooked assets directly into memory. No game or Studio writes."""
import ctypes as C, struct, json, csv, re, hashlib, sys
from pathlib import Path
from functools import lru_cache
sys.dont_write_bytecode=True
out=Path(__file__).resolve().parent
project=out.parent
import os
settings=json.loads(os.environ.get('OP_PATHS') or (project/'local.json').read_text('utf-8-sig'))
from zen import Package as RawPackage, package_id
class Package(RawPackage):
    def __init__(self,data):
        super().__init__(data)
        self.path=self.fname(self.d,8)
        self.exports=[(self.fname(self.d,self.h[8]+72*i+16),blob) for i,(_,blob) in enumerate(self.exports)]
        if self.deps:
            at=self.h[12]+16+10*len(self.deps)+uk(self.d,self.h[12]+4)
            assert self.h[1]==at+4*len(self.deps)
            for i,s in enumerate(self.deps):
                num=uk(self.d,at+4*i)
                if num:self.deps[i]=s+'_'+str(num-1)
config=Path(settings['studio_settings'])
paks=Path(json.loads(config.read_text(encoding='utf-8-sig'))['paksDir'])
sha=lambda x:hashlib.sha256(x).hexdigest()
def save(name,data):
    (out/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def table(name,head,rows):
    with (out/name).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(head.split())
        w.writerows(rows)
def uk(d,p):
    return struct.unpack_from('<I',d,p)[0]
def sk(d,p):
    return struct.unpack_from('<i',d,p)[0]
def qk(d,p):
    return struct.unpack_from('<Q',d,p)[0]
def readcsv(f):
    with f.open(encoding='utf-8-sig') as a:return list(csv.DictReader(a))
P='/Game/Vehicles/Aircraft/PP/PP0030_su33'
G='/Game/Datatables/Information/'
DA='/Game/Datatables/UI/DA_NarrativeSkinDataAsset'
@lru_cache(maxsize=1)
def setup():
    cfg=json.loads(config.read_text(encoding='utf-8-sig'))
    assert Path(cfg['paksDir']).resolve()==paks.resolve()
    secret=cfg.get('aesKey','').strip().lower().removeprefix('0x')
    if not re.fullmatch('[a-f0-9]{64}',secret):raise RuntimeError('Studio read setting missing')
    bc=C.WinDLL('bcrypt')
    handle=C.c_void_p()
    k=C.c_void_p()
    mode='ChainingModeECB'
    assert bc.BCryptOpenAlgorithmProvider(C.byref(handle),'AES',None,0)==0
    assert bc.BCryptSetProperty(handle,'ChainingMode',mode,(len(mode)+1)*2,0)==0
    assert bc.BCryptGenerateSymmetricKey(handle,C.byref(k),None,0,bytes.fromhex(secret),32,0)==0
    dll=Path(settings['oodle'])
    assert sha(dll.read_bytes())=='6f5d41a7892ea6b2db420f2458dad2f84a63901c9a93ce9497337b16c195f457'
    dec=C.WinDLL(str(dll)).OodleLZ_Decompress
    dec.restype=C.c_ssize_t
    dec.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]+[C.c_uint32]*3+[C.c_uint64]*4+[C.c_void_p,C.c_size_t,C.c_uint32]
    return bc,k,dec
def decode(x):
    bc,k,_=setup()
    buf=C.create_string_buffer(len(x)); got=C.c_uint32()
    assert bc.BCryptDecrypt(k,x,len(x),None,None,0,buf,len(x),C.byref(got),0)==0 and got.value==len(x)
    return buf.raw
@lru_cache(maxsize=3)
def toc(i):
    if not __debug__:raise RuntimeError('Reader validation requires assertions')
    f=paks/f'pakchunk{i}-Windows.utoc'
    d=f.read_bytes()
    # The TOC is checked structurally and each accessed block is hashed below.
    h,n,bc,sz,methods,width,bs=struct.unpack_from('<7I',d,20)
    assert d[:16]==b'-==--==--==--==-' and d[16]==6 and h>=100
    assert 100<=h<=len(d) and 0<n<=(len(d)-h)//22 and bc>0
    assert sz==12 and 0<bs and methods==1 and width>=5 and uk(d,52)==1
    b=h+n*22+4*(uk(d,84)+uk(d,96))
    s=b+bc*sz+methods*width
    assert d[80]&6==6 and d[b+bc*sz:b+bc*sz+5]==b'Oodle'
    assert s+4<=len(d) and b>=h+n*22
    start=s+4+2*uk(d,s)
    assert start+bc*20+uk(d,48)==len(d)-33*n
    ix={d[h+j*12:h+j*12+12]:j for j in range(n)}
    assert len(ix)==n
    return d,ix,b,bs,start,f

def _span(d,ix,bs,c):
    # Export, bulk, optional bulk, mapped bulk, container header, shader library and shader.
    assert len(c)==12 and c[-1] in (1,2,3,4,6,8,9)
    j=ix[c]
    h=uk(d,20)
    assert 0<=j<len(ix)==uk(d,24) and d[h+j*12:h+j*12+12]==c
    pos=h+len(ix)*12+j*10
    off=int.from_bytes(d[pos:pos+5],'big')
    length=int.from_bytes(d[pos+5:pos+10],'big')
    assert off%bs==0 and length>0 and off+length<=uk(d,28)*bs
    return off//bs,length

def _block(d,a,expected,limit):
    offset=int.from_bytes(d[a:a+5],'little')
    count=int.from_bytes(d[a+5:a+8],'little')
    plain=int.from_bytes(d[a+8:a+11],'little')
    method=d[a+11]
    padded=(count+15)&~15
    assert count>0 and offset%16==0 and offset+padded<=limit
    assert plain==expected and method in (0,1) and (method or count==plain)
    return offset,count,padded,method

def blocks(i,c):
    """Verified streaming interface. Callers needing a contiguous package use chunk()."""
    if not __debug__:raise RuntimeError('Reader validation requires assertions')
    d,ix,b,bs,sig,f=toc(i)
    first,left=_span(d,ix,bs,c)
    with f.with_suffix('.ucas').open('rb') as u:
        limit=u.seek(0,2)
        for n in range(first,first+(left+bs-1)//bs):
            plain=min(bs,left)
            offset,count,size,method=_block(d,b+12*n,plain,limit)
            u.seek(offset)
            x=u.read(size)
            assert len(x)==size and hashlib.sha1(x).digest()==d[sig+n*20:sig+n*20+20]
            src=decode(x)[:count]
            if method:
                dst=C.create_string_buffer(plain+128)
                if setup()[2](src,count,dst,plain,1,1,0,0,0,0,0,None,0,3)!=plain:
                    raise RuntimeError('Studio read configuration or compression unsupported')
                src=dst.raw[:plain]
            assert len(src)==plain
            left-=plain
            yield src
        assert left==0

def chunk(i,c):
    from io import BytesIO
    out=BytesIO()
    for data in blocks(i,c):
        out.write(data)
    return out.getvalue()
seen={}
@lru_cache(maxsize=250)
def get(path):
    assert path.startswith('/Game/')
    cid=package_id(path).to_bytes(8,'little')+b'\0\0\0\1'
    for i in (10,0,20):
        if cid in toc(i)[1]:
            blob=chunk(i,cid)
            pkg=Package(blob)
            assert pkg.path.lower()==path.lower()
            seen[path]=(i,cid.hex(),len(blob),sha(blob))
            return pkg
    raise KeyError(path)
