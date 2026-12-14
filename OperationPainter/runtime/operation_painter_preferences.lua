-- Only an explicit change in the drop-down commits this value.
return function(directory,log,P)
    local function loadfn(name)
        return assert(package.loadlib(directory.."OperationPainterSelector.dll","painter_"..name))
    end
    local read=loadfn("read")
    local write={loadfn("original"),loadfn("second"),loadfn("third"),loadfn("fourth")}
    local initial=read(-1,4,3,2,1)
    local value=P.profiles[initial] and initial or 1
    log("CONFIG",not P.profiles[initial] and "read_failed default=I" or P.model.."="..P.profiles[value].roman)
    return {
        get=function() return value end,
        select=function(slot)
            assert(P.profiles[slot],"profile_unavailable")
            if value==slot then return false end
            local result=assert(write[slot],"invalid_slot")(-1,4,3,2,1)
            value=slot
            log(result==slot and "SAVED" or "SAVE_FAILED",P.model.."="..P.profiles[slot].roman)
            return true
        end
    }
end
