    const canvas = paper.querySelector('canvas');
    const share = paper.querySelector('#mahya-share');
    const save = paper.querySelector('#mahya-save');
    const status = paper.querySelector('[role=status]');
    let file;

    function renderEdition() {
        const current = edition;
        const {date, label, lines} = current;
        if (file && file.name === 'mahya-' + date + '.png') return;
        share.disabled = save.disabled = true;
        status.textContent = '';
        canvas.setAttribute('aria-label', label + ' · Günlük Mahyamız · ' + lines.join(' '));
        const c = canvas.getContext('2d');
        c.setTransform(3,0,0,3,0,0);
        c.clearRect(0,0,360,320);
        let seed = Number(date.replaceAll('-',''));
        function random() {
            seed = (Math.imul(seed,1664525)+1013904223) >>> 0;
            return seed / 4294967296;
        }
        const ink = '#34291f';
        const stock = '#ead9b4';
        c.beginPath();
        for(let x=0;x<=360;x++) c.lineTo(x,random()*3);
        for(let y=0;y<=320;y++) c.lineTo(360-random()*3,y);
        for(let x=360;x>=0;x--) c.lineTo(x,320-random()*3);
        for(let y=320;y>=0;y--) c.lineTo(random()*3,y);
        const tint = c.createRadialGradient(166,140,40,180,160,240);
        tint.addColorStop(0,'#f7ebcd');
        tint.addColorStop(.75,stock);
        tint.addColorStop(1,'#bb8d53');
        c.fillStyle=tint;
        c.fill();
        c.strokeStyle=c.fillStyle=ink;
        c.lineWidth=1.6;
        c.strokeRect(9,9,342,302);
        c.lineWidth=.55;
        c.strokeRect(12,12,336,296);
        function rule(y) {
            c.fillRect(12,y,336,1.4);
            c.fillRect(12,y+3,336,.5);
        }
        function type(text,size,y,width) {
            c.textAlign='center';
            c.font='bold '+size+'px Georgia, "Times New Roman", serif';
            c.fillText(text,180,y,width);
        }
        type('ÇAĞRI VAKTİ    ◆    '+label.toLocaleUpperCase('tr'),10,27,310);
        rule(33);
        type('Günlük Mahyamız',38,72,315);
        rule(81);
        c.save();
        c.translate(15,93);
        c.scale(330/360,1);
        const tower = new Path2D('M-7 178L-4 75 -9 68H-4V51L-8 46H-3L0 3 3 46H8L4 51V68H9L4 75 7 178Z');
        for(const x of [24,336]) {
            c.save();
            c.translate(x,0);
            c.fill(tower);
            c.fillStyle=stock;
            c.fillRect(-4,47,8,1);
            c.fillRect(-5,69,10,1);
            c.fillRect(-3,78,1,92);
            c.restore();
        }
        c.fill(new Path2D('M0 176Q31 158 76 162Q77 139 106 136V125Q110 96 180 83Q250 96 254 125V136Q283 139 284 162Q329 158 360 176V188H0Z M179 85V76Q172 73 176 68Q178 75 185 70Q185 75 181 76V85'));
        c.strokeStyle=stock;
        c.lineWidth=1;
        c.stroke(new Path2D('M103 127H257M103 131H257M81 160H279M100 178H260M118 123Q128 97 179 86M134 123Q143 97 179 86M242 123Q232 97 181 86M226 123Q217 97 181 86'));
        c.fillStyle=stock;
        for(let i=-6;i<=6;i++) {
            const x=180+i*11;
            c.fillRect(x-2,167,4,7);
            if(Math.abs(i)<6) {
                c.fillRect(x-2,143,4,10);
                c.beginPath();
                c.arc(x,143,2,0,Math.PI*2);
                c.fill();
            }
        }
        c.restore();
        type(lines[0],25,119,252);
        type(lines[1],25,148,252);
        rule(284);
        type('cagrivakti.com.tr',13,302,250);

        // Worn ink and paper grain are baked into the shared copy.
        const pixels=c.getImageData(0,0,1080,960);
        const data=pixels.data;
        for(let i=0;i<data.length;i+=4) {
            const grain=(random()-.5)*32 + (random()<.018 ? (data[i]<120?90:-55) : 0);
            for(let k=0;k<3;k++) data[i+k]+=grain;
        }
        c.putImageData(pixels,0,0);
        canvas.toBlob(blob=>{
            if(current!==edition) return;
            if(!blob) {
                status.textContent='Kupür hazırlanamadı. Lütfen tekrar açın.';
                return;
            }
            file=new File([blob],'mahya-'+date+'.png',{type:'image/png'});
            share.disabled=save.disabled=false;
        });
    }

    function downloadPaper() {
        const link=document.createElement('a');
        link.href=URL.createObjectURL(file);
        link.download=file.name;
        link.click();
        setTimeout(()=>URL.revokeObjectURL(link.href),60000);
    }
    save.onclick=downloadPaper;
    share.onclick=async ()=>{
        const payload={files:[file]};
        try {
            if(navigator.share && navigator.canShare?.(payload)) {
                await navigator.share(payload);
            } else {
                downloadPaper();
                status.textContent='Bu tarayıcıda dosya paylaşımı yok. İndirilen kupürü paylaşabilirsin.';
            }
        } catch(error) {
            if(error.name!=='AbortError') status.textContent='Paylaşım açılamadı. PNG indir seçeneğini kullanabilirsin.';
        }
    };
