local matches, page, last = {}, 0, nil
local function normalize(s)
    -- UTF-8 and Windows Turkish input
    for i, ch in ipairs({"Ç","ç","Ğ","ğ","İ","ı","Ö","ö","Ş","ş","Ü","ü"}) do
        s = s:gsub(ch, ("ccggiioossuu"):sub(i,i))
    end
    for i, byte in ipairs({199,231,208,240,221,253,214,246,222,254,220,252}) do
        s = s:gsub(string.char(byte), ("ccggiioossuu"):sub(i,i))
    end
    return s:lower():gsub("[^a-z0-9]", "")
end

function Page(delta)
    local pages = math.max(1, math.ceil(#matches / 12))
    page = (page + delta) % pages
    SKIN:Bang("!HideMeterGroup", "Cities")
    for slot=0,11 do
        local id = matches[page*12+slot+1]
        if id then
            SKIN:Bang("!MoveMeter", tostring(14+182*(slot%2)), tostring(134+36*math.floor(slot/2)), "City"..id)
            SKIN:Bang("!ShowMeter","City"..id)
        end
    end
    local status = #matches==0 and "0 / 0" or (#matches.."   |   "..(page+1).." / "..pages)
    SKIN:Bang("!SetOption","Count","Text",status)
    SKIN:Bang("!UpdateMeter","Count")
    SKIN:Bang("!Redraw")
end

local previous, previousPage

function Country(code)
    if previous then return end
    previous, previousPage = matches, page
    matches, page = {}, 0
    for index, entry in ipairs(names) do
        if entry[2] == code then table.insert(matches, index) end
    end
    SKIN:Bang("!SetOption","Clear","Text","< Geri")
    SKIN:Bang("!UpdateMeter","Clear")
    Page(0)
end

function Clear()
    if previous then
        matches, page, previous = previous, previousPage, nil
        SKIN:Bang("!SetOption","Clear","Text","Temizle")
        SKIN:Bang("!UpdateMeter","Clear")
        Page(0)
    else
        SKIN:Bang("!SetVariable","Query","")
        SKIN:Bang("!UpdateMeasure","Search")
    end
end

function Update()
    local input = SKIN:GetVariable("Query","")
    if input ~= last then
        previous = nil
        SKIN:Bang("!SetOption","Clear","Text","Temizle")
        SKIN:Bang("!UpdateMeter","Clear")
        last = input
        local key = normalize(input)
        matches, page = {}, 0
        for index, entry in ipairs(names) do
            local name, kind = entry[1], entry[2]
            local visible = kind == "city" or kind == "province"
                or (key == "" and kind == "country") or (key ~= "" and kind ~= "country")
            if visible and not (kind == "province" and key == name) and name:find(key,1,true) then
                table.insert(matches,index)
            end
        end
        local label = key=="" and "Sehir veya ulke ara..." or "Ara: "..key
        if #matches==0 then label = "Sonuc yok: "..key end
        SKIN:Bang("!SetOption","Find","Text",label)
        SKIN:Bang("!UpdateMeter","Find")
        Page(0)
    end
    return #matches
end
