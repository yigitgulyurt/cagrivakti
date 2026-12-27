// Keep an epoch anchor paired with elapsed time. Never change the global Date API.
window.cvClock = (() => {
    const interval = 300000;
    let anchor, pending, timer, notice, lastNotice;
    const now = () => anchor ? Math.round(anchor.utc + performance.now() - anchor.elapsed) : Date.now();
    function report() {
        if (document.readyState === 'loading' || !document.body?.dataset.page || document.querySelector('.fast-demo')) return;
        const gap = now() - Date.now();
        const message = !anchor ? 'Sunucu saatine ulaşılamadı. Cihaz saati kullanılıyor.' :
            Math.abs(gap) >= 30000 ? 'Cihaz saatiniz ' + (gap > 0 ? 'geride' : 'ileride') +
            '. Vakitler sunucu saatine göre gösteriliyor.' : '';
        if (message === lastNotice) return;
        lastNotice = message;
        notice?.remove();
        if (!message) return;
        notice = document.createElement('div');
        notice.setAttribute('role','status');
        notice.textContent=message;
        notice.style.cssText='position:fixed;top:calc(8px + env(safe-area-inset-top));left:50%;transform:translateX(-50%);z-index:99999;width:max-content;max-width:88vw;padding:10px 14px;background:#15323c;color:#ffda98;border-radius:14px;font:14px/1.5 sans-serif;pointer-events:none';
        document.body.append(notice);
        const visible=notice;
        setTimeout(()=>visible.remove(),6500);
    }
    async function sample() {
        const controller = new AbortController();
        const timeout = setTimeout(()=>controller.abort(),3500);
        const start = performance.now();
        try {
            const response = await fetch('/api/time',{cache:'no-store',credentials:'omit',signal:controller.signal});
            if (!response.ok || Number(response.headers.get('Age'))>0) throw Error();
            const {utc_ms} = await response.json();
            const end = performance.now();
            if (!Number.isSafeInteger(utc_ms) || utc_ms<1700000000000 || end-start>3500) throw Error();
            anchor = {utc:utc_ms+(end-start)/2, elapsed:end};
            window.dispatchEvent(new Event('cv-clock-sync'));
            return interval;
        } catch {
            if (anchor) {
                anchor = null;
                window.dispatchEvent(new Event('cv-clock-sync'));
            }
            return 60000;
        } finally {
            clearTimeout(timeout);
            report();
        }
    }
    function sync() {
        if (!pending) {
            clearTimeout(timer);
            pending = sample().then(delay=>{
                pending=null;
                timer=setTimeout(sync,delay);
            });
        }
        return pending;
    }
    const ready=sync();
    document.addEventListener('DOMContentLoaded',()=>ready.then(report));
    document.addEventListener('visibilitychange',()=>{if(!document.hidden) sync();});
    window.addEventListener('pageshow',event=>{if(event.persisted) sync();});
    window.addEventListener('online',sync);
    // Convert a city's wall-clock prayer time into an absolute instant.
    // The UTC offset at tomorrow's imsak may differ from tonight's offset.
    const zones = new Map();
    function zone(id) {
        if (zones.has(id)) return zones.get(id);
        const calendar = new Intl.DateTimeFormat('sv-SE',{timeZone:id});
        const clock = new Intl.DateTimeFormat('en-GB',{timeZone:id,hourCycle:'h23',
            hour:'2-digit',minute:'2-digit',second:'2-digit'});
        const day = instant=>calendar.format(instant);
        const seconds = instant=>{
            const [h,m,s]=clock.format(instant).split(':').map(Number);
            return h*3600+m*60+s;
        };
        const cache = new Map();
        function target(date, start) {
            const wall = Date.parse(date+'T00:00:00Z') + start*1000;
            if (cache.has(wall)) return cache.get(wall);
            let instant=wall;
            for(let i=0;i<3;i++){
                const local=Date.parse(day(instant)+'T00:00:00Z') + seconds(instant)*1000;
                if(local===wall) break;
                instant+=wall-local;
            }
            if(cache.size>32) cache.clear();
            cache.set(wall,instant);
            return instant;
        }
        const value={day,seconds,target,friday:date=>new Date(date+'T12:00:00Z').getUTCDay()===5};
        zones.set(id,value);
        return value;
    }
    return {now,ready,sync,zone,get usingDevice(){return !anchor;},date:()=>new Date(now())};
})();
