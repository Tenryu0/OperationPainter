-- Game-thread only. Never resolve a former actor or MID by name.
return function(P, log)
    local R = {}
    local function valid(o)
        return o ~= nil and o:IsValid()
    end
    -- Static packages only: one outer and the leaf name. No recursive path calls.
    local function path(o)
        if not valid(o) then return nil end
        local package=o:GetOuter()
        if not valid(package) then return nil end
        local root=package:GetFName():ToString()
        if root:sub(1,1)~="/" then return nil end
        return root.."."..o:GetFName():ToString()
    end
    local function addr(o) return string.format("%X",o:GetAddress()) end
    local native,engine={},nil
    local sysPath="/Script/Engine.Default__KismetSystemLibrary"
    local function bootstrap()
        -- Bootstrap only, never during aircraft, widget or MID construction.
        if engine then return end
        engine=FindFirstOf("GameEngine")
        assert(valid(engine),"engine_unavailable")
        for _,key in ipairs({sysPath,"/Script/Engine.Texture2D",
            "/Script/Engine.MaterialInstanceDynamic","/Script/Engine.MaterialInstanceConstant",
            "/Script/Engine.MeshComponent",
            "/Script/Live.LivePlayerPlane","/Script/Live.LivePlaneIGCActor","/Script/Live.LiveHangarPlayerPlane",
            "/Script/Live.LiveUILocalDataManager","/Script/Live.LiveMenuAircraftViewerSelectSkinWidget",
            "/Script/Live.LiveSkinMaterialComplition","/Script/Live.LiveInformationManager",
            "/Script/UMG.CanvasPanel","/Script/UMG.ComboBoxString",
            "/Script/UMG.Default__SlateBlueprintLibrary"}) do
            native[key]=StaticFindObject(key)
            assert(valid(native[key]),"bootstrap_missing_"..key)
        end
        R.initialized=true
    end
    R.bootstrap,R.addr,R.equal=bootstrap,addr,P.equal
    function R.native(key) return native[key] end
    local function isa(o,classPath)
        local cls=native[classPath]
        return valid(cls) and valid(o) and o:IsA(cls)
    end
    local function same(a,b)
        return valid(a) and valid(b) and a:GetAddress()==b:GetAddress()
    end
    R.valid,R.same,R.path,R.isa=valid,same,path,isa
    local function texture(t)
        if valid(t) and isa(t,"/Script/Engine.Texture2D") then return path(t) end
    end
    local function read(mid, key)
        return texture(mid:K2_GetTextureParameterValue(FName(key)))
    end
    local function parent(mid)
        local a = mid
        for _=1,4 do
            if not isa(a,"/Script/Engine.MaterialInstanceDynamic") then return nil end
            a = a.Parent
            if isa(a,"/Script/Engine.MaterialInstanceConstant") then return path(a) end
        end
    end

    function R.context()
        if not valid(engine) then return nil,"no_engine" end
        local view = engine.GameViewport
        if not valid(view) then return nil,"no_viewport" end
        local w = view.World
        if not valid(w) then return nil,"no_world" end
        local map = (path(w) or ""):match("^([^%.]+)")
        if not map then return nil,"unknown_world" end
        local gm = w.AuthorityGameMode
        if not valid(gm) then return nil,"no_local_mode map="..map end
        local mode = path(gm:GetClass())
        local domain = P.domain(map,mode)
        if not domain then return nil,"outside_campaign map="..map end
        local sys = native[sysPath]
        if not valid(sys) or sys:IsStandalone(w) ~= true then return nil,"not_standalone" end
        if valid(w.NetDriver) then return nil,"net_driver_present" end
        local gi = w.OwningGameInstance
        if not valid(gi) then return nil,"no_instance" end
        local players = gi.LocalPlayers
        if #players ~= 1 or not valid(players[1]) then return nil,"not_single_player" end
        local controller = players[1].PlayerController
        if not valid(controller) or not same(controller:GetWorld(),w) then return nil,"no_local_controller" end
        return {gi=gi,instance=addr(gi),world=w, pawn=controller.Pawn, domain=domain, map=map,
                token=map.."#"..addr(w).."#"..addr(gm)}
    end

    local function rightModel(a,role)
        if role=="hangar" then
            -- Native hangar actor without a type-specific BP. Require the exact body.
            local body = a.PlaneBodyMesh
            if not valid(body) then return false end
            local ok,asset = pcall(function() return body:GetSkeletalMeshAsset() end)
            if not ok or not valid(asset) then
                ok,asset = pcall(function() return body.SkeletalMesh end)
            end
            return ok and P.equal(path(asset),P.body)
        end
        return P.equal(path(a:GetClass()),P.actor[role])
    end
    local types={livehangarplayerplane="hangar"}
    for role,name in pairs(P.actor) do types[name:match("[^.]+$"):lower()]=role end
    function R.kind(a)
        if not valid(a) then return end
        local cls=a:GetClass()
        if not valid(cls) then return end
        local name=cls:GetFName():ToString():lower()
        local role=types[name]
        if role and (role=="hangar" or P.equal(path(cls),P.actor[role])) then return role end
        if name:find("hangarplayerplane",1,true) and isa(a,"/Script/Live.LiveHangarPlayerPlane") then
            return "hangar"
        end
        if name:find("igc_sequencerplane",1,true) and isa(a,"/Script/Live.LivePlaneIGCActor") then
            return "proxy"
        end
    end
    function R.live(a,ctx,role)
        return valid(a) and R.kind(a)==role and same(a:GetWorld(),ctx.world) and not a:IsActorBeingDestroyed()
    end
    function R.forced(ctx)
        return isa(ctx.pawn,"/Script/Live.LivePlayerPlane") and R.kind(ctx.pawn)~="player"
    end
    R.rendered=function(a)
        local ok,v=pcall(function() return a:WasRecentlyRendered(0.05) end)
        if not ok then return "unknown" end
        return v and "yes" or "no"
    end
    R.parent,R.read=parent,read
    function R.sys() return native[sysPath] end
    function R.current(ctx)
        local now=R.context()
        return now and now.token==ctx.token and same(now.gi,ctx.gi)
    end
    local function identity(mid)
        if isa(mid,"/Script/Engine.MaterialInstanceDynamic") then
            return addr(mid).."@"..mid:GetFName():ToString()
        end
    end
    R.identity=identity
    function R.material(a,role,ctx,mid)
        if not rightModel(a,role) then return nil,"model" end
        local pa=parent(mid)
        if not pa then return nil,"parent" end
        local r={parent=pa,slot=pa:match("/Materials/(%d%d%d)/") or "other",role=role}
        -- A player BP can represent the cinematics actor or a squad member.
        if role=="player" and not same(ctx.pawn,a) then r.role="sequence" end
        local slot,block,reason=P.check(r.role,pa)
        if not slot then r.block,r.reason=block,reason;return r end
        r.slot=slot
        r.profile=P.rule(pa).profile
        r.color=read(mid,"Basecolor")
        r.live=read(mid,"Livemap")
        r.left=read(mid,"TailLeftDecalMap")
        r.right=read(mid,"TailRightDecalMap")
        local _,veto,why=P.check(r.role,pa,r.color,r.left,r.right)
        if veto then r.block,r.reason=veto,why
        elseif not r.color or not r.live or not r.left or not r.right then return nil,"parameters"
        elseif not same(mid:GetOuter(),a) then r.block,r.reason="SKIP","foreign_owner" end
        return r
    end
    -- The display actor can own a new MID while the body still draws an older one.
    -- Report only on binding changes. Never mutate a slot or keep its object.
    function R.body(ctx,r)
        local a=r.actor
        if r.block or ctx.domain~="preview" or r.ownerRole~="display" or
            not R.live(a,ctx,"display") or not same(a.BaseDecalMID,r.mid) or
            not same(r.mid:GetOuter(),a) then return "unverified reason=actor" end
        local body=a.PlaneBodyMesh
        if not isa(body,"/Script/Engine.MeshComponent") or not same(body:GetOwner(),a) then
            return "unverified reason=body"
        end
        local count=math.tointeger(body:GetNumMaterials())
        if not count or count<1 or count>64 then return "unverified reason=count" end
        local direct,other,stale=0,0,"none"
        for i=0,count-1 do
            local material=body:GetMaterial(i)
            if same(material,r.mid) then
                direct=direct+1
            elseif isa(material,"/Script/Engine.MaterialInstanceDynamic") and same(material:GetOuter(),a) then
                local rule=P.rule(parent(material))
                if rule and (rule.slot~=r.slot or rule.profile~=r.profile) then
                    other=other+1
                    stale=rule.slot.."/"..P.profiles[rule.profile].roman
                end
            end
        end
        local state=other>0 and "mismatch" or direct>0 and "matched" or "unverified"
        return state.." direct="..direct.." conflicting="..other.." conflict="..stale.." total="..count
    end
    -- The 0.7 two-pass scan uses only the current live aircraft registry.
    -- Do not search the global UObject array or resolve a detached MID by name.
    local aircraft={}
    local generation=0
    function R.track(a)
        local role=R.kind(a)
        if not role then return end
        local id=addr(a)
        local item=aircraft[id]
        local tag=a:GetFName():ToString()
        if not item or item.role~=role or item.tag~=tag or not same(item.a,a) then
            generation=generation+1
            item={a=a,role=role,id=id,tag=tag,serial=generation}
            aircraft[id]=item
        end
        return item
    end
    function R.drop(a)
        if valid(a) then aircraft[addr(a)]=nil end
    end
    function R.prune(ctx)
        for id,s in pairs(aircraft) do
            if not R.live(s.a,ctx,s.role) or s.a:GetFName():ToString()~=s.tag then
                aircraft[id]=nil
            end
        end
    end
    function R.scan(ctx,early)
        local rows,claims={},{}
        local counts={tracked=0,wait=0,aircraft={},unresolved={},forced=R.forced(ctx)}
        if valid(ctx.pawn) then R.track(ctx.pawn) end
        if early then R.track(early) end
        R.prune(ctx)
        local links={}
        for _,s in pairs(aircraft) do
            if s.role=="proxy" then
                local plane=s.a.IGCPlane
                if valid(plane) then links[#links+1]={s,plane} end
            end
        end
        for _,link in ipairs(links) do
            local proxy,plane=link[1],link[2]
            local role=R.kind(plane)
            if role and role~="proxy" and R.live(plane,ctx,role) then
                local child=R.track(plane)
                if proxy.child~=child.serial then
                    proxy.child=child.serial
                    log("IGC","proxy="..proxy.id.." plane="..child.id)
                end
            end
        end
        for id,s in pairs(aircraft) do
            if s.role~="proxy" then
                local a=s.a
                counts.tracked=counts.tracked+1
                counts.aircraft[id]=s.role
                local mid=a.BaseDecalMID
                local key=identity(mid)
                if key then claims[key]=(claims[key] or 0)+1 end
                local r
                if key then r=R.material(a,s.role,ctx,mid) end
                if r then
                    r.actor,r.actorId,r.mid,r.midId=a,id,mid,key
                    r.ownerRole,r.serial,r.Basecolor=s.role,s.serial,r.color
                    if s.role=="player" and same(a,ctx.pawn) and r.block=="SKIP" then counts.forced=true end
                    rows[#rows+1]=r
                else
                    counts.wait=counts.wait+1
                    counts.unresolved[tostring(s.serial)]=true
                end
            end
        end
        for _,r in ipairs(rows) do
            if claims[r.midId]~=1 and r.block~="PROTECT" then
                r.block,r.reason="SKIP","shared_mid"
            end
        end
        return rows,counts
    end
    return R
end
