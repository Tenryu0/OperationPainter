-- The native zero row owns a profile UMG selector. Never synthesize a SkinID.
return function(R,log,dir,P)
    local U={}
    local count=#P.profiles
    assert(count>=2 and count<=4,"profile_count")
    local WBP="WBP_Menu_Hangar_AircraftSettings_Select_002_C"
    local classPath="/Game/Blueprints/UI/Menu/Hangar/WBP_Menu_Hangar_AircraftSettings_Select_002."..WBP
    local file=dir.."OperationPainterSelector.dll"
    local focus=assert(package.loadlib(file,"painter_focus"))
    local edit=assert(package.loadlib(file,"painter_edit"))
    local controlId,pageKey,lastPage
    local function read(fn,o)
        local v=fn(math.tointeger(o:GetAddress()),0x534e4949,-1,4,3,2,1)
        if v==-1 then error("AC8_layout_or_completion_incompatible") end
        if not v then error("selector_abi_or_read_failed") end
        return v
    end
    -- Hold addresses only. Resolve attached widgets from their current canvas.
    local function current(root)
        if not controlId or not R.valid(root) then return end
        for i=0,root:GetChildrenCount()-1 do
            local child=root:GetChildAt(i)
            if R.valid(child) and child:GetAddress()==controlId and
                R.isa(child,"/Script/UMG.ComboBoxString") and child:GetOptionCount()==count then
                return child
            end
        end
    end
    function U.remove(page)
        if not controlId or not R.valid(page) then return end
        local tree=page.WidgetTree
        if not R.valid(tree) then return end
        local root=tree.RootWidget
        if not R.valid(root) then return end
        if tostring(page:GetAddress()).."/"..tostring(root:GetAddress())~=pageKey then return end
        local old=current(root)
        controlId,pageKey=nil,nil
        if old then old:RemoveFromParent() end
    end
    -- Per-world handles only. No UObject receives a script delegate.
    local pages,viewers,models={},{},{}
    local sets={page=pages,viewer=viewers,model=models}
    function U.forget()
        controlId,pageKey,lastPage=nil,nil,nil
        pages,viewers={},{}
        sets.page,sets.viewer=pages,viewers
    end
    function U.hasPanel()
        return next(pages)~=nil or next(viewers)~=nil
    end
    local function register(o,kind)
        if not R.valid(o) or o:GetFName():ToString():find("Default__",1,true) then return false end
        local cls=o:GetClass()
        if not R.valid(cls) then return false end
        local name=cls:GetFName():ToString()
        if kind=="page" then
            if not R.equal(R.path(cls),classPath) then return false end
        end
        local set,id=sets[kind],o:GetAddress()
        if set[id] and R.same(o,set[id].obj) and set[id].tag==o:GetFName():ToString() then return false end
        set[id]={obj=o,tag=o:GetFName():ToString(),class=name}
        if kind=="page" then log("PANEL",P.model.." selector candidate registered") end
        return true
    end
    local warned={}
    function U.capture(o,kind)
        local ok,result=pcall(register,o,kind)
        if not ok and not warned[kind] then
            warned[kind]=true;log("UI_CAPTURE_FAILED",kind.." "..tostring(result))
        end
        return result~=false
    end
    local function live(set)
        local out={}
        for id,r in pairs(set) do
            local o=r.obj
            if R.valid(o) and o:GetAddress()==id and R.valid(o:GetClass()) and
                o:GetClass():GetFName():ToString()==r.class and o:GetFName():ToString()==r.tag then
                out[#out+1]=o
            else set[id]=nil end
        end
        return out
    end
    function U.viewer(ctx)
        for _,o in ipairs(live(viewers)) do
            if R.isa(o,"/Script/Live.LiveMenuAircraftViewerSelectSkinWidget") and
               R.same(o:GetWorld(),ctx.world) and o:IsVisible() then return true end
        end
        return false
    end
    function U.model()
        local result,identity
        for _,o in ipairs(live(models)) do
            if R.isa(o,"/Script/Live.LiveUILocalDataManager") then
                local v=read(edit,o)
                if v~=4 then
                    if result then return 4 end
                    result,identity=v,o:GetAddress()
                end
            end
        end
        return result or 4,identity
    end
    function U.page(ctx)
        local page
        local state="absent"
        for _,o in ipairs(live(pages)) do
            if R.valid(o) and R.same(o:GetWorld(),ctx.world)
                and (R.path(o:GetClass()) or ""):lower()==classPath:lower() then
                state="hidden_or_disabled"
                if o:IsVisible() and o:GetIsEnabled() then
                local parent=o:GetParent()
                local connected=true
                for _=1,12 do
                    if not R.valid(parent) then break end
                    if not parent:IsVisible() then connected=false; break end
                    parent=parent:GetParent()
                end
                if connected then
                    if page then return nil,4 end
                    page=o
                end
                end
            end
        end
        if page then state="visible" end
        if lastPage~=state then log("PAGE",state);lastPage=state end
        if not page then return nil,0 end
        return page,read(focus,page)
    end
    function U.choice(page,selected,reopen)
        assert(P.profiles[selected],"combobox_invalid_profile")
        local tree=page.WidgetTree
        assert(R.valid(tree),"widget_tree_missing")
        local root=tree.RootWidget
        assert(R.isa(root,"/Script/UMG.CanvasPanel"),"unexpected_root")
        local key=tostring(page:GetAddress()).."/"..tostring(root:GetAddress())
        local control=key==pageKey and current(root) or nil
        if not control then
            local cls=R.native("/Script/UMG.ComboBoxString")
            assert(R.valid(cls),"combobox_class_missing")
            local combo=StaticConstructObject(cls,tree)
            assert(R.valid(combo),"combobox_create_failed")
            control=combo
            for i=1,count do combo:AddOption(P.profiles[i].label) end
            assert(combo:GetOptionCount()==count,"combobox_options")
            combo:SetSelectedIndex(selected-1)
            local slot=root:AddChildToCanvas(combo)
            assert(R.valid(slot),"canvas_attach_failed")
            -- The stock list is at (240,247) in a 3840x2160 design canvas.
            -- Fit the extra picker below the grid, independent of viewport DPI.
            local width,height=3840,2160
            local ok,w,h=pcall(function()
                local lib=R.native("/Script/UMG.Default__SlateBlueprintLibrary")
                local v=lib:GetLocalSize(root:GetCachedGeometry())
                return v.X,v.Y
            end)
            if ok and type(w)=="number" and type(h)=="number" and w>480 and h>270 then width,height=w,h end
            local scale=math.min(width/3840,height/2160)
            slot:SetSize({X=274,Y=38})
            slot:SetPosition({X=width*0.0625,Y=height*0.76})
            slot:SetZOrder(190)
            combo:SetRenderTransformPivot({X=0,Y=0})
            combo:SetRenderScale({X=2.6*scale,Y=2.6*scale})
            combo:SetVisibility(0)
            assert(combo:GetSelectedIndex()==selected-1,"combobox_init_readback")
            controlId,pageKey=combo:GetAddress(),key
            log("MENU_READY",("skin=0 widget=%s canvas=%dx%d options=%d"):format(key,math.floor(width),math.floor(height),count))
        end
        if reopen and control:GetSelectedIndex()~=selected-1 then
            control:SetSelectedIndex(selected-1)
        end
        local index=control:GetSelectedIndex()
        assert(index>=0 and index<count and P.profiles[index+1],"combobox_invalid_index")
        return index+1
    end
    return U
end
