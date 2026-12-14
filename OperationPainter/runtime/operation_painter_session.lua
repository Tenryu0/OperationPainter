-- Session intent belongs to the local narrative selection, never to a particular REX pawn.
return function(P,R,U,pref,M,log)
    local frame,hot,nextScan,nextMenu=0,0,0,0
    local selected,authorized,instance,token=pref.get(),false,nil,nil
    local retry,tries,focusRetry=0,0,false
    local widgets={}
    local observed,attempts,events={},{},{}
    local allowed,forced=1,false
    local focus,editId,veto,closed=0,nil,0,0

    local function event(k,v)
        if events[k]~=v then events[k]=v;log(k,v) end
    end
    local function burst(n)
        hot=math.max(hot,frame+n)
        nextScan=frame
    end
    local function choose(value,why)
        if selected==value then return end
        selected=value
        authorized=false
        editId=nil;veto=0
        log("SELECT","variant="..P.profiles[value].roman.." reason="..why.." tick="..frame)
        burst(24)
    end
    local function profile(ctx)
        if M.ready() then return true end
        if frame<retry or tries>=3 then return false end
        tries=tries+1;retry=frame+30
        local ok,value=pcall(M.check,ctx)
        if not ok or not value then event("MIC_ERROR",tostring(value));return false end
        return true
    end
    local function context()
        local ctx,why=R.context()
        if not ctx then
            M.restore("leave_campaign")
            if why=="not_standalone" or why=="net_driver_present" or why=="not_single_player" or
                (why and why:find("/Menu/PL_MainMenu",1,true)) then
                authorized=false
                selected=pref.get()
                token=nil
            end
            event("SUSPEND",tostring(why))
            return
        end
        events.SUSPEND=nil
        if instance and instance~=ctx.instance then choose(pref.get(),"new_game_instance") end
        instance=ctx.instance
        if token~=ctx.token then
            M.restore("world")
            token=ctx.token
            R.prune(ctx)
            U.forget()
            observed,attempts,events={},{},{}
            focus,editId,veto,closed=0,nil,0,0
            tries,retry,nextMenu,focusRetry=0,0,0,false
            authorized,allowed,forced=false,1,false
            burst(90)
            log("WORLD","map="..ctx.map.." variant="..P.profiles[selected].roman.." tick="..frame)
        end
        return ctx
    end
    local function menu(ctx)
        if ctx.domain~="preview" or frame<nextMenu then return end
        local page,k=U.page(ctx)
        if focus~=k then
            event("FOCUS","state="..k)
            if k==0 then closed=frame end
            burst(48)
        end
        local reopen=focus~=1
        focus=k
        nextMenu=frame+(k==1 and 3 or 6)
        -- A foreign grid (3) only suspends routing via focus. It cannot change
        -- this aircraft's narrative selection or its own ordinary-skin veto.
        if k==2 then choose(1,"ordinary") end
        local cold=not M.ready()
        -- Preflight can exhaust its three attempts before the picker exists.
        -- Reserve one user-triggered retry per hangar. Never enable without a valid container.
        if k==1 and reopen and cold and tries==3 and not focusRetry then
            focusRetry=true
            tries,retry=2,0
            log("MIC_RETRY","reason=narrative_focus")
        end
        if k==1 and profile(ctx) then
            if cold then
                local current,check=U.page(ctx)
                if check~=1 or not R.same(page,current) then focus=4;nextMenu=frame+1;return end
            end
            local value=U.choice(page,pref.get(),reopen)
            pref.select(value)
            choose(value,"native_zero_menu")
        else
            if k==1 and cold and tries>=3 then event("MENU_BLOCKED","MIC validation failed; check mount log") end
            U.remove(page)
        end
        -- The edit model is a veto only. Value 3 also occurs during valid sortie transitions.
        if selected~=1 and (k==1 or (k==0 and frame-closed<=90)) then
            local value,id=U.model(ctx)
            if k==1 and value==1 then editId=id end
            if k==0 and id and id==editId and value==2 then
                veto=veto+1
                if veto>=3 then choose(1,"confirmed_ordinary") end
            else veto=0 end
        end
    end
    local function detail(r)
        return "role="..r.role.." actor="..r.actorId.." mid="..r.midId.." slot="..r.slot
    end
    local function refresh(ctx,r,want)
        -- Open the lookup only for a qualified preview batch. Ordinary cards
        -- must see stock names again before the game gets control back.
        if want~=1 and not M.bound(want) then
            if ctx.domain~="preview" or focus~=1 then return false,"route_inactive" end
            if not M.attached(ctx,r) then return false,"binding" end
            if not M.switch(ctx,want,"preview") then return false,"route_failed" end
        end
        return M.refresh(ctx,r,want)
    end
    local function inspect(ctx,rows,want)
        if allowed~=want then attempts,observed={},{};allowed=want end
        local seen={}
        for _,r in ipairs(rows) do
            local key=r.serial.."|"..r.midId.."|"..r.parent
            local status=r.reason or P.profiles[r.profile].roman
            local state=P.profiles[r.profile or 1]
            local matches=P.equal(r.color,state.Basecolor) and P.equal(r.live,state.Livemap)
            if not r.block then status=status.." pair="..(matches and "ok" or "unexpected") end
            seen[key]=status
            if observed[key]~=status then
                log(r.block or "BOUND",detail(r).." state="..status.." tick="..frame..
                    " route="..P.profiles[M.route()].roman.." recent_render="..R.rendered(r.actor))
                if not r.block and ctx.domain=="preview" and r.ownerRole=="display" then
                    local ok,body=pcall(R.body,ctx,r)
                    log("BODY_SLOTS",detail(r).." target="..P.profiles[r.profile].roman..
                        " state="..(ok and body or "unverified reason=read").." tick="..frame)
                end
            end
            -- Late native loads can finish after a selection change. Only refresh a
            -- mismatched, still-bound object and never submit the same request twice.
            if not r.block and r.profile~=want and not attempts[key] and (want==1 or authorized) then
                if matches then
                    attempts[key]=true
                    local ok,done,value=pcall(refresh,ctx,r,want)
                    if ok and done then
                        log("NATIVE_REFRESH","domain="..ctx.domain.." "..detail(r).." to="..P.profiles[want].roman.." new="..value)
                        burst(12)
                    elseif ok and value=="binding" then
                        -- No engine callback occurred. Allow the native owner link to settle.
                        attempts[key]=nil
                        if observed[key]~=status then log("NO_BINDING",detail(r)) end
                    else
                        log("REFRESH_SKIP",detail(r).." reason="..tostring(ok and value or done))
                    end
                end
            end
        end
        -- A name/address may be reused after a native rebuild. Deduplicate only
        -- while this exact binding is still present.
        for key in pairs(attempts) do if not seen[key] then attempts[key]=nil end end
        observed=seen
    end
    local S={}
    function S.ui(kind,o)
        widgets[#widgets+1]={kind=kind,object=o}
        nextMenu=0
        burst(24)
    end
    function S.world() burst(90);nextMenu=0 end
    function S.ending(a) R.drop(a) end
    function S.poll()
        frame=frame+1
        if not R.initialized then R.bootstrap() end
        if frame<nextScan and frame<nextMenu then return end
        local ctx=context()
        if #widgets>0 then
            local incoming=widgets;widgets={}
            for _,w in ipairs(incoming) do
                if w.kind=="model" or (ctx and ctx.domain=="preview" and R.valid(w.object)
                    and R.same(w.object:GetWorld(),ctx.world)) then U.capture(w.object,w.kind) end
            end
        end
        if not ctx then nextMenu=frame+6;nextScan=frame+1;return end
        if ctx.domain=="preview" then menu(ctx) else nextMenu=frame+6 end
        local viewer=ctx.domain=="preview" and U.viewer(ctx)
        local want=not viewer and (focus==0 or focus==1) and not R.forced(ctx) and selected or 1
        -- An explicit ordinary selection outranks the saved dropdown preference.
        if want~=1 and ctx.domain=="preview" and focus==0 and U.model(ctx)==2 then want=1 end
        if want~=1 and not profile(ctx) then want=1 end
        if not M.ready() then nextScan=frame+4;return end
        if not R.current(ctx) then M.restore("stale");return end
        if allowed~=(forced and 1 or want) then burst(24) end
        local rows
        if frame>=nextScan and frame<=hot then
            local counts
            rows,counts=R.scan(ctx)
            forced=counts.forced
            if want~=1 and not forced then
                for _,r in ipairs(rows) do
                    if not r.block and r.role~="wing" and P.rows[r.slot] and P.rows[r.slot].role=="player" then
                        authorized=true;break
                    end
                end
            end
        end
        if forced then want=1 end
        -- The grid shares positive campaign IDs with ordinary preview cards.
        -- Scope grid redirection to the same tick as the native refresh.
        local route=focus==0 and want or 1
        local clean=M.switch(ctx,route,route~=1 and "native_load" or viewer and "viewer" or focus~=0 and "grid" or "original_or_forced")
        -- A transient, unreadable picker must not force a visible I/II switch.
        if (focus==4 and not viewer) or not clean then
            if want~=1 and ctx.domain=="preview" then event("PREVIEW_SKIP","reason=route_failed") end
            nextScan=frame+1;return
        end
        if rows then inspect(ctx,rows,want) end
        if focus==1 and M.bound() then M.restore("preview_done") end
        nextScan=frame+(frame<hot and 1 or 4)
    end
    function S.begin(a)
        if R.track(a) then burst(48) end
    end
    function S.created(mid)
        if not R.valid(mid) then return end
        local a=mid:GetOuter()
        if R.valid(a) then S.begin(a) end
    end
    return S
end
