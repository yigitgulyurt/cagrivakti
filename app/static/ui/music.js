(() => {
    const panel = document.getElementById('cvMusic');
    if (!panel) return;
    const button = panel.querySelector('button');
    const volume = panel.querySelector('input');
    const status = panel.querySelector('[role=status]');
    const choice = panel.querySelector('select');
    const track = new Audio();
    track.loop = true;
    track.preload = 'none';
    const key = 'cv-music';
    let position = 0;
    function save(playing) {
        try {
            sessionStorage.setItem(key, JSON.stringify({
                song: choice.value, playing, volume: volume.value, position: track.currentTime || position
            }));
        } catch {}
    }
    function sync() {
        button.setAttribute('aria-pressed', String(!track.paused));
        button.title = track.paused ? 'Müziği başlat' : 'Müziği duraklat';
    }
    async function play() {
        status.textContent = '';
        const src = choice.selectedOptions[0].dataset.src;
        if (track.getAttribute('src') !== src || track.error) track.src = src;
        if (position) track.currentTime = position;
        try {
            await track.play();
        } catch (error) {
            if (error.name === 'AbortError') return;
            status.textContent = error.name === 'NotAllowedError'
                ? 'Devam etmek için oynata dokun.' : 'Müzik yüklenemedi. Tekrar dene.';
            save(false);
            sync();
        }
    }
    function restore() {
        let state;
        try { state = JSON.parse(sessionStorage.getItem(key)); } catch {}
        let song = state?.song;
        if (!song) {
            try { song = localStorage.getItem('cv-music-choice'); } catch {}
        }
        choice.value = song || 'seher';
        if (choice.selectedIndex < 0) choice.selectedIndex = 0;
        volume.value = state?.volume ?? 35;
        track.volume = volume.value / 100;
        position = state?.position || 0;
        sync();
        if (state?.playing) play();
    }
    choice.addEventListener('change', () => {
        const playing = !track.paused;
        track.pause();
        track.removeAttribute('src');
        track.load();
        position = 0;
        status.textContent = '';
        try { localStorage.setItem('cv-music-choice', choice.value); } catch {}
        save(playing);
        if (playing) play();
    });
    button.addEventListener('click', () => {
        if (track.paused) play();
        else {
            position = track.currentTime;
            track.pause();
            save(false);
        }
        sync();
    });
    volume.addEventListener('input', () => {
        track.volume = volume.value / 100;
        save(!track.paused);
    });
    track.addEventListener('playing', () => { sync(); save(true); });
    track.addEventListener('pause', sync);
    window.addEventListener('pagehide', () => {
        save(!track.paused);
        track.pause();
    });
    window.addEventListener('pageshow', event => { if (event.persisted) restore(); });
    restore();
})();
