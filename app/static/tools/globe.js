// Orthographic globe. The land texture is built locally from the atlas GeoJSON.
window.createAtlasGlobe = function(map,land){
    const $=id=>document.getElementById(id), panel=$('earth'), canvas=$('planet');
    const ctx=canvas.getContext('2d'), background=document.createElement('canvas');
    const bg=background.getContext('2d'), tex=document.createElement('canvas');
    tex.width=1440;tex.height=720;
    const paint=tex.getContext('2d');
    paint.fillStyle='#fff';
    for(const {geometry:g} of land.features){
        for(const polygon of g.type==='Polygon'?[g.coordinates]:g.coordinates){
            paint.beginPath();
            for(const ring of polygon){
                ring.forEach(([lon,lat],i)=>paint[i?'lineTo':'moveTo']((180+lon)*4,(90-lat)*4));
                paint.closePath();
            }
            paint.fill('evenodd');
        }
    }
    const mask=paint.getImageData(0,0,1440,720).data;
    const rad=Math.PI/180, reduced=matchMedia('(prefers-reduced-motion: reduce)');
    const flat=$('tool-map'), toggle=$('projection'), info=$('earth-info');
    let lon=32,lat=31,r=0,cx=0,cy=0,scale=1,points=[],visible=[],selected,drag,frame,dirty=true,lastFrame=0;
    const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
    function project(x,y){
        const a=(x-lon)*rad, b=y*rad, c=lat*rad;
        const z=Math.cos(b)*Math.cos(a);
        return [cx+r*Math.cos(b)*Math.sin(a),cy-r*(Math.sin(b)*Math.cos(c)-z*Math.sin(c)),
                Math.sin(b)*Math.sin(c)+z*Math.cos(c)];
    }
    function surface(){
        const size=Math.max(1,Math.round(2*r)), img=bg.createImageData(size,size);
        const ca=Math.cos(lat*rad),sa=Math.sin(lat*rad);
        // Solar declination and subsolar longitude for approximate daylight shading.
        const utc=cvClock.date(), day=(utc-Date.UTC(utc.getUTCFullYear(),0,0))/86400000;
        const tilt=23.44*rad*Math.sin(2*Math.PI*(day-81)/365.2422);
        const hour=(lon-180+360*(day%1))*rad;
        const sx=-Math.sin(hour)*Math.cos(tilt), sy=Math.sin(tilt), sz=Math.cos(hour)*Math.cos(tilt);
        for(let j=0;j<size;j++){
            const y=1-(2*j+1)/size;
            for(let i=0;i<size;i++){
                const x=(2*i+1)/size-1, d=1-x*x-y*y;
                if(d<0) continue;
                const z=Math.sqrt(d), north=y*ca+z*sa, forward=z*ca-y*sa;
                const u=Math.floor(((Math.atan2(x,forward)/rad+lon+540)%360)*4);
                const v=clamp(Math.floor((90-Math.asin(clamp(north,-1,1))/rad)*4),0,719);
                const l=mask[(v*1440+u)*4+3]/255;
                const sun=clamp((x*sx+north*sy+forward*sz+.13)*3,0,1);
                const light=(.34+.66*sun)*(.62+.38*z), rim=1/(1+45*z*z);
                const k=(j*size+i)*4;
                img.data[k]=6+(12+50*l)*light+65*rim;
                img.data[k+1]=19+(38+88*l)*light+115*rim;
                img.data[k+2]=36+(42+54*l)*light+120*rim;
                img.data[k+3]=255;
            }
        }
        bg.clearRect(0,0,background.width,background.height);
        bg.putImageData(img,Math.round(cx-r),Math.round(cy-r));
        bg.strokeStyle='#c5fff52b';bg.lineWidth=1;
        for(let i=-180;i<180;i+=30){
            bg.beginPath();
            for(let j=-90;j<=90;j+=2){
                const [x,y,z]=project(i,j);
                if(z>=0)bg.lineTo(x,y);else bg.moveTo(x,y);
            }
            bg.stroke();
        }
        for(let j=-60;j<=60;j+=30){
            bg.beginPath();
            for(let i=-180;i<=180;i+=2){
                const [x,y,z]=project(i,j);
                if(z>=0)bg.lineTo(x,y);else bg.moveTo(x,y);
            }
            bg.stroke();
        }
        bg.beginPath();bg.arc(cx,cy,r,0,Math.PI*2);bg.strokeStyle='#8ae7d8aa';bg.stroke();
        visible=points.map(p=>({p,xy:project(p.lon,p.lat)})).filter(v=>v.xy[2]>0);
        dirty=false;
    }
    function circle(x,y,radius,color,outline=false){
        ctx.beginPath();ctx.arc(x,y,radius,0,2*Math.PI);
        if(outline){ctx.strokeStyle=color;ctx.lineWidth=1.6*scale;ctx.stroke();}
        else{ctx.fillStyle=color;ctx.fill();}
    }
    function draw(t){
        frame=null;
        if(panel.hidden||document.hidden||!r)return;
        if(dirty)surface();
        ctx.clearRect(0,0,canvas.width,canvas.height);
        ctx.drawImage(background,0,0);
        const now=cvClock.now();
        let active=false;
        for(const {p,xy:[x,y]} of visible){
            const age=now-p.at;
            if(age>=300000)continue;
            if(age<0){circle(x,y,2*scale,'#9ff5e1bd');continue;}
            active=true;
            const phase=reduced.matches ? .45 : (age%2600)/2600;
            circle(x,y,(6+phase*23)*scale,'rgba(255,203,108,'+(1-phase)+')',true);
            circle(x,y,5*scale,'#ffcd72');
            circle(x,y,2*scale,'#fffaec');
        }
        if(selected){
            const [x,y,z]=project(selected.lon,selected.lat);
            if(z>0)circle(x,y,10*scale,'#fff',true);
        }
        if(active&&!reduced.matches){
            lastFrame=t;
            frame=requestAnimationFrame(animate);
        }
    }
    function animate(t){
        if(t-lastFrame>=40||dirty)draw(t);
        else frame=requestAnimationFrame(animate);
    }
    function redraw(){
        dirty=true;
        if(!frame)frame=requestAnimationFrame(draw);
    }
    function resize(){
        if(panel.hidden)return;
        scale=Math.min(1.6,devicePixelRatio||1);
        background.width=canvas.width=Math.round(canvas.clientWidth*scale);
        background.height=canvas.height=Math.round(canvas.clientHeight*scale);
        cx=canvas.width/2;cy=canvas.height/2;
        r=Math.min(cx,cy)*.9;
        redraw();
    }
    function focus(p){
        selected=p;
        if(p){lon=p.lon;lat=p.lat;}
        else{lon=32;lat=31;}
        info.textContent=p?p.city+' · '+p.prayer+' '+p.time:'Sürükleyin veya bir şehir seçin';
        redraw();
    }
    canvas.onpointerdown=e=>{
        canvas.setPointerCapture(e.pointerId);
        drag={x:e.clientX,y:e.clientY,lon,lat,moved:false};
    };
    canvas.onpointermove=e=>{
        if(!drag)return;
        const x=e.clientX-drag.x,y=e.clientY-drag.y;
        if(Math.hypot(x,y)<4&&!drag.moved)return;
        drag.moved=true;
        lon=(drag.lon-x*scale*65/r%360+360)%360;
        lat=clamp(drag.lat+y*scale*65/r,-90,90);
        redraw();
    };
    canvas.onpointercancel=()=>drag=null;
    canvas.onpointerup=e=>{
        if(drag&&!drag.moved){
            const bounds=canvas.getBoundingClientRect();
            const distance=v=>Math.hypot(v.xy[0]/scale-e.clientX+bounds.left,v.xy[1]/scale-e.clientY+bounds.top);
            const nearest=visible.slice().sort((a,b)=>distance(a)-distance(b))[0];
            if(nearest&&distance(nearest)<20)focus(nearest.p);
        }
        drag=null;
    };
    canvas.onkeydown=e=>{
        if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;
        e.preventDefault();
        lon=(lon+(e.key==='ArrowLeft'?-10:e.key==='ArrowRight'?10:0)+360)%360;
        lat=clamp(lat+(e.key==='ArrowUp'?10:e.key==='ArrowDown'?-10:0),-90,90);
        redraw();
    };
    toggle.onclick=()=>{
        flat.hidden=!flat.hidden;
        panel.hidden=!flat.hidden;
        toggle.textContent=panel.hidden?'3D küre':'Düz harita';
        if(panel.hidden)map.invalidateSize();else resize();
    };
    new ResizeObserver(resize).observe(canvas);
    document.addEventListener('visibilitychange',redraw);
    toggle.hidden=false;
    toggle.click();
    return {
        focus, get open(){return !panel.hidden;},
        update(rows){
            points=rows;
            const match=selected&&points.find(p=>p.lat===selected.lat&&p.lon===selected.lon);
            if(selected&&!match)focus(null);
            if(match){
                selected=match;
                info.textContent=match.city+' · '+match.prayer+' '+match.time;
            }
            redraw();
        }
    };
};
