"""Isolated, synthetic AC8 manager and two rows; pass the actual 5.4 arguments.
Run only in the compiler's temporary directory. No reading or writing a game process."""
import ctypes as c
import struct
from lupa.lua54 import LuaRuntime

lua=LuaRuntime(unpack_returned_tuples=True)
def load(dll):
    return lua.execute('local f=assert(package.loadlib(...,"operation_painter_path"));return function(...) local v=f(...);return v end',dll)

host=load('OperationPainterPaths.dll')
visit=load('OperationPainterFixture.dll')
manager=c.create_string_buffer(0x300)
rows=c.create_string_buffer(0x108*2)
ptr=c.addressof(rows)+0x108+8
a=0x110
struct.pack_into('<Qii',manager,0x2a8,c.addressof(rows),2,2)
old=(14,15)
new=(90,91)
def args(sid,op):
    return [c.addressof(manager),ptr,sid,*old,*new,op,0x534e5032,7,6,5,4,3,2,1]
def call(sid,op):return visit(*args(sid,op))

def init(sid):
    rows.raw=bytes(c.sizeof(rows))
    struct.pack_into('<i',rows,a-8,sid)
    struct.pack_into('<i',rows,a+8,sid)
    struct.pack_into('<4I',rows,a+0x38,old[0],0,old[1],0)
    # Bytes observed as an invalid FString length by 0.9.1.
    struct.pack_into('<I',rows,a+0x58,0x01010100)
    assert struct.unpack_from('<QI',rows,a+0x50)==(0,0x01010100)
    return rows.raw

for slot in (12,13,14,15,21,25,31,35,41,45,55):
    key=30000001+1000*slot
    saved=init(key)
    assert host(*args(key,2))==5 and rows.raw==saved
    assert call(key,0)==1 and rows.raw==saved
    assert call(key,2)==2 and call(key,0)==2 and call(key,2)==2
    target=bytearray(saved)
    struct.pack_into('<4I',target,a+0x38,new[0],0,new[1],0)
    assert rows.raw==bytes(target)
    assert call(key,1)==1 and call(key,0)==1 and rows.raw==saved

for bad in (0,30051001,30004001,30011001,30002001,31012001):
    saved=init(bad)
    assert call(bad,2)==4 and rows.raw==saved

for off,expected in ((-8,4),(8,4),(0x30,6),(0x34,6),(0x38,3),(0x3c,3),(0x40,3),(0x44,3),(0x50,4)):
    init(key)
    struct.pack_into('<I',rows,a+off,7777)
    saved=rows.raw
    assert call(key,2)==expected and rows.raw==saved
saved=init(key)
for addr in (0,ptr-8,ptr-0x108,ptr+0x108,ptr+1):
    ar=args(key,2);ar[1]=addr
    assert visit(*ar)==4 and rows.raw==saved
for pos,value in ((8,0),(10,1),(1,'bad')):
    ar=args(key,2);ar[pos]=value
    assert visit(*ar) is None and rows.raw==saved


# Wire the real route.lua into the native visitor with only the engine objects mocked.
from pathlib import Path
import json
import sys
root=Path(__file__).resolve().parents[1]
evidence=Path(sys.argv[1])
profiles={int(k):v for k,v in json.loads((evidence/'OperationPainter_variants.json').read_text("utf8")).items()}
assert set(profiles)=={2,3,4}
variants=profiles[2]
assert set(variants)==set('012 013 014 015 021 025 031 035 041 045 055'.split())
scripts=Path(sys.argv[2])
lua.globals().Profiles=lua.table_from(profiles,recursive=True)
lua.globals().Variants=lua.globals().Profiles[2]
lua.globals().modFiles=lua.table_from({p.name:p.read_text('utf8') for p in scripts.glob('*.lua')})
lua.execute('function dofile(s) return assert(load(assert(modFiles[s:match("[^/]+$")]), "@"..s))() end')
# Historical harness asserts every internal event. Test the real bounded log separately.
lua.globals().modFiles['operation_painter_log.lua']=(root/'tests/operation_painter_trace.lua').read_text('utf8')
lua.globals().Visitor=visit
lua.globals().Manager=c.addressof(manager)
rows=c.create_string_buffer(0x108*13)
struct.pack_into('<Qii',manager,0x2a8,c.addressof(rows),13,13)
names,addresses={},{}
def names_at(path):
    return tuple(names.setdefault(k,len(names)+200) for k in path.split('.'))
for i,(slot,x) in enumerate(sorted(variants.items())):
    offset=0x108*(i+1)+8
    sid=30000001+int(slot)*1000
    addresses[sid]=c.addressof(rows)+offset
    struct.pack_into('<i',rows,offset-8,sid)
    struct.pack_into('<i',rows,offset+8,sid)
    stock=names_at(x['source'])
    struct.pack_into('<4I',rows,offset+0x38,stock[0],0,stock[1],0)
    struct.pack_into('<I',rows,offset+0x58,0x01010100)
original=bytes(rows)
expected={1:original}
for profile,group in profiles.items():
    assert set(group)==set(variants)
    image=bytearray(original)
    for i,(slot,x) in enumerate(sorted(group.items())):
        assert x['source']==variants[slot]['source']
        assert len({x['source'],*(p[slot]['path'] for p in profiles.values())})==4
        target=names_at(x['path'])
        struct.pack_into('<4I',image,0x108*(i+1)+8+0x38,target[0],0,target[1],0)
    expected[profile]=bytes(image)
assert len(set(expected.values()))==4
lua.globals().NameDictionary=lua.table_from(names)
lua.globals().Addresses=lua.table_from(addresses)
def validate(profile):
    assert type(profile) is int and bytes(rows)==expected[profile],profile
lua.globals().Validate=validate
h=(root/'tests/operation_painter_harness.lua').read_text('utf8')
lua.execute(h+"""
for name,i in pairs(NameDictionary) do indices[name]=i;strings[i]=name end
local fakeLoader=package.loadlib
package.loadlib=function(path,symbol)
    if symbol=="operation_painter_path" then return Visitor end
    return fakeLoader(path,symbol)
end
selection=2;fresh("001_sub")
local mgr=engine.gi.InformationManager_
mgr.index=Manager
local map=mgr.SkinDataMap_
for id,ptr in pairs(Addresses) do map[id].GetStructAddress=function()return ptr end end
for i=1,2 do
    local first=#loglines+1
    scene("hangar");worldcb();tick(6)
    assert(has("ROUTE_ON rows=11",first),loglines[#loglines])
    Validate(2)
    picker();tick(10);Validate(1)
    assert(combo and combo.sel==1)
    local plane=actor("display","012")
    local c=make("LiveSkinMaterialComplition","/Mock/Completion")
    c.CachedHangarPlane=plane
    plane.SkinComplition=c
    local count=0
    function c:OnCompleteLoadDecal(id,items)
        assert(id==1 and #items==1)
        local desc=assert(lookup[items[1].name])
        assert(desc.slot=="012")
        Validate(desc.profile)
        local m=buildMid("012",items[1]:K2_GetTextureParameterValue("Basecolor").name,
                              items[1]:K2_GetTextureParameterValue("Livemap").name)
        m.Parent=items[1];put(plane,m);notify("Engine.MaterialInstanceDynamic",m)
        assert(plane.PlaneBodyMesh[1]==m and plane.PlaneBodyMesh[2]==m)
        count=count+1
    end
    begin(plane);tick(6);Validate(1)
    assert(count==1 and plane.BaseDecalMID.Parent.name==Variants["012"].path)
    -- Begin at II. Visit each of the 12 directed transitions once, ending at II.
    local seen={}
    for step,destination in ipairs({1,2,3,1,3,4,1,4,3,2,4,2}) do
        local edge=selection*10+destination
        assert(selection~=destination and not seen[edge])
        seen[edge]=true
        flip(destination);Validate(1)
        local target=destination==1 and Variants["012"].source or Profiles[destination]["012"].path
        assert(count==step+1 and selection==destination and combo.sel==destination-1)
        assert(plane.BaseDecalMID.Parent.name==target)
        assert(plane.PlaneBodyMesh[1]==plane.BaseDecalMID and plane.PlaneBodyMesh[2]==plane.BaseDecalMID)
    end
    page.hidden=true;tick(8);Validate(2)
    world.name=obj("/Game/Maps/Menu/PL_MainMenu")
    worldcb();tick(10);Validate(1)
    groups.LiveUILocalDataManager[1].dead=true
    assert(not has("DISABLED") and not has("ROUTE_ERROR") and forbidden==0)
end
""","OperationPainter/Scripts/")
print("OK")
