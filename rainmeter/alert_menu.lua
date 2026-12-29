local mode
local function label()
    SKIN:Bang('!SetOption','Action9','Text',SKIN:GetVariable('Mode'..mode))
    SKIN:Bang('!UpdateMeter','Action9')
    SKIN:Bang('!Redraw')
end
function Initialize()
    mode=(tonumber(SKIN:GetVariable('AlertMode','0')) or 0)%3
end
function OpenMenu()
    label()
    if mode~=0 then SKIN:Bang('!ActivateConfig','cagrivakti\\Bildirimler','Bildirimler.ini') end
end
function Cycle()
    mode=(mode+1)%3
    local vars=SKIN:GetVariable('@')..'Variables.inc'
    SKIN:Bang('!WriteKeyValue','Variables','AlertMode',tostring(mode),vars)
    local config='cagrivakti\\Bildirimler'
    if mode==0 then
        SKIN:Bang('!DeactivateConfig',config)
    else
        SKIN:Bang('!ActivateConfig',config,'Bildirimler.ini')
        SKIN:Bang('!SetVariable','AlertMode',tostring(mode),config)
        SKIN:Bang('!CommandMeasure','AlertClock','Preview()',config)
    end
    label()
end
