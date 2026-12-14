-- Only injected into synthetic fixtures to observe all events without runtime filtering.
return function()
    return function(event,message) print("[OperationPainter] "..event.." "..tostring(message).."\n") end
end
