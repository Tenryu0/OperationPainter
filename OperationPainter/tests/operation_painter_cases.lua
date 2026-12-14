-- Engine-side stubs consume a soft path first, then construct a new child MID.
local function manager() return engine.gi.InformationManager_ end
local function raw(slot) return manager().SkinDataMap_[30000001+tonumber(slot)*1000] end
local function path(slot) return raw(slot).link end
local function all(ii)
    local profile=type(ii)=="number" and ii or ii and 2 or 1
    for slot,x in pairs(Variants) do assert(path(slot)==(profile>1 and Profiles[profile][slot].path or x.source),slot) end
    for _,s in ipairs({"051","004"}) do assert(path(s)==mic(s)) end
end
local function show(a,slot,key)
    local desc=lookup[key]
    local second=desc and desc.profile>1 and desc.data
    assert(not desc or slot==desc.slot)
    local m=buildMid(slot,second and second.Basecolor or nil,second and second.Livemap or nil)
    m.Parent=make("MaterialInstanceConstant",key)
    if desc then
        for _,k in ipairs({"TailLeftDecalMap","TailRightDecalMap"}) do
            m.val[k]=asset(obj(desc.data.parameters.texture[k]))
        end
    end
    put(a,m)
    notify("Engine.MaterialInstanceDynamic",m)
    return m
end
local function loadPlane(a,s) return show(a,s,path(s)) end
local function plane(role,s)
    local a=actor(role,nil)
    local c=make("LiveSkinMaterialComplition","/Mock/Completion_"..serial)
    a.SkinComplition=c
    if role=="player" then c.CachedPlayerPlane=a
    elseif role=="wing" then c.CachedWingman=a
    else c.CachedHangarPlane=a end
    function c:OnCompleteLoadDecal(id,items)
        assert(self==c and id==1 and #items==1 and items[1].class=="MaterialInstanceConstant")
        local key=items[1].name
        local slot=assert(lookup[key]).slot
        assert(path(slot)==key,"completion before matching row readback")
        assert(a.BaseDecalMID.slot==slot and slot~="051")
        callbacks=callbacks+1
        if not self.refuse then show(a,slot,key) end
    end
    if s then loadPlane(a,s) end
    begin(a)
    return a
end
local function expect(a,s,ii)
    local profile=type(ii)=="number" and ii or ii and 2 or 1
    local variant=profile>1 and Profiles[profile][s]
    local m=a.BaseDecalMID
    assert(m.Parent.name==(variant and variant.path or mic(s)),m.Parent.name.." expected "..s..tostring(ii))
    if a.super=="LiveDisplayPlane" then
        assert(a.PlaneBodyMesh[1]==m and a.PlaneBodyMesh[2]==m,"body retained old MID")
    end
    if Variants[s] then
        assert(m.val.Basecolor.name==(variant and variant.Basecolor or B) and m.val.Livemap.name==(variant and variant.Livemap or N))
        assert(m.val.TailLeftDecalMap.name==obj(Variants[s].parameters.texture.TailLeftDecalMap))
    end
end
local function gate(n) assert(callbacks==n,callbacks.." callbacks expected "..n) end
local function leave()
    world.name=obj("/Game/Maps/Menu/PL_MainMenu")
    worldcb();tick(8);all(false)
end
local firstName=Variants["012"].source:match("^([^%.]+)")
local testIndex=FName(firstName):GetComparisonIndex()
assert(FName(testIndex):ToString()==firstName.."_0")
assert(FName(testIndex,0):ToString()==firstName)
rejectName=true
selection=1
fresh("hangar")
local x=plane("display","012")
local y=plane("display","035")
local q=plane("display","051")
local queen=q.BaseDecalMID
picker();tick(10);all(false);gate(0)
assert(combo and combo.sel==0)
local old=x.BaseDecalMID
flip(true)
assert(selection==2 and commit==1 and old.val.Basecolor.name==B)
expect(x,"012",true);expect(y,"035",true);assert(q.BaseDecalMID==queen)
all(false);gate(2);tick(100);gate(2)
flip(false);expect(x,"012",false);expect(y,"035",false);gate(4)
flip(true);gate(6);page.hidden=true;tick(10);all(true)
assert(commit==3 and selection==2)
check("MIC_OK");check("PROTECT");check("NATIVE_REFRESH")
result("dropdown I -> II -> I -> II, native rebuilds, originals untouched, 051 veto")

local n=callbacks
for slot in pairs(Variants) do
    local a=plane("display",slot)
    expect(a,slot,true) -- before any mod tick
    tick(2);expect(a,slot,true)
    endcb(param(a));a.dead=true
end
local late=path("013")
gate(n);all(true)
result("11 pre-MID lookups, no corrective completions for pre-routed loads")
page.hidden=false;focus=2;model=2;tick(12);all(false)
expect(x,"012",false);expect(y,"035",false)
assert(q.BaseDecalMID==queen and selection==2)
show(x,"013",late);tick(8);expect(x,"013",false)
local ordinary=loadPlane(x,"004");tick(10)
assert(x.BaseDecalMID==ordinary)
local card=loadPlane(x,"012");tick(10)
assert(x.BaseDecalMID==card and selection==2)
focus=1;model=1;tick(15);expect(x,"012",true);all(false)
page.hidden=true;tick(10);all(true)
result("ordinary 004 and positive 012 preview, delayed II response corrected, preference retained")

for i=1,3 do
    leave()
    scene("hangar");worldcb();tick(4);all(true)
    n=callbacks
    local a=plane("hangar","014")
    expect(a,"014",true);tick(6);gate(n)
end
scene("028");worldcb();tick(5);all(true)
local pilot=plane("player","015")
local kate=plane("wing","055")
local special=plane("wing","051")
expect(pilot,"015",true);expect(kate,"055",true);expect(special,"051",false)
local film=plane("player","014");mockController.Pawn=pilot
local proxy=make("LivePlaneIGCActor","/Mock/Proxy")
proxy.kind=make("Class","/Script/Live.IGC_SequencerPlane")
proxy.outerWorld=world;proxy.IGCPlane=film;begin(proxy)
tick(6);check("IGC");expect(film,"014",true);gate(n)
show(kate,"055",mic("055"));tick(6);expect(kate,"055",true);gate(n+1)
world.NetDriver=make("NetDriver","/Mock/Driver");tick(6);all(false)
world.NetDriver=nil;worldcb();tick(6);all(true)
loadPlane(pilot,"004");tick(6);all(false);expect(pilot,"004",false);expect(kate,"055",false)
result("three hangar returns, sortie, cinematic proxy, 055/051, late load, network/forced veto")

selection=1;fresh("hangar");picker();tick(10)
x=plane("display","013");y=plane("display","025")
local z=plane("display","055")
z.BaseDecalMID.val.TailRightDecalMap=asset(decal("Queen_01"))
x.SkinComplition.CachedPlayerPlane=y
n=callbacks;flip(true);gate(n+1);check("NO_BINDING")
x.SkinComplition.CachedPlayerPlane=nil
tick(8);expect(x,"013",true);expect(y,"025",true);gate(n+2)
assert(z.BaseDecalMID.Parent.name==mic("055"))
local w=plane("display","031");w.SkinComplition.refuse=true
tick(100);gate(n+3);check("parent_readback")
local r=plane("display","013");local other=plane("display")
other.BaseDecalMID=r.BaseDecalMID;tick(10);gate(n+3);check("shared_mid")
result("owner ambiguity, lost binding, shared MID, Queen emblem, refused refresh not repeated")

for _,f in ipairs({"fail","reject","absent","wrongID"}) do
    selection=1;fresh("hangar");picker();tick(10);flip(true)
    local mgr=manager()
    if f=="absent" then mgr.SkinDataMap_[30035001]=nil
    elseif f=="wrongID" then raw("035").SkinID=100
    else mgr[f]="035" end
    local first=#loglines+1
    page.hidden=true;tick(10)
    assert(has("ROUTE_ERROR",first))
    if f~="absent" then all(false) else assert(path("012")==mic("012")) end
end
result("partial map rollback on exception or ignored assignment, missing/wrong row veto")
for _,kind in ipairs({"missing","parent","Livemap","Normalmap"}) do
    selection=1;fresh("hangar")
    if kind=="missing" then missing="055" elseif kind=="parent" then badParent=true else wrongField=kind end
    local first=#loglines+1
    n=callbacks
    picker();tick(100)
    assert(has("MIC_ERROR",first) and not combo)
    gate(n);all(false)
end
result("missing IoStore item, wrong parent, wrong MRX or normal rejected before enabling")
selection=1;fresh("hangar");picker();tick(10)
x=plane("display","012")
afterLoad=function() x.dying=true end
n=callbacks;flip(true);gate(n);expect(x,"012",false)
page.hidden=true;tick(10);all(true)
manager().reject="031"
standalone=false;tick(6);assert(path("031")==Variants["031"].path);check("ROLLBACK_WAIT")
manager().reject=nil;tick(4);all(false)
result("owner retires during resolve, failed rollback retained and retried")
selection=2;fresh("hangar");all(true)
x=plane("display","013");tick(5);expect(x,"013",true)
local viewer=make("LiveMenuAircraftViewerSelectSkinWidget","/Mock/Viewer")
viewer.kind=make("Class","/Script/Live.LiveMenuAircraftViewerSelectSkinWidget")
viewer.outerWorld=world
function viewer:IsVisible()return not self.hidden end
notify("Live.LiveMenuAircraftViewerSelectSkinWidget",viewer)
tick(8);all(false);expect(x,"013",false)
viewer.hidden=true;tick(8);all(true);expect(x,"013",true)
picker();focus=4;tick(10);all(false);expect(x,"013",true)
focus=1;tick(10);flip(false);expect(x,"013",false);assert(selection==1)
page.hidden=true;tick(10);all(false)
result("saved II on cold start, viewer veto, ambiguous focus, explicit switch to I")
selection=2;fresh("028_Opening");all(true)
local previous=manager()
engine.gi.InformationManager_=nil;tick(9);check("ROUTE_WAIT")
assert(previous.SkinDataMap_[30012001].link==mic("012"))
engine.gi.InformationManager_=mapped();tick(5);all(true)
local foreign="/Third/Material.Other"
raw("015").link=foreign
standalone=false;tick(8);check("HANDOFF");assert(path("015")==foreign and path("012")==mic("012"))
standalone=true;worldcb();tick(6);check("foreign_source_015")
assert(path("015")==foreign and path("012")==mic("012"))
result("manager loss and replacement, foreign path preserved and refused")
-- Reproduce the first 0.9.0 log: saved II, 012 unavailable before the user opens the page.
for _,recover in ipairs({false,true}) do
    -- Start the configured II session outside a valid map so it cannot preflight yet.
    selection=2;fresh("001_sub")
    missing="012"
    local first=#loglines+1
    local count=#loads
    scene("hangar");worldcb();tick(110)
    assert(#loads==count+3 and has("asset_not_loaded",first))
    all(false)
    if recover then missing=false end
    picker();tick(12);all(false)
    assert(has("MIC_RETRY",first))
    if recover then
        assert(combo and combo.sel==1 and has("MENU_READY",first))
        page.hidden=true;tick(10);all(true)
    else
        assert(not combo and has("MENU_BLOCKED",first))
        focus=2;tick(12);focus=1;tick(60)
        assert(#loads==count+4 and not combo);all(false)
    end
end
result("saved II and 012 unavailable before the menu, one bounded retry, recover only when valid")
selection=1;fresh("hangar");picker();tick(10);flip(true)
manager().busy="031"
local firstPathLog=#loglines+1
page.hidden=true;tick(10);all(false)
assert(has("path_active_cache_031",firstPathLog) and not has("ROUTE_ON",firstPathLog))
result("active native cache veto rolls back earlier names, no borrowed row reference or fallback")
for _,defect in ipairs({"number","index","foreign","busy","wrongRow"}) do
    selection=1;fresh("hangar");picker();tick(12)
    x=plane("display","012");tick(3)
    local original=x.BaseDecalMID
    local before=#loglines+1
    if defect=="number" then wrongNumber=firstName
    elseif defect=="index" then badIndex=firstName
    elseif defect=="foreign" then raw("055").link="/Foreign.Other"
    elseif defect=="busy" then manager().busy="035"
    else raw("035").SkinID=0 end
    n=callbacks;flip(true);gate(n)
    assert(x.BaseDecalMID==original and has("ROUTE_ERROR",before) and has("reason=route_failed",before))
    assert(not has("NATIVE_REFRESH",before) and not has("ROUTE_ON",before))
    if defect=="foreign" then assert(raw("055").link=="/Foreign.Other") else all(false) end
    wrongNumber,badIndex=nil,nil
end
result("invalid name number or index, foreign path, occupied cache and wrong ID leave preview original")
selection=2;fresh("hangar");all(true)
x=plane("display");show(x,"012",mic("012"));local second=plane("display");show(second,"012",mic("012"))
local start=#loglines+1;n=callbacks
picker();tick(10);all(false);gate(n+2)
assert(has("scope=preview",start) and has("NATIVE_REFRESH domain=preview",start))
for _,desired in ipairs({false,true,false,true}) do
    flip(desired);expect(x,"012",desired);expect(second,"012",desired);all(false)
end
gate(n+10)
result("two 012 actors, saved II, I/II/I/II, native callback sees matching live path before rollback")
assert(has("target=I state=matched direct=2") and has("target=II state=matched direct=2"))
assert(not has("state=mismatch") and not has("state=unverified reason=read"))
local b=x.PlaneBodyMesh
local reads=b.reads
tick(30);assert(b.reads==reads)
b.hold=true
local mark=#loglines+1
flip(false)
assert(x.BaseDecalMID.Parent.name==mic("012") and b[1].Parent.name==Variants["012"].path)
assert(has("target=I state=mismatch direct=0 conflicting=2 conflict=012/II",mark))
b.hold=false
flip(true);expect(x,"012",true)
b.foreign=second;reads=b.reads;mark=#loglines+1
flip(false);assert(has("unverified reason=body",mark) and b.reads==reads)
b.foreign=nil;b.limit=65;mark=#loglines+1
flip(true);assert(has("unverified reason=count",mark) and b.reads==reads)
result("body probes detect stale II separately, skip foreign owner and unsafe size, no continuous scans")
-- FOUR_SLOT_TESTS
assert(not has("DISABLED") and forbidden==0)
return table.concat(loglines),table.concat(report,"\n"),callbacks,edits,forbidden

