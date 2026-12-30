-- WebParser returns a server timestamp and city-local timetable in UTC seconds.
local payload, offset, entries, hideAt = '', 0, {}, 0
local names = {'Imsak','Sunrise','Noon','Afternoon','Evening','Night'}
local function number(name)
    return tonumber(SKIN:GetVariable(name,'0')) or 0
end

function Initialize()
    for i=1,6 do names[i]=SKIN:GetVariable('Prayer'..i,names[i]) end
end

local function read(data, now)
    local epoch, rows = data:match('^(%d+);(.+)$')
    if not epoch or #epoch~=10 then return end
    local nextEntries={}
    for stamp,index,hour,minute in rows:gmatch('(%d+),([1-6]),(%d%d):(%d%d);') do
        if #stamp==10 and tonumber(hour)<24 and tonumber(minute)<60 then
            table.insert(nextEntries,{at=tonumber(stamp),id=tonumber(index),time=hour..':'..minute})
        end
    end
    if #nextEntries>0 then
        entries, offset, payload=nextEntries,tonumber(epoch)-now,data
    end
end

local function show(title,detail,sound)
    SKIN:Bang('!SetOption','Prayer','Text',title)
    SKIN:Bang('!SetOption','Notice','Text',detail)
    SKIN:Bang('!UpdateMeter','*')
    SKIN:Bang('!Redraw')
    SKIN:Bang('!Show')
    hideAt=os.time()+16
    if number('AlertMode')==2 then
        local dir=SKIN:GetVariable('@')
        local path=dir..'Chime.wav'
        if sound then
            local file=io.open(dir..'Ezan.wav','rb')
            if file then file:close(); path=dir..'Ezan.wav' end
        end
        SKIN:Bang('[Play "'..path..'"]')
    end
end

function Preview()
    show(SKIN:GetVariable('PreviewTitle'),SKIN:GetVariable('PreviewNotice'),false)
end

function Update()
    if number('AlertMode')==0 then return 0 end
    local now=os.time()
    if hideAt>0 and now>=hideAt then SKIN:Bang('!Hide'); hideAt=0 end
    local data=SKIN:GetMeasure('Payload'):GetStringValue()
    if data and data~=payload then read(data,now) end
    local utc=now+offset
    for _,entry in ipairs(entries) do
        local age=utc-entry.at
        -- Never replay missed prayers when resuming from sleep.
        if age>=-300 and age<90 then
            local soon=age<0
            local event=entry.at-(soon and 300 or 0)
            if event>number('LastEvent') then
                SKIN:Bang('!SetVariable','LastEvent',tostring(event))
                SKIN:Bang('!WriteKeyValue','Variables','LastEvent',tostring(event),SKIN:GetVariable('@')..'Variables.inc')
                local detail=soon and (math.ceil(-age/60)..' '..SKIN:GetVariable('RemainingNotice')) or
                    SKIN:GetVariable(entry.id==2 and 'SunriseNotice' or 'PrayerNotice')
                show(names[entry.id]..'  '..entry.time,detail,not soon and entry.id~=2)
            end
        end
    end
    return 0
end
