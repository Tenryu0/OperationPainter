-- Only the current offline game's transient lookup cache is redirected.
-- No edits to a DataTable asset, actor fields, save fields or material parameters.
return function(P,R,log,dir)
    local M={}
    local managerClass="/Script/Live.LiveInformationManager"
    local completionClass="/Script/Live.LiveSkinMaterialComplition"
    local lease,blocked,verified,waiting
    local function soft(path)
        local sys=R.sys()
        return sys:Conv_SoftObjPathToSoftObjRef(sys:MakeSoftObjectPath(path))
    end
    -- Keep strong references only on the call stack while using a MIC.
    local function resolve(row,n)
        local key=row.paths[n]
        local mic=R.sys():LoadAsset_Blocking(soft(key))
        assert(R.valid(mic),"asset_not_loaded "..key)
        assert(R.isa(mic,"/Script/Engine.MaterialInstanceConstant"),"mic_class_"..row.slot)
        local actual,pa=R.path(mic),R.path(mic.Parent)
        assert(P.equal(actual,key),"mic_path_"..row.slot.." got="..tostring(actual))
        local expected=row.parents and row.parents[n]
        assert(type(expected)=="string" and P.equal(pa,expected),"mic_parent_"..row.slot.." got="..tostring(pa))
        local values=P.profiles[n]
        local color=R.read(mic,"Basecolor")
        local left,right=R.read(mic,"TailLeftDecalMap"),R.read(mic,"TailRightDecalMap")
        assert(P.equal(color,values.Basecolor) and P.equal(R.read(mic,"Livemap"),values.Livemap)
            and P.equal(R.read(mic,"Normalmap"),P.normal) and left and right
            and P.check("display",key,color,left,right)==row.slot,"mic_parameters_"..row.slot)
        return mic
    end
    -- Read both components from the verified package and MIC. The integer
    -- constructor in this build requires an explicit zero instance number.
    local function index(f,expected,part)
        local actual=f:ToString()
        assert(P.equal(actual,expected),"object_name_"..part.." got="..tostring(actual))
        local i=f:GetComparisonIndex()
        assert(math.type(i)=="integer" and i>0 and i<=0xffffffff,"name_index_"..part.." got="..tostring(i))
        local back=FName(i,0):ToString()
        assert(P.equal(back,actual),"name_number_"..part.." expected="..actual.." got="..tostring(back))
        return i
    end
    local function objectNames(mic,row,n)
        local path=row.paths[n]
        local package,asset=path:match("^([^%.]+)%.([^%.]+)$")
        local label=P.profiles[n].roman.."_"..row.slot
        assert(package and package:match("[^/]+$")==asset and P.rule(path).slot==row.slot,"path_"..label)
        local outer=mic:GetOuter()
        assert(R.valid(outer),"package_"..label)
        return {index(outer:GetFName(),package,label.."_package"),index(mic:GetFName(),asset,label.."_asset")}
    end
    local targets,names={},{}
    function M.ready() return verified==true end
    function M.check(ctx)
        if verified then return true end
        local checked={}
        for n=2,#P.profiles do
            checked[n]={}
            for _,s in ipairs(P.slots) do
                local row=P.rows[s]
                local mic=resolve(row,n)
                assert(R.current(ctx),"world_changed")
                local ok,pair=pcall(objectNames,mic,row,n)
                if ok then checked[n][s]=pair else checked[n][s]={error=tostring(pair)} end
            end
        end
        targets=checked
        verified=true
        log("MIC_OK","count="..(#P.slots*(#P.profiles-1)).." source=IoStore variants="..(#P.profiles-1))
        return true
    end
    local function prepareNames(ctx,mgr,n)
        if names[n] then return end
        local plan={}
        for _,s in ipairs(P.slots) do
            local row,target=P.rows[s],targets[n][s]
            assert(not target.error,target.error)
            local original=resolve(row,1)
            assert(R.current(ctx) and R.same(ctx.gi.InformationManager_,mgr),"stale_world")
            local stock=objectNames(original,row,1)
            assert(stock[1]~=target[1] and stock[2]~=target[2],"name_collision_"..s)
            plan[s]={stock[1],stock[2],target[1],target[2]}
        end
        names[n]=plan
        log("NAMES_OK","source=MIC count="..#P.slots.." original="..#P.slots.." variant="..P.profiles[n].roman.." number=0")
    end

    -- Never pass the embedded soft-pointer property through Lua.
    local visit=assert(package.loadlib(dir.."OperationPainterPaths.dll","operation_painter_path"))
    local function link(mgr,row,n,op)
        local keys=assert(names[n][row.slot],"unverified_names")
        assert(R.isa(mgr,managerClass),"manager_retired")
        local ptr=math.tointeger(mgr:GetAddress())
        local param=mgr.SkinDataMap_:Find(row.id)
        local v=param:get()
        assert(v.SkinID==row.id,"wrong_row_"..row.slot)
        local address=math.tointeger(v:GetStructAddress())
        assert(address and address~=0 and ptr,"unbound_row_"..row.slot)
        local rc=visit(ptr,address,row.id,keys[1],keys[2],keys[3],keys[4],op or 0,
                       0x534e5032,7,6,5,4,3,2,1)
        if rc==1 then return row.source end
        if rc==2 then return row.paths[n] end
        if rc==3 then return "foreign" end
        local reason=({[4]="layout",[5]="host",[6]="active_cache",[7]="unavailable"})[rc] or "abi"
        error("path_"..reason.."_"..row.slot)
    end
    local function undo(mgr,item)
        local row,n=item.row,item.profile
        local path=link(mgr,row,n)
        if path==row.source then return end
        if path~=row.paths[n] then
            log("HANDOFF","slot="..row.slot.." changed_elsewhere")
            return
        end
        assert(link(mgr,row,n,1)==row.source and link(mgr,row,n)==row.source,"undo_"..row.slot)
    end
    function M.restore(why)
        if not lease then return true end
        local mgr=lease.mgr
        if not R.isa(mgr,managerClass) or R.addr(mgr)~=lease.id
            or mgr:GetFName():ToString()~=lease.tag then
            lease=nil
            log("ROUTE_GONE","manager_retired reason="..why)
            return true
        end
        local keep={}
        for i=#lease.items,1,-1 do
            local item=lease.items[i]
            local ok,err=pcall(undo,mgr,item)
            if not ok then
                keep[#keep+1]=item
                if not item.warning then log("ROLLBACK_WAIT",tostring(err));item.warning=true end
            end
        end
        if #keep>0 then
            lease.items=keep
            lease.partial=true
            return false
        end
        log("ROUTE_OFF","rows="..#lease.items.." reason="..why)
        lease=nil
        return true
    end
    function M.bound(n)
        return lease~=nil and not lease.partial and (not n or lease.profile==n)
    end
    function M.route() return M.bound() and lease.profile or 1 end
    local function install(ctx,mgr,n,why)
        assert(R.isa(mgr,managerClass),"information_manager_unavailable")
        local plan={}
        -- Check every original path before redirecting any. All row addresses
        -- are transient and are re-obtained inside each link operation.
        log("PATH_CHECK","world="..ctx.token.." manager="..R.addr(mgr))
        prepareNames(ctx,mgr,n)
        for _,s in ipairs(P.slots) do
            local row=P.rows[s]
            assert(link(mgr,row,n)==row.source,"foreign_source_"..s)
            plan[#plan+1]={row=row,profile=n}
        end
        assert(R.current(ctx) and R.same(ctx.gi.InformationManager_,mgr),"stale_world")
        lease={profile=n,id=R.addr(mgr),mgr=mgr,tag=mgr:GetFName():ToString(),items={},world=ctx.token,partial=true}
        for _,item in ipairs(plan) do
            local row,n=item.row,item.profile
            assert(P.equal(link(mgr,row,n),row.source),"source_changed_"..row.slot)
            lease.items[#lease.items+1]=item
            assert(link(mgr,row,n,2)==row.paths[n] and link(mgr,row,n)==row.paths[n],"not_persistent_"..row.slot)
        end
        lease.partial=false
        log("ROUTE_ON","rows="..#P.slots.." manager="..lease.id.." world="..ctx.token.." scope="..why.." profile="..P.profiles[n].roman)
    end
    function M.switch(ctx,n,why)
        if n==1 or not verified then return M.restore(why) end
        local found,mgr=pcall(function() return ctx.gi.InformationManager_ end)
        if not found or not R.valid(mgr) then
            M.restore("no_manager")
            if waiting~=ctx.token then
                waiting=ctx.token
                log("ROUTE_WAIT","world="..ctx.token.." "..(found and "no_manager" or tostring(mgr)))
            end
            return false
        end
        waiting=nil
        if M.bound(n) and lease.world==ctx.token and R.same(lease.mgr,mgr) then return true end
        -- Always restore the previous original/variant pair before installing a new pair.
        if not M.restore("rebind") then return false end
        if blocked==ctx.token then return false end
        local ok,err=pcall(install,ctx,mgr,n,why)
        if not ok then
            blocked=ctx.token
            M.restore("rollback")
            log("ROUTE_ERROR","world="..ctx.token.." "..tostring(err))
        end
        return ok
    end

    local function boundCompletion(r,ctx)
        local a,mid=r.actor,r.mid
        if not R.live(a,ctx,r.ownerRole) or not R.same(a.BaseDecalMID,mid) or
            not R.same(mid:GetOuter(),a) or R.parent(mid)~=r.parent then return end
        local c=a.SkinComplition
        if not R.isa(c,completionClass) then return end
        local p,h,w=c.CachedPlayerPlane,c.CachedHangarPlane,c.CachedWingman
        if r.ownerRole=="player" then
            if not R.same(p,a) or R.valid(h) or R.valid(w) then return end
        elseif r.ownerRole=="display" or r.ownerRole=="hangar" then
            if not R.same(h,a) or R.valid(p) or R.valid(w) then return end
        elseif r.ownerRole=="wing" then
            if not R.same(w,a) or R.valid(p) or R.valid(h) then return end
        else return end
        return c
    end

    function M.attached(ctx,r) return boundCompletion(r,ctx)~=nil end

    -- An open grid retains vanilla links for ordinary previews. For an existing
    -- actor, hand its own completion object the selected MIC BEFORE it creates
    -- the replacement instance. The same path handles a late async completion.
    function M.refresh(ctx,r,n)
        if not verified or r.block or r.profile==n or not P.rows[r.slot] then return false,"scope" end
        if n~=1 and (not M.bound(n) or blocked==ctx.token or lease.world~=ctx.token
            or not R.same(lease.mgr,ctx.gi.InformationManager_)) then return false,"route_failed" end
        local c=boundCompletion(r,ctx)
        if not c then return false,"binding" end
        local row=P.rows[r.slot]
        local target=resolve(row,n)
        if not R.current(ctx) or not R.same(c,boundCompletion(r,ctx)) then return false,"retired" end
        local current=R.material(r.actor,r.ownerRole,ctx,r.mid)
        if not current or current.block or current.slot~=r.slot or current.profile~=r.profile
            or current.left~=r.left or current.right~=r.right then return false,"changed" end
        if n~=1 and (not M.bound(n) or not R.same(lease.mgr,ctx.gi.InformationManager_) or
            link(lease.mgr,row,n)~=row.paths[n]) then return false,"route_changed" end
        -- The reflected RequestID is ignored by the native completion. Only element 0
        -- of LoadedObjects is consumed. No direct game function addresses are called.
        c:OnCompleteLoadDecal(1,{target})
        if not R.live(r.actor,ctx,r.ownerRole) then return false,"retired" end
        local now=r.actor.BaseDecalMID
        local want=row.paths[n]
        if not R.identity(now) or not R.same(now:GetOuter(),r.actor) or not P.equal(R.parent(now),want) then
            return false,"parent_readback"
        end
        return true,R.identity(now)
    end
    return M
end
