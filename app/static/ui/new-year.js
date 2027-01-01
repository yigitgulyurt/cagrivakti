(() => {
    const calendar = new Intl.DateTimeFormat('en-GB', {
        timeZone: 'Europe/Istanbul', year: 'numeric', month: 'numeric', day: 'numeric',
        hour: 'numeric', hourCycle: 'h23'
    });
    const banner = document.querySelector('.cv-new-year');
    function update() {
        const date = Object.fromEntries(calendar.formatToParts(
            new Date(window.cvClock?.now() ?? Date.now())
        ).map(({type, value}) => [type, value]));
        const eve = Number(date.month) === 12 && Number(date.day) === 31 && Number(date.hour) >= 12;
        const active = eve || (Number(date.month) === 1 && Number(date.day) <= 2);
        document.body.classList.toggle('cv-new-year-active', active);
        if (banner) {
            const greeting = banner.querySelector('strong');
            const title = eve ? `${Number(date.year) + 1} · Yeni yıla doğru` : `Mutlu yıllar, ${date.year}!`;
            if (greeting.textContent !== title) greeting.textContent = title;
            if (!active) banner.querySelector('details').open = false;
            banner.hidden = !active;
        }
    }
    update();
    window.addEventListener('cv-clock-sync', update);
    document.addEventListener('visibilitychange', update);
    setInterval(update, 15000);
})();
