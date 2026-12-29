(() => {
    const atlas = document.currentScript.dataset.mode === 'atlas';
    const $ = id => document.getElementById(id);
    const status = $('map-status'), results = $('results'), locate = $('locate');
    if (!window.L) {
        status.textContent = 'Harita yüklenemedi. Sayfayı yenileyin.';
        return;
    }
    const map = L.map('tool-map', {scrollWheelZoom:false, zoomSnap:.1, minZoom:0, maxZoom:19});
    const pins = L.layerGroup().addTo(map);
    function element(tag, text) {
        const node = document.createElement(tag);
        node.textContent = text;
        return node;
    }
    let globe;
    function showRow(name, detail, value, pin, url, point) {
        const row = element('div',''), button = element('button',name);
        button.append(element('small',detail));
        button.onclick = () => {
            if(globe?.open){
                globe.focus(point);
                if($('earth').getBoundingClientRect().top<0) $('earth').scrollIntoView({block:'center'});
                return;
            }
            map.setView(pin.getLatLng(),url ? 16 : 6);
            pin.openPopup();
            if(map.getContainer().getBoundingClientRect().top<0)
                map.getContainer().scrollIntoView({block:'center'});
        };
        const action = element(url?'a':'strong',value);
        if (url) {
            action.href=url;
            action.target='_blank';
            action.rel='noopener noreferrer';
        } else action.onclick=button.onclick;
        row.append(button,action);
        results.append(row);
    }
    if (locate) {
        map.setMinZoom(12);
        const rings=L.layerGroup().addTo(map);
        const satellite=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{
            crossOrigin:'anonymous', maxZoom:19, attribution:'Esri, Vantor, Earthstar Geographics, GIS User Community'
        });
        function switchView(useSatellite){
            $('layer-note').textContent='';
            $('radar').setAttribute('aria-pressed',!useSatellite);
            $('sat').setAttribute('aria-pressed',useSatellite);
            if(useSatellite){
                rings.remove();
                satellite.addTo(map);
            } else {
                satellite.remove();
                rings.addTo(map);
            }
        }
        satellite.on('tileerror',()=>{
            if(!map.hasLayer(satellite)) return;
            switchView(false);
            $('layer-note').textContent='Uydu görüntüsü alınamadı. Radar açık.';
        });
        $('radar').onclick=()=>switchView(false);
        $('sat').onclick=()=>switchView(true);
        locate.onclick = async () => {
            locate.disabled=true;
            status.textContent='Konum bekleniyor…';
            try {
                const pos=await new Promise((resolve,reject)=>navigator.geolocation.getCurrentPosition(resolve,reject,{timeout:12000}));
                const me=L.latLng(pos.coords.latitude,pos.coords.longitude);
                const center=[+me.lat.toFixed(2),+me.lng.toFixed(2)];
                document.querySelector('.map-layout').hidden=false;
                rings.clearLayers();
                $('center-me').onclick=()=>map.setView(me,15);
                map.invalidateSize().setView(me,15);
                results.replaceChildren();
                pins.clearLayers();
                for(const radius of [250,500,1000,1500,2000]) {
                    L.circle(me,{radius,color:'#8adecb',opacity:.35,weight:1,dashArray:'4 5',fillOpacity:.035,interactive:false}).addTo(rings);
                    L.tooltip({permanent:true,direction:'center',className:'range-label'})
                        .setLatLng([me.lat+radius/111195,me.lng]).setContent(radius+' m').addTo(rings);
                }
                const userPin=L.circleMarker(me,{color:'#fff',fillColor:'#1862dc',fillOpacity:1,radius:8}).bindPopup('Konumunuz').addTo(pins);
                status.textContent='Çevredeki camiler aranıyor…';
                const data='[out:json][timeout:15];nwr(around:2800,'+center.join(',')+')["amenity"="place_of_worship"]["religion"="muslim"];out center;';
                const res=await fetch('https://overpass-api.de/api/interpreter',{
                    method:'POST',body:new URLSearchParams({data}),signal:AbortSignal.timeout(22000),credentials:'omit'
                });
                if(!res.ok) throw Error();
                const json=await res.json();
                if(json.remark) throw Error();
                const found=[];
                for(const item of json.elements) {
                    const {lat,lon}=item.center||item;
                    if(!Number.isFinite(lat)||!Number.isFinite(lon)) continue;
                    const point=L.latLng(lat,lon), distance=me.distanceTo(point);
                    const name=item.tags?.['name:tr']||item.tags?.name||'Cami / mescit';
                    if(distance<=2000 && !found.some(p=>p.name===name && p.point.distanceTo(point)<50))
                        found.push({point,distance,name});
                }
                for(const {point,distance,name} of found.sort((a,b)=>a.distance-b.distance)) {
                    const pin=L.circleMarker(point,{radius:5,color:'#10212d',weight:1.5,fillColor:'#ffbf59',fillOpacity:1}).bindPopup(element('b',name)).addTo(pins);
                    showRow(name,Math.round(distance)+' m','Yol tarifi ↗',pin,'https://www.google.com/maps/dir/?api=1&destination='+point.lat+','+point.lng);
                }
                userPin.bringToFront();
                if(found.length) {
                    const nearest=found[0];
                    map.fitBounds([me,nearest.point],{padding:[44,44],maxZoom:15});
                }
                status.textContent=found.length ? found.length+' cami ve mescit · Konum hassasiyeti ±'+Math.round(pos.coords.accuracy)+' m' : '2 km içinde kayıtlı cami bulunamadı.';
            } catch(e) {
                status.textContent=e.code===1?'Konum izni kapalı. Tarayıcıdan izin verebilir veya Google Haritalar’da arayabilirsiniz.':
                    e.code===2||e.code===3||!navigator.geolocation?'Konum alınamadı. Konum ayarlarınızı kontrol edin.':'Arama servisine ulaşılamadı. Tekrar deneyin veya Google Haritalar’da arayın.';
            } finally { locate.disabled=false; }
        };
        return;
    }
    map.setMaxZoom(10);
    const reset=()=>map.fitBounds([[-54,-177],[75,178]]);
    reset();
    $('all-world').onclick=()=>{if(globe?.open)globe.focus(null);else reset();};
    fetch('/static/tools/land.json').then(r=>r.json()).then(land=>{
        L.geoJSON(land,{interactive:false,style:{color:'#49717b',weight:.6,fillColor:'#254854',fillOpacity:1},
            attribution:'<a href="https://naturalearthdata.com">Natural Earth</a> · <a href="https://geonames.org">GeoNames</a>'}).addTo(map).bringToBack();
        if(atlas && window.createAtlasGlobe && $('planet').getContext('2d')){
            globe=window.createAtlasGlobe(map,land);
            draw();
        }
    }).catch(()=>{status.textContent='Harita yüklenemedi. Şehir listesini kullanabilirsiniz.';});
    let points=[], total=0, refresh=0, busy=false, failed=false;
    const fold=s=>s.toLocaleLowerCase('tr').replaceAll('ı','i').normalize('NFD').replace(/[\u0300-\u036f]/g,'');
    function draw() {
        const q=fold($('city-filter').value.trim()), now=cvClock.now();
        const rows=points.filter(p=>(!atlas || now-p.at<300000) && fold(p.city+' '+p.country).includes(q));
        globe?.update(rows);
        const upcoming=rows.filter(p=>p.at>now);
        const recent=rows.filter(p=>p.at<=now).reverse();
        status.textContent=(failed?'Güncelleme başarısız. ':'')+(points.length?rows.length+' sonuç · '+points.length+'/'+total+' şehirde vakit mevcut':'Vakit verisi alınamadı.');
        if(atlas) status.textContent=recent.length+' şehirde vakit yeni girdi · '+status.textContent;
        const scroll=results.scrollTop;
        results.replaceChildren();
        pins.clearLayers();
        for(const p of (atlas?[...recent,...upcoming]:[...upcoming,...recent])) {
            const past=p.at<=now, label=(p.prayer || (p.ramadan?'İftar':'Akşam'))+' · '+p.date;
            const popup=element('b',p.city+' · '+p.country);
            popup.append(element('div',label+' · '+p.time));
            const pin=L.circleMarker([p.lat,p.lon],{radius:atlas && past?8:4.5,weight:1,className:atlas&&past?'ezan-wave':'',color:atlas&&past?'#ffd187':'#072431',fillColor:past?'#ffd187':'#88e3cf',fillOpacity:1})
                .bindPopup(popup).addTo(pins);
            showRow(p.city,p.country+' · '+label,p.time,pin,null,p);
            if(past) results.lastChild.className='past';
        }
        results.scrollTop=scroll;
        if(atlas) pins.eachLayer(pin=>{if(pin.getRadius()>5) pin.bringToFront();});
    }
    $('city-filter').oninput=()=>{results.scrollTop=0;draw();};
    async function update() {
        if(document.hidden||busy) return;
        if(performance.now()<refresh && !points.some(p=>(p.at<=cvClock.now())!==p.past)) return;
        if(performance.now()>=refresh) {
            busy=true;
            try {
                const res=await fetch(atlas?'/ezan-atlasi/vakitler':'/iftar-haritasi/vakitler',{cache:'no-store',signal:AbortSignal.timeout(15000)});
                if(!res.ok) throw Error();
                const data=await res.json();
                points=data.points;
                total=data.total;
                failed=false;
            } catch { failed=true; }
            busy=false;
            refresh=performance.now()+(failed||atlas?30000:120000);
        }
        points.forEach(p=>p.past=p.at<=cvClock.now());
        draw();
    }
    status.textContent='Vakitler yükleniyor…';
    cvClock.ready.then(update);
    window.addEventListener("cv-clock-sync",update);
    document.addEventListener('visibilitychange',update);
    setInterval(update,10000);
})();
