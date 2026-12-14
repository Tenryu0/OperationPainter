"""Read-only UE5.4 cooked UE properties for the fields verified on this build."""
from reader import *
class Stream:
    def __init__(self,p,offset=0):
        self.p=p
        self.b=p.exports[0][1]
        self.j=offset
    def take(self,n):
        assert 0<=n<=len(self.b)-self.j,(n,self.j,len(self.b))
        self.j+=n
        return self.b[self.j-n:self.j]
    def num(self,n=4,signed=False):return int.from_bytes(self.take(n),'little',signed=signed)
    def name(self):
        pos=self.j
        self.take(8)
        return self.p.fname(self.b,pos)
    def string(self):
        n=self.num(signed=True)
        if not n:return ''
        s=self.take(abs(n)*(2 if n<0 else 1)).decode('utf-16le' if n<0 else 'utf8')
        assert s.endswith('\0')
        return s[:-1]
    def soft(self):
        pkg=self.name()
        name=self.name()
        sub=self.string()
        return pkg+'.'+name+(':'+sub if sub else '')
    def props(self):
        # UE unversioned property fragments (bit 7 zero mask, bit 8 last).
        idx=count=0; result={}
        while True:
            frag=self.num(2)
            idx+=frag&127
            for _ in range(frag>>9):
                result[idx]=count if frag&128 else None
                if frag&128:count+=1
                idx+=1
            if frag&256:break
        mask=self.num(0 if not count else 1 if count<=8 else 2 if count<=16 else (count+31)//32*4)
        return {k:(v is None or not(mask>>v&1)) for k,v in result.items()}
    def ref(self):
        pos=self.j
        n=self.num(signed=True)
        if not n:return ('',n,'',pos)
        path,key=self.p.resolve(n)
        return path,n,key,pos

def skins(p,first):
    st=Stream(p,first-4)
    count=st.num()
    wanted={}
    fields=list(json.loads((project/'studio52/evidence.json').read_text(encoding='utf8'))['主程序所含字段布局节选']['LiveSkinDataTable'])
    assert len(fields)==20
    for i in range(count):
        start=st.j
        row=st.name()
        flags=st.props()
        assert list(flags)==list(range(20))
        d={}
        for k,f in enumerate(fields):
            if k in [0,18]: v=st.num(signed=True) if flags[k] else 0
            elif k in [1,2,15,16,19]: v=st.string() if flags[k] else ''
            elif k in [3,14,17]: v=st.soft() if flags[k] else ''
            else:v=st.num(1) if flags[k] else 0
            d[f]=v
        sid=d['SkinID']
        if not sid or d['PlaneStringID'].lower()=='su33' or sid//10**6==30:
            assert sid not in wanted and int(row.split('_')[-1])==sid
            wanted[sid]={'row':row,'start':start,**d}
    assert st.j==len(st.b)
    return count,wanted
def mapping():
    ui=get('/Game/Datatables/UI/DA_LiveUIInformationSettings')
    st=Stream(ui,4)
    st.props()
    chosen={}
    for _ in range(2):
        assert st.num()==0
        for n in range(st.num()):
            key=st.name()
            ref=st.ref()
            if 'NarrativeSkin' in key:chosen[key]=ref[0]
    assert chosen=={'ELiveUIInformationDataAssets::NarrativeSkinSettings':DA}
    p=get(DA)
    st=Stream(p,4)
    assert st.props()=={0:True} and st.num()==0
    pilots={}
    for _ in range(st.num()):
        pilot=st.name().split('::')[1]
        assert st.props()=={0:True} and st.num()==0
        m={}
        for n in range(st.num()):
            phase=st.name().split('::')[1]
            m[phase]=st.string()
        pilots[pilot]=m
    assert st.num()==0 and st.j==len(st.b)
    return pilots
MIC=0x7f7253ab5570e48f
rootmat='/Game/Base/Material/Vechicle/MP/MP_Live_Vehicle_Base_UDIM'
common='/Game/Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Decal'
air=P+'/Materials/Common/MP_PP0030_su33_Decal'
narr=P+'/Materials/Common/MI_PP0030_su33_Narrative_Decal'
shadow=P+'/Materials/Common/MI_PP0030_su33_Shadow_Decal'
def material(p,spans=None):
    assert qk(p.d,p.h[8]+32)==MIC
    st=Stream(p,4)
    top=st.props()
    assert next(iter(top))==10 and top[10]
    parent=st.ref()
    arrays={};details={};extra={}
    for idx,present in top.items():
        if idx==10 or not present:continue
        if idx==11:
            # Build 26581806 MaterialOverrideNanite, reflected descriptor 231809968.
            start=st.j
            enabled=st.num()
            assert enabled in (0,1)
            override=st.ref()
            assert override[1]==0 or (override[1]<0 and override[0] and override[2])
            assert st.props()=={}, "unsupported Nanite override fields"
            extra['nanite']={'enabled':bool(enabled),'index':override[1],
                'raw':st.b[start:st.j].hex(),'shares_parent':override[1]==parent[1]}
            continue
        if idx==12:
            assert st.num(1) in (0,1)
            continue
        if idx>17:break
        assert idx in (14,15,17),(idx,top)
        kind={14:'scalar',15:'vector',17:'texture'}[idx]
        params={}
        count=st.num()
        assert count<400
        for k in range(count):
            fields=st.props()
            assert set(fields)=={0,1,2} and fields[0]
            desc=st.props()
            assert desc=={0:True,1:True,2:True}
            name=st.name()
            assoc=st.num(1);index=st.num(signed=True)
            assert assoc==2 and index==-1 and name not in params
            off=st.j
            if kind=='texture':
                ref=st.ref() if fields[1] else ('',0,'',off)
                val=ref[0]
            elif kind=='scalar':
                val=struct.unpack('<f',st.take(4))[0] if fields[1] else 0
            else:
                val=struct.unpack('<4f',st.take(16)) if fields[1] else (0,)*4
            guid=st.take(16).hex() if fields[2] else ''
            if kind=='texture':details[name]=(off,ref[1],ref[2],guid)
            if spans is not None and fields[1] and kind in ('vector','scalar'):
                spans[kind,name]=(off,guid)
            params[name]=val
        arrays[kind]=params
    return {'parent':parent[0],'parent_hash':parent[2],'parent_offset':parent[3],'params':arrays,'texture_refs':details,**extra}
