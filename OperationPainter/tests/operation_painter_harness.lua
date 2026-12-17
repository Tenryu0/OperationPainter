-- Lua 5.4 harness. No game, live objects or OS input. Execute the exact entry script.
local dir,output = ...
local loglines, report, writes, groups, objects, loads = {},{},{},{},{},{}
local ticks, serial, readers = 0,0,0
local early,callback,world,mockController,engine,standalone,loadBlocked,refuseSetter,throwSetter,afterLoad
local hooks,queue,pe,selection,commit,endcb,worldcb,signal={}, {},{},1,0
local materialReads,staticCalls,dispatch=0,0,0
local function param(o) return {get=function()return o end} end
local function notify(c,o) assert(hooks["/Script/"..c],c)(o) end
local forbidden=0
local function delegate()
    return {Add=function()
        forbidden=forbidden+1
        error("unexpected delegate mutation")
    end}
end
local base="/Game/Vehicles/Aircraft/PP/PP0030_su33"
local function obj(pkg) return pkg.."."..pkg:match("[^/]+$") end
local function tex(i,suffix)
    return obj(base.."/Textures/"..i.."/T_PP0030_su33_"..(suffix or (i.."_C")))
end
local B,N,A,M,Q=tex("011"),tex("010","010_MRX"),tex("004"),tex("004","004_MRX"),tex("007","007q_C")
A,M=Variants["012"].Basecolor,Variants["012"].Livemap
local failSoft,missing,badParent,wrongField,readCount=false,false,false,nil,0
local function mic(s)
    return obj(base.."/Materials/"..s.."/MI_PP0030_su33_"..s.."_Decal")
end
local function decal(name) return obj("/Game/Vehicles/Aircraft/Common/Emblem/FCU/"..name) end
local indices,strings={},{}
local rejectName,wrongNumber,badIndex
local function objectFName(s)
    local i=indices[s] or #strings+1
    indices[s],strings[i]=i,s
    return {ToString=function()return s end,GetComparisonIndex=function()return badIndex==s and 0 or i end}
end
local function make(class,name)
    serial=serial+1
    local o={class=class,name=name,index=serial}
    function o:IsValid() return not self.dead end
    function o:GetAddress() assert(not self.dead); return self.index end
    function o:GetFullName() error("recursive name call forbidden") end
    function o:GetFName()
        assert(not self.dead)
        local s=self.name:match("[^.]+$");return objectFName(s)
    end
    function o:GetOuter()
        assert(not self.dead)
        if self.owner then return self.owner end
        if self.class=="MaterialInstanceDynamic" then return end
        local s=self.name:match("^(.*)%.")
        if not s then return end
        return {IsValid=function()return true end,GetFName=function()
            return objectFName(s)
        end}
    end
    function o:IsActorBeingDestroyed()return self.dying or false end
    function o:WasRecentlyRendered(delta)assert(delta==0.05);return self.seen or false end
    function o:GetClass() return self.kind end
    function o:GetWorld() return self.outerWorld end
    function o:IsA(cls) return self.class==cls.name:match("%.(%w+)$") or self.super==cls.name:match("%.(%w+)$") end
    objects[name]=o
    return o
end
local function asset(name)
    return objects[name] or make("Texture2D",name)
end
function print(s)
    loglines[#loglines+1]=string.format("T%03d ",ticks)..s
end
function FName(s,number)
    if type(s)=="number" then
        local str=assert(strings[s])
        if number==nil then number=1 end
        if str==wrongNumber then number=1 end
        return objectFName(number==0 and str or (str.."_"..(number-1)))
    end
    if s:find("/",1,true) or s:find("MI_",1,true) then
        assert(not rejectName,"runtime must use object names")
        return objectFName(s)
    end
    return s
end
function FindFirstOf(k) readers=readers+1; assert(k=="GameEngine"); return engine end
function FindAllOf(k) error("global sweep") end
function StaticFindObject(k)
    staticCalls=staticCalls+1;assert(k:find("^/Script/"))
    if k:find("^/Script/") and not objects[k] then make("Class",k) end
    assert(not k:find("/Engine/Transient",1,true),"detached lookup")
    return objects[k]
end
local keys,lookup={},{}
local callbacks,edits,installs=0,0,0
for slot,x in pairs(Variants) do
    keys[30000001+1000*tonumber(slot)]=slot
    for n=2,4 do
        local v=Profiles[n][slot]
        lookup[v.path]={slot=slot,profile=n,data=v}
    end
    lookup[x.source]={slot=slot,profile=1,data=x}
end
local function visit(ptr,address,id,p1,n1,p2,n2,op,tag,...)
    assert(tag==0x534e5032 and table.concat({...})=="7654321")
    local mgr=engine.gi.InformationManager_
    -- A test retires one manager before the replacement is installed.
    if not mgr or mgr:GetAddress()~=ptr then mgr=assert(objects["Info@"..ptr]) end
    local row=assert(mgr.SkinDataMap_[id])
    assert(row:GetStructAddress()==address and row.SkinID==id)
    local slot=assert(keys[id])
    local choice=assert(lookup[strings[p2].."."..strings[n2]])
    local x=Profiles[choice.profile][slot]
    assert(strings[p1].."."..strings[n1]==x.source and strings[p2].."."..strings[n2]==x.path)
    if row.link~=x.source and row.link~=x.path then return 3 end
    if op~=0 then
        edits=edits+1
        if mgr.fail==slot and op==2 then error("mock setter failure") end
        if mgr.busy==slot then return 6 end
        if mgr.reject~=slot then row.link=op==2 and x.path or x.source end
    end
    return row.link==x.source and 1 or 2
end
local function mapped()
    local mgr=make("LiveInformationManager","/Mock/Info")
    local map={}
    mgr.SkinDataMap_=map
    objects["Info@"..mgr:GetAddress()]=mgr
    for id,slot in pairs(keys) do
        local row={SkinID=id,link=Variants[slot].source,GetStructAddress=function()return id+mgr.index*100000000 end}
        map[id]=setmetatable(row,{
            __index=function(_,k)forbidden=forbidden+1;error("no soft-ref getter: "..k)end,
            __newindex=function(_,k)forbidden=forbidden+1;error("no soft-ref setter: "..k)end})
    end
    function map:Find(id)
        local val=assert(self[id],"unexpected key "..id)
        return {get=function() return val end}
    end
    map[30051001]={SkinID=30051001,link=mic("051")}
    map[30004001]={SkinID=30004001,link=mic("004")}
    return mgr
end
function LoadAsset() error("direct asset loading") end
local kismet=make("KismetSystemLibrary","/Script/Engine.Default__KismetSystemLibrary")
function kismet:IsStandalone(w) return standalone and w==world end
function kismet:MakeSoftObjectPath(k) assert(lookup[k],k);return {path=k} end
function kismet:Conv_SoftObjPathToSoftObjRef(v) return {soft=v.path} end
function kismet:Conv_SoftObjectReferenceToString(v)
    return {ToString=function()return v.soft end}
end
function kismet:LoadAsset_Blocking(v)
    local key=v.soft
    local item=assert(lookup[key],key)
    loads[#loads+1]=key
    if afterLoad then local f=afterLoad;afterLoad=nil;f() end
    if missing and item.profile>1 and (missing==true or missing==item.slot or missing==item.profile) then return end
    local source=make("MaterialInstanceConstant",key)
    source.Parent=make("MaterialInstanceConstant",badParent and "/Mock/Wrong.Wrong" or item.data.parent)
    function source:K2_GetTextureParameterValue(k)
        if k==wrongField then return asset(tex("003")) end
        if item.profile==1 and k=="Basecolor" then return asset(B) end
        if item.profile==1 and k=="Livemap" then return asset(N) end
        local name=item.data.parameters.texture[k]
        if name then return asset(obj(name)) end
    end
    return source
end
EngineTickAvailable=true
function RegisterBeginPlayPostHook(cb) early=cb end
local function begin(a)
    early({get=function()return a end})
    assert(not loglines[#loglines]:find("EARLY_DISABLED",1,true),loglines[#loglines])
end
EGameThreadMethod={ProcessEvent=2}
function RegisterEndPlayPreHook(f) endcb=f end
function RegisterInitGameStatePostHook(f) worldcb=f end
Key={LEFT_MOUSE_BUTTON=1}
function RegisterHook() error("unexpected UMG hook") end
function RegisterKeyBind() error("No hotkey or input handler") end
function LoopInGameThreadAfterFrames(delay,fn)
    assert(delay==1 and callback==nil)
    callback=fn
end
function ExecuteInGameThreadWithDelay(n,f)
    assert(n==250)
    queue[#queue+1]={ticks+15,f}
end
function NotifyOnNewObject(n,f) assert(not hooks[n]);hooks[n]=f end
function ExecuteInGameThreadAfterFrames(n,f) queue[#queue+1]={ticks+n,f} end
function ExecuteInGameThread(f,how) assert(how==2);pe[#pe+1]=f end
local function process()
    local tasks=pe;pe={}
    for _,fn in ipairs(tasks) do dispatch=dispatch+1;fn() end
end
local function tick(n)
    for i=1,n or 1 do
        ticks=ticks+1
        assert(callback()==false,loglines[#loglines])
        process()
        local tasks=queue;queue={}
        for _,j in ipairs(tasks) do
            if j[1]<=ticks then dispatch=dispatch+1;j[2]() else queue[#queue+1]=j end
        end
    end
end
local function has(s,first)
    for i=first or 1,#loglines do if loglines[i]:find(s,1,true) then return true end end
    return false
end
local function check(s) assert(has(s),s) end
local function result(label)
    report[#report+1]=label
    print("[MOCK] PASS "..label.."\n")
end
local function scene(num)
    local hangar=num=="hangar"
    local name=hangar and "/Game/Maps/Hangar/PL_Hangar001" or "/Game/Maps/Ingame/Mission"..num.."/PL_Mission"..num
    local gm=make("GameMode","/Mock/GM")
    gm.kind=make("BlueprintGeneratedClass",obj("/Game/Blueprints/System/"..(hangar and "BP_LiveHangarGameMode" or "BP_LiveGameMode")).."_C")
    world=make("World",obj(name))
    world.AuthorityGameMode=gm
    mockController=make("PlayerController","/Mock/C")
    mockController.outerWorld=world
    local lp=make("LocalPlayer","/Mock/L")
    lp.PlayerController=mockController
    engine.gi=engine.gi or make("LiveGameInstance","/Mock/GI")
    engine.gi.InformationManager_=engine.gi.InformationManager_ or mapped()
    world.OwningGameInstance=engine.gi
    world.OwningGameInstance.LocalPlayers={lp}
    engine.GameViewport.World=world
    groups={LiveUILocalDataManager=groups.LiveUILocalDataManager}
    standalone=true
end
local function fresh(num,reason)
    missing,badParent,wrongField,failSoft=false,false,nil,false
    missing=reason=="missing"
    badParent=reason=="parent"
    callback=nil
    hooks,queue,pe,signal={}, {},{},nil
    refuseSetter,loadBlocked,throwSetter,afterLoad=nil,nil,nil,nil
    engine=make("GameEngine","/Mock/Engine")
    engine.GameViewport=make("GameViewportClient","/Mock/View")
    scene(num or "015")
    dofile(dir.."main.lua")
    assert(callback,loglines[#loglines]);tick(2)
end
local function buildMid(slot,initial,live)
    local m=make("MaterialInstanceDynamic","/Engine/Transient.MID_"..serial)
    m.Parent=make("MaterialInstanceConstant",mic(slot))
    m.slot=slot
    local tail=({["012"]="A",["013"]="B",["014"]="C",["015"]="D",["055"]="D"})[slot]
    local mark=slot=="051" and "Queen_01" or "Joker_01"
    m.val={
        Basecolor=asset(initial or (slot=="051" and Q or B)),Livemap=asset(live or N),
        TailLeftDecalMap=asset(decal(tail and ("Wing_"..tail.."_L_01") or mark)),
        TailRightDecalMap=asset(decal(tail and ("Wing_"..tail.."_R_01") or mark)),
        FrontBodyLeftDecalMap=asset(decal("Banner")),WingLeftDecalMap=asset(decal("Joker_02")),
        WingRightDecalMap=asset(decal("Joker_02")),Normalmap=asset(tex("001","001_NO"))}
    function m:K2_GetTextureParameterValue(p) materialReads=materialReads+1;assert(not self.dead);return self.val[p] end
    function m:K2_GetScalarParameterValue(p)
        return (self.slot=="051" or self.slot=="055") and ({1,9,1})[tonumber(p:sub(7,8))]
            or ({2,0,3})[tonumber(p:sub(7,8))]
    end
    function m:SetTextureParameterValue()forbidden=forbidden+1;error("MID write") end
    return m
end
local bp={
    player="Player/Plane/PP0030_su33/BP_PlayerPlane_PP0030_su33",
    wing="AI/WINGMAN/BP_WOP1030_su33",
    display="Player/Plane/PP0030_su33/BP_DisplayPlane_PP0030_su33"
}
local cls={player="LivePlayerPlane",wing="LiveAIWingmanPlane",display="LiveDisplayPlane",hangar="LiveHangarPlayerPlane"}
local function actor(role,slot)
    local a=make("BP_Mock_C",world.name..":PersistentLevel."..role.."_"..serial)
    a.outerWorld=world
    a.super=cls[role]
    if role~="hangar" then a.kind=make("BlueprintGeneratedClass",obj("/Game/Blueprints/Vehicle/"..bp[role]).."_C")
    else
        a.PlaneBodyMesh=make("SkeletalMeshComponent","/Mock/Mesh")
        function a.PlaneBodyMesh:GetSkeletalMeshAsset() return make("SkeletalMesh",obj(base.."/Model/SK_PP0030_su33")) end
    end
    if role=="hangar" then a.kind=make("Class","/Script/Live.LiveHangarPlayerPlane") end
    if role=="display" then
        local b=make("SkeletalMeshComponent","/Mock/DisplayMesh_"..serial)
        b.super="MeshComponent";b.reads=0
        function b:GetOwner() return self.foreign or a end
        function b:GetNumMaterials() return self.limit or 3 end
        function b:GetMaterial(i)
            assert(i>=0 and i<3)
            self.reads=self.reads+1
            if i==0 then return self.glass end
            return self[i]
        end
        b.glass=make("MaterialInstanceConstant","/Mock/Glass.Glass")
        function b:SetMaterial() forbidden=forbidden+1;error("manual body binding") end
        a.PlaneBodyMesh=b
    end
    if slot then a.BaseDecalMID=buildMid(slot);a.BaseDecalMID.owner=a end
    if role=="player" then mockController.Pawn=a end
    do
        groups[cls[role]]=groups[cls[role]] or {}
        table.insert(groups[cls[role]],a)
    end
    return a
end
local page,combo,focus,model
local class="WBP_Menu_Hangar_AircraftSettings_Select_002_C"
local function picker()
    focus=1;model=1;combo=nil
    local p=make(class,"/Mock/Picker")
    p.kind=make("BlueprintGeneratedClass","/Game/Blueprints/UI/Menu/Hangar/WBP_Menu_Hangar_AircraftSettings_Select_002."..class)
    p.outerWorld=world
    p.WidgetTree=make("WidgetTree","/Mock/T")
    p.WidgetTree.RootWidget=make("CanvasPanel","/Mock/Root")
    function p:IsVisible() return not self.hidden end
    function p:GetParent() end
    function p:GetIsEnabled() return true end
    function p.WidgetTree.RootWidget:GetChildrenCount() return combo and 1 or 0 end
    function p.WidgetTree.RootWidget:GetChildAt(i) assert(i==0);return combo end
    function p.WidgetTree.RootWidget:AddChildToCanvas(o)
        o.parent=self
        local slot=make("CanvasPanelSlot","/Mock/Slot")
        function slot:SetPosition(v) assert(v.X>0 and v.Y>0) end
        function slot:SetSize(v) assert(v.X>=200 and v.Y>=30) end
        function slot:SetZOrder(n) assert(n>0) end
        return slot
    end
    groups[class]={p}
    groups.LiveUILocalDataManager={make("LiveUILocalDataManager","/Mock/Model")}
    page=p
    p.OnVisibilityChanged=delegate()
    local model=groups.LiveUILocalDataManager[1]
    model.kind=make("Class","/Script/Live.LiveUILocalDataManager")
    notify("Live.LiveUILocalDataManager",model)
    notify("Live.LiveMenuAircraftSetSkinSettingWidget",p)
end
package.loadlib=function(file,sym)
    if sym=="operation_painter_path" then assert(file:find("OperationPainterPaths.dll",1,true));return visit end
    assert(file:find("OperationPainterSelector.dll",1,true))
    if sym=="painter_log" then return function(line) print(line.."\n");return 1 end end
    if sym=="painter_diagnostic" then return function() return 2 end end
    if sym=="painter_read" then return function()return selection end end
    local index=({painter_original=1,painter_second=2,painter_third=3,painter_fourth=4})[sym]
    if index then
        return function() selection=index;commit=commit+1;return selection end
    end
    return function(ptr,magic,neg,a,b,c,d)
        assert(magic==0x534e4949 and neg==-1 and d==1)
        if sym=="painter_focus" then assert(page:GetAddress()==ptr);return focus end
        assert(sym=="painter_edit" and ptr==groups.LiveUILocalDataManager[1].index)
        return model
    end
end
function StaticConstructObject(cls,tree,name,flags)
    assert(cls.name=="/Script/UMG.ComboBoxString" and tree==page.WidgetTree)
    local o=make("ComboBoxString","/Mock/Selector")
    o.items={}
    o.OnSelectionChanged=delegate()
    function o:AddOption(s) self.items[#self.items+1]=s end
    function o:GetOptionCount() return #self.items end
    function o:GetSelectedIndex() return self.sel end
    function o:SetSelectedIndex(v) self.sel=v end
    function o:SetRenderScale(v) assert(v.X==v.Y) end
    function o:SetRenderTransformPivot(v) assert(v.X==0) end
    function o:SetVisibility(v) assert(v==0) end
    function o:GetParent() return self.parent end
    function o:RemoveFromParent() self.parent=nil; combo=nil end
    combo=o
    return o
end

local function flip(on)
    assert(combo)
    combo.sel=type(on)=="number" and on-1 or on and 1 or 0
    tick(8)
end
-- Minimal model of the name guard, not the entire render pipeline.
local function accepts(existing)
    if not existing then return true end
    local name=existing.Parent:GetFName():ToString()
    if name:sub(-5)~="_Inst" then name=name.."_Inst" end
    return name:match("_%d%d%d_Decal_Inst$")~=nil
end
local function put(a,m)
    m.owner=a
    a.BaseDecalMID=m
    local b=a.PlaneBodyMesh
    if b and b.super=="MeshComponent" then
        for i=1,2 do
            if not b.hold and accepts(b[i]) then b[i]=m end
        end
    end
    return m
end
