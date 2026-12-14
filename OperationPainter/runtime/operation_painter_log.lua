-- Keep logging independent of UE4SS's global logging configuration.
return function(dir)
    local file=dir.."OperationPainterSelector.dll"
    local function noop() end
    local ok,send=pcall(package.loadlib,file,"painter_log")
    if not ok or type(send)~="function" then return noop end
    local success,mode=pcall(function()
        local read=assert(package.loadlib(file,"painter_diagnostic"))
        return read(2,1)
    end)
    local diagnostic=success and mode==2
    local normal={
        READY=true,CONFIG=true,SAVED=true,MIC_OK=true,
        DISABLED=true,SAVE_FAILED=true,MIC_ERROR=true,MENU_BLOCKED=true,
        ROUTE_ERROR=true,ROLLBACK_WAIT=true,UI_CAPTURE_FAILED=true,HANDOFF=true,
        REFRESH_SKIP=true,PREVIEW_SKIP=true
    }
    local previous={}
    local function emit(event,message)
        local detail=tostring(message):gsub("[%c]"," ")
        local signature=detail:gsub(" tick=%d+","")
        if not diagnostic then
            signature=signature:gsub("actor=%S+","actor"):gsub("mid=%S+","mid"):gsub("world=%S+","world")
        end
        if previous[event]==signature then return end
        previous[event]=signature
        local line=("[OperationPainter] "..event.." "..detail):sub(1,512)
        -- Pass bounded integers instead of relying on private Lua string layouts.
        local padded=line..string.rep("\0",(-#line)%8)
        local pieces={}
        for pos=1,#padded,8 do pieces[#pieces+1]=string.unpack("<i8",padded,pos) end
        send(line,0x4f504c47,#line,table.unpack(pieces))
    end
    return function(event,message)
        if diagnostic or normal[event] then pcall(emit,event,message) end
    end
end
