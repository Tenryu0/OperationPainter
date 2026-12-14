-- Operation Painter. Static definitions are generated only from validated local data.
return function(P)
-- Package directories and cooked names can differ in case (WINGMAN vs Wingman).
function P.equal(a,b)
    return a==b or (type(a)=="string" and type(b)=="string" and a:lower()==b:lower())
end
local function lookup(t,k)
    if t[k] then return t[k] end
    for name,value in pairs(t) do if P.equal(name,k) then return value end end
end
P.native=P.profiles[1]
P.normal=P.native.Normalmap
P.campaign="/Game/Blueprints/System/BP_LiveGameMode.BP_LiveGameMode_C"
P.hangar="/Game/Blueprints/System/BP_LiveHangarGameMode.BP_LiveHangarGameMode_C"

local admitted = {}
for _,s in ipairs(P.slots) do
    local row=P.rows[s]
    local role=assert(row.role)
    for n,path in ipairs(row.paths) do
        assert(not admitted[path:lower()],"duplicate_mic")
        admitted[path:lower()]={slot=s,role=role,profile=n}
    end
end
function P.rule(parent)
    return parent and admitted[parent:lower()]
end
function P.check(role, parent, color, left, right)
    local protect = lookup(P.protected.materials,parent) or lookup(P.protected.colors,color)
        or lookup(P.protected.marks,left) or lookup(P.protected.marks,right)
    if protect then return nil, "PROTECT", protect end
    local rule = P.rule(parent)
    if not rule then return nil, "SKIP", "not_allowlisted" end
    if role ~= "display" and role ~= "sequence" and role ~= rule.role and not (role == "hangar" and rule.role == "player") then
        return nil, "SKIP", "role_mismatch"
    end
    return rule.slot
end
function P.domain(map, mode)
    -- World families only. Reject generic editor/viewer, lobby and training maps.
    local s = map:lower()
    if P.equal(mode,P.campaign) and s:match("^/game/maps/ingame/mission%d+[%w_]*/pl_mission%d+[%w_]*$") then
        if not s:find("minigame",1,true) and not s:find("_sub",1,true) then return "flight" end
    elseif P.equal(mode,P.hangar) and s:match("^/game/maps/hangar/pl_hangar%d+$") then
        return "preview"
    end
end
return P
end
