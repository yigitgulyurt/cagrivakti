(() => {
    const bar = document.getElementById('cv-fast');
    const nav = document.querySelector("nav.navbar");
    if (!bar) return;
    if (nav) new ResizeObserver(() => bar.style.setProperty("--fast-top", nav.offsetHeight + "px")).observe(nav);
    const button = bar.querySelector('button');
    const strip = document.createElement('span');
    strip.className = 'fast-cities';
    const slots = Array.from({length: 4}, () => {
        const item = document.createElement('span');
        item.append(document.createElement('strong'), document.createElement('time'));
        strip.append(item);
        return item;
    });
    const more = document.createElement('span');
    more.className = 'fast-more';
    more.textContent = 'Liste';
    button.replaceChildren(button.querySelector('.fast-label'), strip, more);
    const panel = bar.querySelector('section');
    const list = panel.querySelector('ol');
    const summary = document.createElement('div');
    summary.className = 'fast-summary';
    const progress = document.createElement('progress');
    progress.setAttribute('aria-label', 'Vakti gelen il sayısı');
    list.before(summary, progress);
    const preview = Number(bar.dataset.preview) * 1000;
    const clock = new Intl.DateTimeFormat('sv-SE', {
        timeZone: 'Europe/Istanbul', year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
    });
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    let loaded = '', schedules, loading = false, retry = 0, timer, previous = '';
    let rotation = 0, rotateAt = 0;
    function expand(open) {
        if (open === !panel.hidden) return;
        if (!open) rotateAt = cvClock.now() + 5000;
        panel.hidden = !open;
        button.setAttribute('aria-expanded', String(open));
        if (!bar.hidden) tick();
    }
    function render(now) {
        const dawn = now <= schedules[1][schedules[1].length - 1][1];
        const index = dawn ? 1 : 2;
        const rows = schedules[index];
        const next = rows.findIndex(row => row[index] >= now);
        const finished = next === -1;
        const start = Math.max(0, Math.min(next < 0 ? rows.length : next - 1, rows.length - 7));
        const label = dawn ? 'İmsak' : 'İftar';
        const first = finished ? rows.length - 1 : next;
        const count = rows.length - first;
        const step = reduced.matches ? 0 : rotation;
        const visible = innerWidth < 640 ? 1 : innerWidth < 900 ? 2 : innerWidth < 1150 ? 3 : 4;
        const mobile = visible === 1;
        const base = Math.min(first, Math.max(0, rows.length - visible));
        // Keep the next province in view while the following provinces rotate.
        const simultaneous = rows.filter(city => city[index] === now).length;
        const offset = mobile ? step % (simultaneous || count) : step % Math.max(1, count - visible + 1);
        slots.forEach((item, i) => {
            const position = mobile ? first + offset + i : base + i + (i ? offset : 0);
            const city = rows[position];
            item.hidden = !city;
            if (!city) return;
            const [name, time] = item.children;
            if (name.textContent !== city[0] || time.textContent !== city[index]) {
                name.textContent = city[0];
                time.textContent = city[index];
                if (!reduced.matches) item.animate([{opacity:.4,transform:'translateY(3px)'},{opacity:1,transform:'none'}], 320);
            }
            item.classList.toggle('current', city[index] === now || position === first);
        });
        button.querySelector('.fast-label').textContent = finished ? 'İftar oldu' : label + ' vakti';
        if (previous === now) return;
        previous = now;
        panel.querySelector('time').textContent = now;
        panel.querySelector('b').textContent = label + ' vakitleri';
        const arrived = rows.filter(city => city[index] <= now).length;
        progress.max = rows.length;
        progress.value = arrived;
        summary.textContent = finished ? 'Tüm illerde iftar oldu. Afiyet olsun!' :
            arrived ? arrived + ' / ' + rows.length + ' ilde ' + label.toLocaleLowerCase('tr') + ' vakti geldi' :
            rows.length + ' il merkezi · Vakit sırasına göre';
        list.replaceChildren();
        for (const city of rows.slice(start, start + 7)) {
            const li = document.createElement('li');
            const time = document.createElement('time');
            time.textContent = city[index];
            li.className = city[index] < now ? 'past' : city[index] === rows[first][index] ? 'now' : '';
            const name = document.createElement('span');
            name.textContent = city[0];
            li.append(name);
            if (li.className === 'now') {
                const badge = document.createElement('small');
                badge.textContent = city[index] === now ? 'Şimdi' : 'Sıradaki';
                li.append(badge);
            }
            li.append(time);
            list.append(li);
        }
    }
    async function tick() {
        clearTimeout(timer);
        if (document.hidden || loading) return;
        const [day, now] = clock.format(preview ? new Date(preview) : cvClock.date()).split(' ');
        if (day < bar.dataset.start) {
            timer = setTimeout(tick, 30000);
            return;
        }
        if (day !== loaded && cvClock.now() >= retry) {
            bar.hidden = true;
            expand(false);
            schedules = null;
            loading = true;
            const request = new AbortController();
            const timeout = setTimeout(() => request.abort(), 15000);
            try {
                const response = await fetch(bar.dataset.url, {cache:'no-store', signal:request.signal});
                if (!response.ok) throw Error();
                const data = await response.json();
                if (data.day !== day || (data.active && !data.cities.length)) throw Error();
                if (data.active) {
                    schedules = [null, ...[1,2].map(i => data.cities.slice().sort((a,b) =>
                        a[i].localeCompare(b[i]) || a[0].localeCompare(b[0], 'tr')))];
                }
                if (!data.active) document.querySelector('.cv-fast-space')?.remove();
                loaded = day;
                previous = '';
            } catch {
                const space = document.querySelector('.cv-fast-space');
                if (space) {
                    space.classList.add('cv-fast-error');
                    space.removeAttribute('aria-hidden');
                    space.textContent = 'İl vakitleri alınamadı. Tekrar denenecek.';
                }
                retry = cvClock.now() + 60000;
            } finally {
                clearTimeout(timeout);
                loading = false;
            }
        }
        if (schedules) {
            if (bar.hidden) {
                rotation = 0;
                rotateAt = cvClock.now() + 5000;
            } else if (panel.hidden && !reduced.matches && cvClock.now() >= rotateAt) {
                rotation++;
                rotateAt = cvClock.now() + 5000;
            }
            render(now);
            bar.hidden = false;
            if (bar.nextElementSibling?.classList.contains('cv-fast-error')) bar.nextElementSibling.remove();
        }
        const minute = 60000 - cvClock.now() % 60000;
        const delay = panel.hidden && !reduced.matches ? Math.max(0, rotateAt - cvClock.now()) : minute;
        timer = setTimeout(tick, schedules ? Math.min(delay, minute) : 30000);
    }
    button.addEventListener('click', () => expand(panel.hidden));
    document.addEventListener('click', e => {if (!bar.contains(e.target)) expand(false);});
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape' && !panel.hidden) {expand(false); button.focus();}
    });
    window.addEventListener('resize', tick);
    document.addEventListener('visibilitychange', tick);
    window.addEventListener('cv-clock-sync',()=>{
        if (loaded) {
            rotateAt = cvClock.now()+5000;
            retry=0;
            tick();
        }
    });
    cvClock.ready.then(tick);
})();
