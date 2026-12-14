-- Operation Painter. Native MIC routing; no MID parameter setters.
local dir=assert(debug.getinfo(1,"S").source:sub(2):match("^(.*[/\\])"))
local log=dofile(dir.."operation_painter_log.lua")(dir)
local function start()
    assert(_VERSION=="Lua 5.4" and EngineTickAvailable~=false and
        type(LoopInGameThreadAfterFrames)=="function",
        "frame_events_required")
    local P=dofile(dir.."operation_painter_policy.lua")(dofile(dir.."operation_painter_profiles.lua"))
    local pref=dofile(dir.."operation_painter_preferences.lua")(dir,log,P)
    local R=dofile(dir.."operation_painter_engine.lua")(P,log)
    local U=dofile(dir.."operation_painter_menu.lua")(R,log,dir,P)
    local M=dofile(dir.."operation_painter_route.lua")(P,R,log,dir)
    local S=dofile(dir.."operation_painter_session.lua")(P,R,U,pref,M,log)
    local enabled,busy=false,false
    local function call(fn,...)
        if not enabled then return end
        local ok,err=pcall(fn,...)
        if not ok then
            enabled=false
            pcall(M.restore,"error")
            log("DISABLED",err)
        end
    end
    local function sync(fn,...)
        if busy or not enabled then return end
        busy=true
        call(fn,...)
        busy=false
    end
    for kind,name in pairs({page="LiveMenuAircraftSetSkinSettingWidget",
        viewer="LiveMenuAircraftViewerSelectSkinWidget",model="LiveUILocalDataManager"}) do
        NotifyOnNewObject("/Script/Live."..name,function(o) call(S.ui,kind,o) end)
    end
    NotifyOnNewObject("/Script/Engine.MaterialInstanceDynamic",function(o) call(S.created,o) end)
    RegisterInitGameStatePostHook(function() call(S.world) end)
    RegisterEndPlayPreHook(function(p) call(function() S.ending(p:get()) end) end)
    RegisterBeginPlayPostHook(function(p)
        if busy then call(function() S.begin(p:get(),false) end)
        else sync(function() S.begin(p:get(),true) end) end
    end)
    enabled=true
    LoopInGameThreadAfterFrames(1,function()
        sync(S.poll)
        return not enabled
    end)
    log("READY","v="..P.version.." build=26581806 model="..P.model.." slots="..#P.profiles)
end
local ok,err=pcall(start)
if not ok then log("DISABLED",err) end
