(() => {
    const key = 'cv-favorites';
    const field = document.querySelector('#place-search');
    const strip = document.querySelector('.fav-strip');
    const star = document.querySelector('.fav-star');
    const fold = s => s.toLocaleLowerCase('tr').replaceAll('ı','i').normalize('NFD').replace(/[\u0300-\u036f]/g,'');
    const catalog = field ? JSON.parse(document.getElementById('place-data').textContent) : [];
    const fav = new Map();
    function read() {
        fav.clear();
        try {
            const saved=JSON.parse(localStorage.getItem(key)||'[]');
            for(const item of saved) {
                if (typeof item?.name==='string' && /^\/(sehir|ilce)\//.test(item.url)) fav.set(item.key,item);
            }
        } catch {}
        render();
    }
    function toggle(item) {
        if (fav.has(item.key)) fav.delete(item.key);
        else fav.set(item.key,item);
        try { localStorage.setItem(key,JSON.stringify([...fav.values()])); }
        catch { read(); alert('Favori kaydedilemedi. Tarayıcı depolama iznini kontrol edin.'); return; }
        render();
    }
    function mark(button, item) {
        const active=fav.has(item.key);
        button.textContent=active?'★':'☆';
        button.title=active?'Favorilerden çıkar':'Favorilere ekle';
        button.setAttribute('aria-pressed',active);
        button.setAttribute('aria-label',item.name+' · '+button.title);
    }
    function link(item) {
        const a=document.createElement('a');
        a.href=item.url;
        a.textContent=item.name;
        a.addEventListener('click',()=>{
            try {
                localStorage.setItem('user_city',item.key);
                localStorage.setItem('user_country',item.code);
            } catch {}
        });
        return a;
    }
    function render() {
        if(star) mark(star,star.dataset);
        if(strip) {
            strip.hidden=!fav.size;
            strip.replaceChildren();
            const edit=document.createElement('a');
            edit.href='/favoriler';
            edit.textContent='★ Favoriler';
            strip.append(edit,...Array.from(fav.values(),link));
        }
        if(!field) return;
        const q=fold(field.value.trim());
        const list=document.querySelector('#places');
        const results=catalog.filter(i=>fold([i.name,i.country,i.key].join(' ')).includes(q))
            .sort((a,b)=>Number(fav.has(b.key))-Number(fav.has(a.key))||a.name.localeCompare(b.name,'tr'));
        list.replaceChildren();
        document.querySelector('#place-count').textContent=results.length ? fav.size+' favori · '+results.length+' konum' : 'Konum bulunamadı.';
        for(const item of results) {
            const row=document.createElement('div'), a=link(item), button=document.createElement('button');
            const sub=document.createElement('small');
            sub.textContent=item.country;
            a.append(sub);
            button.className='fav-star';
            mark(button,item);
            button.onclick=()=>{toggle(item);};
            row.append(a,button);
            list.append(row);
        }
    }
    if(star) star.onclick=()=>toggle({...star.dataset});
    field?.addEventListener('input',render);
    window.addEventListener('storage',e=>{if(e.key===key)read();});
    window.addEventListener('pageshow',e=>{if(e.persisted)read();});
    read();
})();
