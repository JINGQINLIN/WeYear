/* 年报视频：把画报的画面逐帧画出来，用浏览器自带的 WebCodecs 编成 1080×1920 的 MP4。
   配乐由代码合成，没有版权问题。全部在本机完成。 */
const Film=(()=>{
const W=1080,H=1920,FPS=30,BEAT=60/115,HOLD=BEAT*6,OPEN=BEAT*10,BLOOM=BEAT*4,CUT=.7,TAIL=BEAT*7,V='avc1.640028',A='mp4a.40.2',RATE=48000;
const supported=()=>'VideoEncoder'in window&&'VideoFrame'in window;

/* ---- MP4 封装 ---- */
const u8=(...a)=>new Uint8Array(a),u16=n=>u8(n>>8&255,n&255),u32=n=>u8(n>>>24,n>>>16&255,n>>>8&255,n&255),str=s=>new TextEncoder().encode(s);
const cat=l=>{const o=new Uint8Array(l.reduce((s,b)=>s+b.length,0));let i=0;for(const b of l){o.set(b,i);i+=b.length}return o};
const box=(t,...c)=>{const b=cat(c);return cat([u32(b.length+8),str(t),b])},full=(t,v,f,...c)=>box(t,u8(v,f>>16&255,f>>8&255,f&255),...c),zero=n=>new Uint8Array(n);
const MATRIX=cat([u32(65536),zero(12),u32(65536),zero(12),u32(1<<30)]);
function track(k,offsets){
 const v=k.kind=='video',n=k.samples.length,runs=[];k.samples.forEach(s=>{const r=runs.at(-1);r&&r[1]==s.dur?r[0]++:runs.push([1,s.dur])});
 const total=k.samples.reduce((s,x)=>s+x.dur,0),ms=Math.round(total/k.scale*1000);
 const entry=v?box('avc1',zero(6),u16(1),zero(16),u16(k.w),u16(k.h),u32(0x480000),u32(0x480000),zero(4),u16(1),zero(32),u16(24),u16(65535),box('avcC',k.desc))
  :box('mp4a',zero(6),u16(1),zero(8),u16(2),u16(16),zero(4),u32(k.scale*65536>>>0),(()=>{const d=k.desc,dsi=cat([u8(5,d.length),d]),dec=cat([u8(4,13+dsi.length,0x40,0x15,0,0,0),u32(128000),u32(128000),dsi]);return full('esds',0,0,u8(3,3+dec.length+3),u16(1),u8(0),dec,u8(6,1,2))})());
 const stbl=box('stbl',full('stsd',0,0,u32(1),entry),full('stts',0,0,u32(runs.length),...runs.flatMap(r=>r.map(u32))),
  ...(v?[(()=>{const key=k.samples.flatMap((s,i)=>s.key?[i+1]:[]);return full('stss',0,0,u32(key.length),...key.map(u32))})()]:[]),
  full('stsc',0,0,u32(k.chunks.length),...k.chunks.flatMap((c,i)=>[u32(i+1),u32(c.length),u32(1)])),full('stsz',0,0,u32(0),u32(n),...k.samples.map(s=>u32(s.data.length))),full('stco',0,0,u32(offsets.length),...offsets.map(u32)));
 return{ms,box:box('trak',full('tkhd',0,3,zero(8),u32(k.id),zero(4),u32(ms),zero(12),u16(v?0:256),zero(2),MATRIX,u32(v?k.w*65536>>>0:0),u32(v?k.h*65536>>>0:0)),
  box('mdia',full('mdhd',0,0,zero(8),u32(k.scale),u32(total),u16(0x55c4),zero(2)),full('hdlr',0,0,zero(4),str(v?'vide':'soun'),zero(12),str('WeYear\0')),
   box('minf',v?full('vmhd',0,1,zero(8)):full('smhd',0,0,zero(4)),box('dinf',full('dref',0,0,u32(1),full('url ',0,1))),stbl)))}}
function mux(tracks){
 /* 每秒一个数据块，音视频交错；索引放在最前，便于边下边播 */
 tracks.forEach(k=>{k.chunks=[];let t=0;for(const s of k.samples){const i=Math.floor(t/k.scale);(k.chunks[i]??=[]).push(s);t+=s.dur}k.chunks=k.chunks.filter(Boolean)});
 const order=[];for(let i=0;i<Math.max(...tracks.map(k=>k.chunks.length));i++)tracks.forEach((k,j)=>k.chunks[i]&&order.push([j,k.chunks[i]]));
 const ftyp=box('ftyp',str('isom'),u32(512),str('isomiso2avc1mp41')),build=base=>{const off=tracks.map(()=>[]);let p=base;for(const[j,c]of order){off[j].push(p);p+=c.reduce((s,x)=>s+x.data.length,0)}const t=tracks.map((k,j)=>track(k,off[j]));
  return box('moov',full('mvhd',0,0,zero(8),u32(1000),u32(Math.max(...t.map(x=>x.ms))),u32(65536),u16(256),zero(10),MATRIX,zero(24),u32(tracks.length+1)),...t.map(x=>x.box))};
 const size=build(0).length,moov=build(ftyp.length+size+8),body=order.flatMap(([,c])=>c.map(s=>s.data));
 return new Blob([ftyp,moov,u32(body.reduce((s,b)=>s+b.length,8)),str('mdat'),...body],{type:'video/mp4'})}

/* ---- 配乐：低音与中频的律动。115 BPM，每幕六拍，换幕正好落在重拍上。
   音符都在中低音区并做了低通，没有清脆的高频敲击。bars 为 [起始秒, 段落] ---- */
/* 乐器：分享视频与宣传片共用同一套音色 */
function band(c,sec,beat){
 const hz=m=>440*2**((m-69)/12),mix=c.createGain(),soft=c.createBiquadFilter(),cmp=c.createDynamicsCompressor(),up=c.createGain(),lim=c.createDynamicsCompressor();
 soft.type='lowpass';soft.frequency.value=5200;soft.Q.value=.3;cmp.threshold.value=-17;cmp.ratio.value=3;cmp.attack.value=.012;cmp.release.value=.16;up.gain.value=1.75;lim.threshold.value=-2.5;lim.ratio.value=20;lim.knee.value=0;lim.attack.value=.001;lim.release.value=.09;mix.connect(soft).connect(cmp).connect(up).connect(lim).connect(c.destination);
 let seed=5;const rnd=()=>(seed=seed*16807%2147483647)/2147483647,nb=c.createBuffer(1,RATE*2,RATE),nd=nb.getChannelData(0);for(let i=0;i<nd.length;i++)nd[i]=rnd()*2-1;
 const ir=c.createBuffer(2,RATE*2.2,RATE);for(let k=0;k<2;k++){const d=ir.getChannelData(k);let y=0;for(let i=0;i<d.length;i++){y+=((rnd()*2-1)-y)*.28;d[i]=y*(1-i/d.length)**2.6*2}}
 const verb=c.createConvolver(),wet=c.createGain(),bus=c.createGain();verb.buffer=ir;wet.gain.value=.34;verb.connect(wet).connect(mix);bus.connect(mix);bus.connect(verb);/* bus 随底鼓起伏 */
 const env=(p,t,a,v,l)=>{p.setValueAtTime(.0001,t);p.linearRampToValueAtTime(v,t+a);p.exponentialRampToValueAtTime(.0001,t+l)};
 const tone=(m,t,l,v,{type='sine',a=.008,cut=1200,to=.35,pan=0,out=bus,det=0}={})=>{if(t<0||t>=sec)return;const o=c.createOscillator(),f=c.createBiquadFilter(),g=c.createGain(),p=c.createStereoPanner();o.type=type;o.frequency.value=hz(m);o.detune.value=det;f.type='lowpass';f.frequency.setValueAtTime(cut,t);f.frequency.exponentialRampToValueAtTime(Math.max(120,cut*to),t+l);p.pan.value=pan;env(g.gain,t,a,v,l);o.connect(f).connect(g).connect(p).connect(out);o.start(t);o.stop(t+l+.05)};
 const air=(t,l,v,f0,f1,{q=.8,type='bandpass',a=.004,out=mix}={})=>{if(t<0||t>=sec)return;const n=c.createBufferSource(),f=c.createBiquadFilter(),g=c.createGain();n.buffer=nb;n.loop=true;f.type=type;f.Q.value=q;f.frequency.setValueAtTime(f0,t);f.frequency.exponentialRampToValueAtTime(f1,t+l);env(g.gain,t,a,v,l);n.connect(f).connect(g).connect(out);n.start(t,rnd());n.stop(t+l+.05)};
 const kick=(t,v=.46)=>{if(t>=sec)return;const o=c.createOscillator(),g=c.createGain();o.frequency.setValueAtTime(128,t);o.frequency.exponentialRampToValueAtTime(46,t+.09);env(g.gain,t,.003,v,.3);o.connect(g).connect(mix);o.start(t);o.stop(t+.35);bus.gain.setValueAtTime(.42,t);bus.gain.linearRampToValueAtTime(1,t+beat*.62)};
 const clap=(t,v=.21)=>{[0,.011,.023].forEach((d,i)=>air(t+d,.09+i*.05,v*(i==2?1:.6),1250,900,{q:1.1}));air(t,.2,v*.35,1700,900,{out:verb})},shake=(t,v)=>air(t,.07,v,3300,2700,{q:.9,a:.014});
 const boom=(t,v)=>{const o=c.createOscillator(),g=c.createGain();o.frequency.setValueAtTime(84,t);o.frequency.exponentialRampToValueAtTime(31,t+1);env(g.gain,t,.005,v,2.1);o.connect(g).connect(mix);o.start(t);o.stop(t+2.2)};
 /* 暖色电钢：基音加一点柔和的二次谐波 */
 const keys=(ms,t,l,v)=>ms.forEach((m,i)=>{const p=(i/(ms.length-1)-.5)*.8;tone(m,t+i*.004,l,v,{cut:1500,pan:p,a:.01});tone(m,t+i*.004,l*.7,v*.5,{type:'triangle',cut:900,pan:-p,a:.012});tone(m+12,t,l*.35,v*.13,{cut:1300,pan:p})});
 const pad=(ms,t,l,v)=>ms.forEach((m,i)=>[-6,7].forEach((d,j)=>tone(m,t,l,v,{type:'sawtooth',cut:620,to:.8,a:l*.35,det:d,pan:(j?1:-1)*(.3+i*.12)})));
 return{mix,bus,tone,air,kick,clap,shake,boom,keys,pad}}
/* Am9 – Fmaj7 – Cmaj9 – G6，根音与和声都压在中低区 */
 const CH=[[33,[52,55,59,60]],[29,[52,53,57,60]],[36,[52,55,59,62]],[31,[50,55,59,64]]];
/* 一幕六拍的律动：切分的贝斯、和弦与拍手。rest 时底鼓让出前半，留一次呼吸 */
function groove(B,t,at,[root,ms],k,{rest=false,len=6}={}){
 const{tone,bus,kick,clap,shake,keys,pad}=B;
 for(let i=rest?3:0;i<len;i++)kick(t+at(i));for(let i=rest?5:1;i<len;i+=2)clap(t+at(i));for(let i=0;i<len*2;i++)shake(t+at(i*.5+(i%2?.06:0)),i%2?.042:.016);
 [[0,.42,0],[.75,.22,0],[1.5,.36,12],[2.25,.2,0],[2.5,.3,7],[3.5,.4,0],[4.25,.22,12],[4.5,.3,0],[5.25,.2,7],[5.5,.3,10],[6.25,.22,0],[6.75,.3,12],[7.5,.3,7]].forEach(([n,l,d])=>{if(n>=len||rest&&n<2.5&&n)return;tone(root+d,t+at(n),l,.13,{out:bus,cut:300,to:.6});tone(root+12+d,t+at(n),l,.19,{type:'sawtooth',cut:640,to:.3});tone(root+12+d,t+at(n),l,.12,{type:'triangle',cut:900,to:.4})});
 (rest?[[0,3]]:[[0,.62],[1.5,.4],[2.75,.5],[4,.42],[4.75,.6],[6.5,.5]]).forEach(([n,l],i)=>n<len&&keys(ms,t+at(n),at(l)+.2,i?.2:.26));pad(ms,t,at(len)*1.12,.045);
 if(k%2)[[1,2],[1.75,3],[3.25,1],[5,2],[6.25,3]].forEach(([n,i])=>n<len&&tone(ms[i],t+at(n),.46,.26,{type:'triangle',cut:1000,pan:n%2?.35:-.35}))}
/* 每一幕的律动只有八种不同的写法，各渲染一次就够；余音留 2.6 秒，自然落进下一幕 */
const TAILS=2.6,part=async(sec,play)=>{const c=new OfflineAudioContext(2,Math.ceil(sec*RATE),RATE);play(band(c,sec,BEAT));return c.startRendering()};
async function bars(n,rise){const at=x=>x*BEAT,made=new Map(),id=k=>k%4+(k%5==4?'r':''),need=[...new Map([...Array(n).keys()].map(k=>[id(k),k])).values()];
 await Promise.all(need.map(async k=>made.set(id(k),await part(HOLD+TAILS,B=>{B.boom(0,.12);groove(B,0,at,CH[k%4],k,{rest:k%5==4});if(rise&&k%4==3)[5,5.25,5.5,5.75].forEach((x,i)=>B.air(at(x),.09,.05+i*.025,700,500))}))));return k=>made.get(id(k))}
/* 把各段叠进一条音轨。ring 时首尾相接 */
function lay(sec,list,ring){const total=Math.round(sec*RATE),out=new AudioBuffer({numberOfChannels:2,length:total,sampleRate:RATE});let peak=0;
 for(let ch=0;ch<2;ch++){const o=out.getChannelData(ch);for(const[at,b]of list){const d=b.getChannelData(ch),t=Math.round(at*RATE);for(let i=0;i<d.length;i++){const j=t+i;if(j<total)o[j]+=d[i];else if(ring)o[j%total]+=d[i];else break}}for(let i=0;i<total;i++)peak=Math.max(peak,Math.abs(o[i]))}
 if(peak>.98)for(let ch=0;ch<2;ch++){const o=out.getChannelData(ch);for(let i=0;i<total;i++)o[i]*=.98/peak}return out}
/* 分享视频配乐，115 BPM，换幕落在重拍。卡片选得再多，也只是把律动接下去 */
async function music(n){
 const at=x=>x*BEAT,end=OPEN+n*HOLD,sec=end+TAIL;
 const[bar,head,tail]=await Promise.all([bars(n,true),
  /* 片头：定格 → 收拢 → 一点 → 绽放 */
  part(OPEN+TAILS,B=>{const{mix,tone,air,kick,clap,boom,keys,pad}=B;keys(CH[0][1],0,at(3.4),.24);tone(45,0,at(3),.12,{out:mix,cut:400});pad(CH[0][1],0,at(4.6),.05);air(at(1),at(3),.13,260,1900,{a:at(2.85),q:1});air(at(3.1),at(.85),.06,900,2400,{a:at(.8),q:.8});
   boom(at(4),.42);keys(CH[2][1],at(4),at(3),.3);pad(CH[2][1],at(4),at(6.4),.06);tone(36,at(4),at(5),.12,{out:mix,cut:300});[5.5,6.5,7,8,8.5,9,9.5].forEach((x,i)=>tone([48,55,60,48,55,60,64][i],at(x),.42,.26,{type:'triangle',cut:850}));[8,9].forEach(x=>kick(at(x),.36));clap(at(9.5),.2);air(at(8),at(2),.08,400,2400,{a:at(1.9)})}),
  /* 收尾：一个和弦慢慢落下 */
  part(TAIL,B=>{const{mix,tone,boom,keys,pad}=B;boom(0,.4);keys([45,52,55,59,60],0,TAIL*1.05,.32);pad(CH[0][1],0,TAIL,.06);tone(33,0,TAIL,.14,{out:mix,cut:240});mix.gain.setValueAtTime(1,TAIL-1.3);mix.gain.linearRampToValueAtTime(.0001,TAIL-.03)})]);
 return lay(sec,[[0,head],...Array.from({length:n},(_,k)=>[OPEN+k*HOLD,bar(k)]),[end,tail]])}
/* 年报的背景音乐：与分享视频同一段律动，二十幕一轮，首尾相接 */
async function loop(){const n=20,bar=await bars(n);return lay(n*HOLD,Array.from({length:n},(_,k)=>[k*HOLD,bar(k)]),true)}
async function encodeAudio(source){
 if(!('AudioEncoder'in window))return null;const cfg={codec:A,sampleRate:RATE,numberOfChannels:2,bitrate:128000};if(!(await AudioEncoder.isConfigSupported(cfg).catch(()=>({}))).supported)return null;
 const buf=await source,k={kind:'audio',scale:RATE,samples:[]};let err;const e=new AudioEncoder({output:(ch,m)=>{if(m?.decoderConfig?.description)k.desc=new Uint8Array(m.decoderConfig.description).slice();const d=new Uint8Array(ch.byteLength);ch.copyTo(d);k.samples.push({data:d,dur:1024,key:true})},error:x=>err=x});
 e.configure(cfg);const L=buf.getChannelData(0),R=buf.getChannelData(1),N=4800;for(let i=0;i<L.length&&!err;i+=N){const n=Math.min(N,L.length-i),d=new Float32Array(n*2);d.set(L.subarray(i,i+n));d.set(R.subarray(i,i+n),n);const a=new AudioData({format:'f32-planar',sampleRate:RATE,numberOfFrames:n,numberOfChannels:2,timestamp:Math.round(i/RATE*1e6),data:d});e.encode(a);a.close()}
 await e.flush();e.close();return err||!k.desc?null:k}

/* ---- 画面 ---- */
/* 片头总是封面；之后就是选中的画报，按年报里的顺序。ids 省略时用默认的九张 */
const span=n=>OPEN+n*HOLD+TAIL,length=n=>Math.round(span(Math.max(0,n)));
function story(D,mode,ids){
 const all=Posters.pages(D,mode),keep=Posters.pick(all),scenes=all.filter((p,i)=>!i||(ids?ids.includes(p.id):keep[i])),{C,ease,SE,DI,SA}=Posters,nn=x=>Number(x).toLocaleString('zh-CN');
 const last={bg:C.fire,fg:C.cream},sec=span(scenes.length-1),io=u=>{u=Math.min(1,Math.max(0,u));return u*u*u*(u*(u*6-15)+10)};
 const tail=(g,t)=>{const k=ease(t/1.3),u=ease((t-.35)/1);g.fillStyle=last.bg;g.fillRect(0,0,W,H);g.save();g.translate(W/2,H/2-190);g.rotate((1-k)*1.4);Posters.mark(g,0,0,210*k,C.cream,C.rose);g.restore();g.globalAlpha=u;g.fillStyle=C.cream;g.textAlign='center';g.font=`700 150px ${DI}`;g.fillText('WeYear',W/2,H/2+190+(1-u)*50);g.font=`700 44px ${SE}`;g.fillText(`我的 ${D.title}，说完了`,W/2,H/2+280+(1-u)*50);g.globalAlpha=1};
 /* 逐字从遮罩里进出：in 为进度 0–1，out 为离场进度 0–1 */
 const line=(g,s,y,size,{f=SE,w=900,c=C.cream,out=0,max=W-150,gap=0}={})=>{g.save();g.font=`${w} ${size}px ${f}`;let tw=g.measureText(s).width;if(tw>max){size*=max/tw;g.font=`${w} ${size}px ${f}`}g.textAlign='left';g.fillStyle=c;const ch=[...s],ws=ch.map(x=>g.measureText(x).width+gap);let x=(W-ws.reduce((a,b)=>a+b,0)+gap)/2;ch.forEach((k,i)=>{const u=io((out*1.5-i/ch.length*.5));if(u<1){g.save();g.beginPath();g.rect(x-4,y-size*1.02,ws[i]+8,size*1.34);g.clip();g.globalAlpha=1-u*u;g.fillText(k,x,y-u*size*1.15);g.restore()}x+=ws[i]});g.restore()};
 const ring=(g,x,y,S,o)=>{g.save();g.translate(x-S/2,y-S/2);Kit.disc(g.canvas,D,{size:S,labels:false,...o});g.restore()};
 /* 片头。第 0 帧就是一张完整的封面，分享出去的缩略图即为它；
    随后声纹收拢成一点，在重拍上重新绽放，滑到第一幕的位置 */
 const CX=W/2,CY=790,open=(g,t)=>{const hold=BEAT*.9,shut=io((t-hold)/(BEAT*2.35)),glow=g.createRadialGradient(CX,CY,0,CX,CY,1050);g.fillStyle=C.wine;g.fillRect(0,0,W,H);glow.addColorStop(0,'rgba(176,34,48,.42)');glow.addColorStop(1,'rgba(67,10,29,0)');g.globalAlpha=t<BLOOM?1:1-io((t-BLOOM)/1.6);g.fillStyle=glow;g.fillRect(0,0,W,H);g.globalAlpha=1;
  if(t<BLOOM){const out=io((t-hold*.7)/(BEAT*1.6)),S=1560*(1-shut*.94);if(shut<1){g.save();g.translate(CX,CY);g.rotate(shut*shut*2.6);g.translate(-CX,-CY);ring(g,CX,CY,S,{progress:1.0001-shut*.35,inner:.52,time:t+3});g.restore()}
   const p=io((shut-.8)/.2);if(p>0){const br=1+.35*Math.sin((t-hold)*9),q=1-io((t-BLOOM+.12)/.12)*.2,rr=15*p*br*q,h=g.createRadialGradient(CX,CY,0,CX,CY,rr*9);h.addColorStop(0,'rgba(255,170,140,.6)');h.addColorStop(1,'rgba(240,96,63,0)');g.fillStyle=h;g.fillRect(CX-rr*9,CY-rr*9,rr*18,rr*18);g.fillStyle='#ffe3d8';g.beginPath();g.arc(CX,CY,rr,0,7);g.fill()}
   line(g,'我的聊天年报',CY-128,62,{out});line(g,D.title,CY+118,D.title.length>4?170:290,{f:DI,w:700,out,max:690});line(g,`${nn(D.sent)} 句话`,1566,104,{f:DI,w:700,out});line(g,`${nn(D.activeDays)} 天　${nn(D.talked)} 位好友`,1646,42,{w:700,c:'#e9bfc3',out});
   g.save();g.globalAlpha=1-out;Posters.mark(g,CX-70,1790,25,C.cream,hexa(C.cream,.6));g.fillStyle=C.cream;g.font=`700 38px ${DI}`;g.textAlign='left';g.fillText('WeYear',CX-30,1803);g.restore();return}
  /* 绽放：从中心弹开，再滑到第一幕声纹所在的位置 */
  const u=t-BLOOM,b=ease(u/1.5),mv=io((u-.15)/1.5),S1=1240,x1=W-S1+230+S1/2,y1=-20+S1/2,S=(1560+(S1-1560)*mv)*(.06+.94*b);g.save();const x=CX+(x1-CX)*mv,y=CY+(y1-CY)*mv;g.translate(x,y);g.rotate((1-b)*-1.9);g.translate(-x,-y);ring(g,x,y,S,{progress:Math.min(1,.45+b*.6),inner:.52+.48*mv,time:t+3});g.restore();
  const w=ease(u/1.1);if(w<1){g.save();g.globalAlpha=(1-w)*.75;g.strokeStyle='#ffc3b0';g.lineWidth=5*(1-w)+.5;g.beginPath();g.arc(CX,CY,40+w*1050,0,7);g.stroke();g.restore()}
  Posters.frame(g,H,scenes[0],u-.45,D.title,true)};
 const hexa=(h,a)=>h+Math.round(a*255).toString(16).padStart(2,'0');
 const from=i=>i?OPEN+(i-1)*HOLD:0,one=(g,i,t)=>!i?open(g,t):i<scenes.length?Posters.frame(g,H,scenes[i],t,D.title):tail(g,t);
 /* 与报告同样的幕布转场：后一幕带着圆角滑上来 */
 const draw=(g,t)=>{const i=t<OPEN?0:Math.min(scenes.length,1+Math.floor((t-OPEN+1e-6)/HOLD)),r=t-from(i);if(i&&r<CUT){const k=ease(r/CUT);g.save();g.translate(0,-H*.12*k);one(g,i-1,t-from(i-1));g.restore();g.fillStyle=`rgba(20,0,8,${.35*k})`;g.fillRect(0,0,W,H);const y=H*(1-k);g.save();g.beginPath();g.roundRect(0,y,W,H+80,60*(1-k)+.01);g.clip();g.translate(0,y);one(g,i,r);g.restore()}else one(g,i,r)};
 return{draw,sec,n:scenes.length-1}}

/* 通用编码：draw(画布上下文, 秒) 画一帧，可为异步；audio 为 AudioBuffer 或其 Promise */
async function encode({width,height,fps,seconds,draw,audio,bitrate,codec=V,progress=()=>{}}){
 const cv=document.createElement('canvas'),n=Math.round(seconds*fps);cv.width=width;cv.height=height;const g=cv.getContext('2d',{alpha:false});
 const k={kind:'video',id:1,w:width,h:height,scale:fps*1000,samples:[]};let err,last=-1;
 const cfg={codec,width,height,bitrate,framerate:fps,latencyMode:'quality',avc:{format:'avc'}};if(!(await VideoEncoder.isConfigSupported(cfg)).supported)throw Error('这台设备不支持 H.264 编码');
 const sound=audio?await encodeAudio(audio).catch(()=>null):null;
 const e=new VideoEncoder({output:(ch,m)=>{if(m?.decoderConfig?.description)k.desc=new Uint8Array(m.decoderConfig.description).slice();if(ch.timestamp<last)err=Error('编码器输出了乱序帧');last=ch.timestamp;const d=new Uint8Array(ch.byteLength);ch.copyTo(d);k.samples.push({data:d,dur:1000,key:ch.type=='key'})},error:x=>err=x});
 e.configure(cfg);
 for(let i=0;i<n;i++){if(err)throw err;await draw(g,i/fps);const f=new VideoFrame(cv,{timestamp:Math.round(i/fps*1e6),duration:Math.round(1e6/fps)});e.encode(f,{keyFrame:i%(fps*2)==0});f.close();
  if(i%4==0){progress(i/n);await new Promise(r=>{const c=new MessageChannel();c.port1.onmessage=r;c.port2.postMessage(0)})}while(e.encodeQueueSize>6)await new Promise(r=>setTimeout(r,2))}
 await e.flush();e.close();if(err)throw err;const tracks=[k];if(sound){sound.id=2;tracks.push(sound)}progress(1);return mux(tracks)}
async function make(D,mode,ids,progress,opt={}){const{draw,sec,n}=story(D,mode,ids);return encode({width:W,height:H,fps:FPS,seconds:sec,draw,audio:music(n),bitrate:opt.bitrate||9e6,progress})}
return{supported,encode,make,story,music,loop,length,band,groove,CH,W,H,FPS}})();
