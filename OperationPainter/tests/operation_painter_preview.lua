-- Every ordered pair in the actual four-entry menu. Two independently bound
-- body slots per display aircraft, including all eligible story stages.
do
    selection=1;fresh("hangar")
    local planes={}
    for slot in pairs(Variants) do planes[slot]=plane("display",slot) end
    local queen=plane("display","051")
    local keep=queen.BaseDecalMID
    picker();tick(10)
    assert(table.concat(combo.items,"|")=="Narrative Skin|Narrative Skin II|Narrative Skin III|Narrative Skin IV")
    local edges,start={},callbacks
    for i,to in ipairs({2,3,4,2,4,3,2,1,3,1,4,1}) do
        local edge=10*selection+to
        assert(to~=selection and not edges[edge])
        edges[edge]=true
        flip(to);gate(start+i*11);all(1)
        assert(selection==to and combo.sel==to-1)
        for s,a in pairs(planes) do
            expect(a,s,to)
            assert(a.PlaneBodyMesh.glass.name=="/Mock/Glass.Glass")
            assert(a.BaseDecalMID.val.TailRightDecalMap.name==obj(Variants[s].parameters.texture.TailRightDecalMap))
        end
        assert(queen.BaseDecalMID==keep and queen.PlaneBodyMesh[1]==keep and queen.PlaneBodyMesh.reads==0)
    end
    for i=1,4 do for j=1,4 do if i~=j then assert(edges[i*10+j]) end end end
    result("four labels, all 12 directed transitions x 11 stage MICs, 264 body bindings, both tail decals and intact 051")
end
for n=1,4 do
    selection=n;fresh("hangar");all(n)
    local p=plane("display","012")
    picker();tick(12);assert(combo.sel==n-1);all(1);expect(p,"012",n)
    focus=2;model=2;tick(12);all(1);expect(p,"012",1)
    local plain=loadPlane(p,"004");tick(8);assert(p.BaseDecalMID==plain and selection==n)
    loadPlane(p,"013");focus=1;model=1;tick(12);expect(p,"013",n);all(1)
    page.hidden=true;tick(10);all(n)
    leave();scene("hangar");worldcb();tick(10);all(n)
    local display=plane("display","014");tick(4);expect(display,"014",n)
    scene("028");worldcb();tick(6);all(n)
    local player=plane("player","015")
    local wing=plane("wing","055")
    local queen=plane("wing","051")
    tick(10)
    expect(player,"015",n);expect(wing,"055",n);expect(queen,"051",false)
    show(player,"015",Profiles[n==4 and 2 or 4]["015"].path)
    tick(8);expect(player,"015",n);all(n)
    leave()
end
result("each saved profile: ordinary preview + return, two hangars, sortie, late foreign-profile load, 055 and protected 051")
for n=2,4 do
    selection=n;fresh("001_sub");missing=n
    local mark=#loglines+1
    scene("hangar");worldcb();tick(100);picker();tick(12)
    assert(not combo and has("MIC_ERROR",mark) and not has("ROUTE_ON",mark))
    all(1)
end
result("each missing container blocks preflight, no name writes or native fallback")
