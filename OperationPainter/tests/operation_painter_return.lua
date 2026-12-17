-- Reproduce a foreign picker between destruction and recreation of a native display.
-- Uses the distribution's actual main, menu, session, policy, preferences and route.
local failed,rounds=0,0
local function retire(a)
    endcb(param(a)); a.dead=true
end
for n=1,#Config.profiles do
    selection=1
    fresh("hangar")
    local x=plane("display","012")
    picker();tick(12)
    if n>1 then flip(n) end
    assert(selection==n)
    expect(x,"012",n)
    page.hidden=true;tick(10);all(n)
    retire(x)
    local saves=commit
    page.hidden=false;focus=3;model=1;tick(30)
    all(1);assert(not combo)
    page.hidden=true;tick(110)
    local back=plane("display","012")
    tick(10)
    local wanted=Config.rows["012"].paths[n]
    if back.BaseDecalMID.Parent.name~=wanted then
        assert(legacy and n>1 and back.BaseDecalMID.Parent.name==mic("012"))
        failed=failed+1
    else
        assert(not legacy or n==1)
        expect(back,"012",n)
    end
    assert(selection==n and commit==saves)
    page.hidden=false;focus=1;model=1;tick(12)
    assert(combo.sel==n-1 and commit==saves)
    expect(back,"012",n)
    if not legacy then
        -- A late stock completion after return, prior to another menu visit.
        page.hidden=true;tick(12)
        all(n);retire(back)
        page.hidden=false;focus=3;model=3;tick(12);all(1)
        local late=plane("display","013")
        expect(late,"013",1)
        page.hidden=true;model=1;tick(12);all(n)
        expect(late,"013",n)
        show(late,"013",mic("013"));tick(12);expect(late,"013",n)
        assert(selection==n and commit==saves)
        for _,s in ipairs(Config.slots) do
            local a=plane("display",s)
            tick(3);expect(a,s,n);retire(a)
        end
        local protected=plane("display","051")
        local keep=protected.BaseDecalMID
        tick(12);assert(keep==protected.BaseDecalMID);retire(protected)
        leave();scene("hangar");worldcb();tick(15);all(n)
        local display=plane("display","014");tick(12);expect(display,"014",n)
        scene("028");worldcb();tick(8);all(n)
        local player=plane("player","015")
        local kate=plane("wing","055")
        local queen=plane("wing","051")
        tick(10);expect(player,"015",n);expect(kate,"055",n);expect(queen,"051",false)
        leave()
        fresh("hangar");tick(10);all(n)
        local a=plane("display","012")
        tick(10);expect(a,"012",n)
        picker();focus=2;model=2;tick(12);all(1)
        local stock=loadPlane(a,"004")
        page.hidden=true;tick(25)
        page.hidden=false;focus=3;model=3;tick(10)
        page.hidden=true;tick(15);all(1)
        assert(stock==a.BaseDecalMID and selection==n and commit==saves)
        page.hidden=false;model=1;focus=1;loadPlane(a,"012");tick(12)
        expect(a,"012",n);assert(selection==n and commit==saves)
    end
    rounds=rounds+1
end
for _,reason in ipairs({"missing","parent"}) do
    selection=2
    local start=#loglines+1
    fresh("hangar",reason)
    picker();tick(110);all(1);assert(has("MIC_ERROR",start))
    assert(not combo)
    leave()
end
assert(forbidden==0)
return rounds,failed
