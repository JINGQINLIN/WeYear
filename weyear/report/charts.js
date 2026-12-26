/* 报告组件库 Kit：纯函数，输入数据、输出 SVG / HTML 字符串，不依赖任何外部库。
   SVG 组件第一个参数都是可用宽度 w，由 Kit.mount 在尺寸变化时重绘，因此文字不会被缩放。 */
const Kit=(()=>{
const WD=['周一','周二','周三','周四','周五','周六','周日'];
const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const nn=x=>Number(x).toLocaleString('zh-CN');
const C=x=>x>=1e8?(x/1e8).toFixed(1)+'亿':x>=1e4?(x/1e4).toFixed(x>=1e5?0:1)+'万':nn(x);
const pct=(a,b)=>b?Math.round(a/b*100):0;
let many=false;/* 跨多年时，日期带上年份 */
const md=s=>{const[y,m,d]=s.slice(0,10).split('-');return`${many?`${y} 年 `:''}${+m} 月 ${+d} 日`};
const dur=s=>s==null?'—':s<60?Math.round(s)+' 秒':s<3600?Math.round(s/60)+' 分钟':(s/3600).toFixed(1)+' 小时';
const clock=m=>{m=(Math.round(m)+300)%1440;return String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0')};
const tip=t=>`data-tip="${esc(t)}"`;
const iso=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
const yearDays=y=>{const r=[];for(let d=new Date(y,0,1);d.getFullYear()==y;d.setDate(d.getDate()+1))r.push(iso(d));return r};
const allDays=D=>D.years.flatMap(yearDays);
/* 把每天归并成最多 366 格（多年时一格是几天的日均），声纹、天际线与点阵共用 */
function fold(D){const days=allDays(D),k=Math.ceil(days.length/366),r=[];for(let i=0;i<days.length;i+=k){const d=days.slice(i,i+k),avg=o=>d.reduce((s,x)=>s+(o[x]||0),0)/d.length;r.push({day:d[0],last:d.at(-1),said:avg(D.daily),heard:avg(D.dailyRecv)})}return r}
const setup=D=>{many=D.years.length>1};
const svg=(w,h,label,body)=>`<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(label)}">${body}</svg>`;
const T=(x,y,s,a='start',c='')=>`<text x="${x}" y="${y}" text-anchor="${a}" class="${c}">${esc(s)}</text>`;
const L=(x1,y1,x2,y2,v='grid',o='')=>`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="var(--${v})" ${o}/>`;
const DASH='stroke-width="1.5" stroke-dasharray="6 4"';
function ticks(max){for(let s=max<4?.1:1;;s*=10)for(const k of[1,2,5])if(max/(k*s)<=4){const t=[];for(let v=0;v<=Math.ceil(max/(k*s))*k*s;v+=k*s)t.push(v);return t}}
const level=(v,q)=>!v?0:1+q.filter(x=>v>x).length;
const bar=(x,y,w,h,c,i=0)=>{const r=Math.min(4,h,w/2);return h<=0?'':`<path class="gy" style="--i:${i}" fill="var(--${c})" d="M${x} ${y+h}V${y+r}q0 ${-r} ${r} ${-r}h${w-2*r}q${r} 0 ${r} ${r}V${y+h}z"/>`};
/* 单调三次插值：曲线不会冲出数据范围 */
function curve(p){
 const n=p.length;if(n<2)return n?`M${p[0]}`:'';const d=[],m=[];
 for(let i=0;i<n-1;i++)d.push((p[i+1][1]-p[i][1])/(p[i+1][0]-p[i][0]));
 for(let i=0;i<n;i++)m.push(!i?d[0]:i==n-1?d[n-2]:d[i-1]*d[i]<=0?0:2*d[i-1]*d[i]/(d[i-1]+d[i]));
 let s=`M${p[0]}`;for(let i=0;i<n-1;i++){const h=(p[i+1][0]-p[i][0])/3;s+=`C${p[i][0]+h} ${p[i][1]+m[i]*h} ${p[i+1][0]-h} ${p[i+1][1]-m[i+1]*h} ${p[i+1]}`}return s}
const smooth=(a,k=3)=>a.map((_,i)=>{const s=a.slice(Math.max(0,i-k),i+k+1);return s.reduce((x,y)=>x+y,0)/s.length});

/* 年度声纹：一圈是一年，向外是我说，向内是我听（长度取平方根）；time 让它像呼吸一样起伏 */
function disc(cv,D,{size,ratio=1,progress=1,hot=-1,ink='#fdf0f1',said='#f0603f',heard='#f3cfc4',time=0,labels=true,inner=1}={}){
 const days=fold(D),n=days.length,g=cv.getContext('2d'),R=size/2;
 const mx=Math.max(1,...days.map(d=>d.said)),mr=Math.max(1,...days.map(d=>d.heard));
 const top=Math.sqrt(Math.max(mx,mr)),base=R*.62,out=R*.36,inn=R*.27*inner;
 g.save();g.scale(ratio,ratio);g.translate(R,R);g.lineCap='round';g.lineWidth=Math.max(1.2,base*2*Math.PI/n*.46);
 const seg=(a,r1,r2,c,o)=>{g.globalAlpha=o;g.strokeStyle=c;g.beginPath();g.moveTo(Math.cos(a)*r1,Math.sin(a)*r1);g.lineTo(Math.cos(a)*r2,Math.sin(a)*r2);g.stroke()};
 days.forEach((d,i)=>{const a=i/n*2*Math.PI-Math.PI/2,k=Math.min(1,Math.max(0,progress*1.6-i/n*.6)),o=hot<0||hot==i?1:.38;
  const w=time?1+.1*Math.sin(time*1.5-i/n*Math.PI*12)*Math.sin(time*.6+i/n*Math.PI*4):1,s=Math.sqrt(d.said)/top*out*k*w,r=Math.sqrt(d.heard)/top*inn*k*w;
  if(s)seg(a,base+3,base+3+s,said,o);if(r)seg(a,base-3,base-3-r,heard,o*.8);
  if(!s&&!r)seg(a,base,base+.1,ink,d.last<D.from||d.day>D.to?.16:.4)});
 g.globalAlpha=.75;g.fillStyle=ink;g.textAlign='center';g.textBaseline='middle';g.font=`${Math.max(11,R*.034)}px Bahnschrift,"DIN Alternate",sans-serif`;
 if(labels)for(const[t,f]of many?D.years.map((y,i)=>[y,i/D.years.length]):[...Array(12)].map((_,m)=>[m+1,days.findIndex(d=>d.day.endsWith(`-${String(m+1).padStart(2,'0')}-01`))/n])){const a=f*2*Math.PI-Math.PI/2;g.fillText(t,Math.cos(a)*R*.285,Math.sin(a)*R*.285)}
 g.restore()}

/* 起伏：7 日平均面积 + 突增标注，悬停显示当天真实值 */
function wave(w,D){
 const days=allDays(D).filter(d=>d>=D.from&&d<=D.to),s=days.map(d=>D.daily[d]||0),r=days.map(d=>D.dailyRecv[d]||0);
 const H=340,l=44,t=54,b=30,wd=many?14:3,ss=smooth(s,wd),rr=smooth(r,wd),tk=ticks(Math.max(1,...ss,...rr)),mx=tk.at(-1);
 const x=i=>l+(w-l-8)*(days.length<2?0:i/(days.length-1)),y=v=>t+(H-t-b)*(1-v/mx);
 let g=tk.map(v=>L(l,y(v),w,y(v),v?'grid':'rule')+T(l-10,y(v)+4,C(v),'end','n')).join('');
 const ps=curve(ss.map((v,i)=>[x(i),y(v)])),pr=curve(rr.map((v,i)=>[x(i),y(v)]));
 g+=`<path d="${ps}L${x(days.length-1)} ${y(0)}L${x(0)} ${y(0)}Z" fill="var(--s1)" opacity=".14" class="fd"/><path class="ln" pathLength="1" d="${pr}" fill="none" stroke="var(--s2)" stroke-width="2"/><path class="ln" pathLength="1" d="${ps}" fill="none" stroke="var(--s1)" stroke-width="3"/>`;
 let tags='';g+='<g class="fd">';const ends=[-1e9,-1e9,-1e9];(w<560?[...D.surges].sort((a,b)=>b.n-a.n).slice(0,1):D.surges).forEach(e=>{const i=days.indexOf(e.day),px=x(i),right=px>w-140,x0=right?px-140:px;let row=ends.findIndex(v=>v<x0);if(row<0)row=2;ends[row]=x0+140;const ty=12+row*17;
  g+=L(px,ty+6,px,y(ss[i])-7,'faint')+`<circle cx="${px}" cy="${y(ss[i])}" r="5" fill="var(--s1)" stroke="var(--page)" stroke-width="2"/>`;tags+=T(px,ty,`${md(e.day)} ${nn(e.n)} 条`,right?'end':'start','st halo')});g+=tags+'</g>';
 days.forEach((d,i)=>{if(many?d.endsWith('-01-01')||!i&&d<`${D.years[0]}-10`:d.endsWith('-01')&&(w>560||+d.slice(5,7)%2))g+=T(x(i),H-6,many?d.slice(0,4):+d.slice(5,7)+'月')});
 const hop=Math.ceil(days.length/500),bw=(w-l)/days.length*hop;days.forEach((d,i)=>i%hop||(g+=`<g ${tip(`${md(d)}\n说 ${nn(s[i])}\n听 ${nn(r[i])}`)}><rect class="hit" x="${x(i)-bw/2}" y="${t}" width="${bw}" height="${H-t-b}"/><line class="x" x1="${x(i)}" x2="${x(i)}" y1="${t}" y2="${H-b}" stroke="var(--faint)"/></g>`));
 return svg(w,H,'每日消息走势',g)}

const calendar=(w,D)=>D.years.map(y=>many?`<h4 class="num">${y}</h4>`+yearGrid(w,D,y):yearGrid(w,D,y)).join('');
function yearGrid(w,D,Y){
 if(w<600){/* 手机：一行一个月 */
  const l=30,c=(w-l)/31,h=Math.max(17,c*1.5),v=Object.values(D.daily).sort((a,b)=>a-b),q=[.2,.4,.6,.8].map(p=>v[Math.floor(v.length*p)]||0);let g='';
  for(let m=0;m<12;m++)g+=T(0,m*(h+4)+h/2+5,m+1,'start','n');
  yearDays(Y).forEach((d,k)=>{const m=+d.slice(5,7)-1,x=l+(+d.slice(8,10)-1)*c,n=D.daily[d]||0;g+=`<rect class="pop" style="--k:2.4ms;--i:${k}" rx="2" x="${x}" y="${m*(h+4)}" width="${c-2}" height="${h}" fill="var(--h${level(n,q)})"${d<D.from||d>D.to?' opacity=".4"':''} ${tip(`${md(d)}\n发出 ${nn(n)} 条`)}/>`});
  return svg(w,12*(h+4),'每日发出消息日历',g)}
 w=Math.max(w,680);const days=yearDays(Y),off=(new Date(Y,0,1).getDay()+6)%7,cols=Math.ceil((off+days.length)/7),l=26,s=(w-l)/cols,c=s-3;
 const v=Object.values(D.daily).sort((a,b)=>a-b),q=[.2,.4,.6,.8].map(p=>v[Math.floor(v.length*p)]||0);let g='';
 days.forEach((d,k)=>{const i=k+off,x=l+Math.floor(i/7)*s,y=22+i%7*s,n=D.daily[d]||0,out=d<D.from||d>D.to;
  if(d.endsWith('-01'))g+=T(x,12,+d.slice(5,7)+'月');
  g+=`<rect class="pop" style="--k:2.4ms;--i:${k}" rx="2" x="${x}" y="${y}" width="${c}" height="${c}" fill="var(--h${level(n,q)})"${out?' opacity=".4"':''} ${tip(`${md(d)}\n${out?'无记录':`发出 ${nn(n)} 条`}`)}/>`});
 ['一','三','五','日'].forEach((t,k)=>g+=T(0,22+k*2*s+c/2+5,t));
 return svg(w,22+7*s,'每日发出消息日历',g)}
/* 手机版昼夜长卷：一根是一周，取中位数 */
function weekSpans(w,D){
 const S=D.spans,H=420,l=44,b=26,y=m=>8+(H-8-b)*m/1440,days=allDays(D),G=Math.max(7,Math.ceil(days.length/(w<600?53:104))),N=Math.ceil(days.length/G),wk=[],mid=a=>a.sort((x,y)=>x-y)[a.length>>1];
 S.days.forEach(([d,a,z])=>{const i=days.indexOf(d);if(i>=0)(wk[Math.floor(i/G)]??=[]).push([a,z])});
 const s=(w-l)/N;let g=[60,420,780,1140].map(m=>L(l,y(m),w,y(m))+T(l-8,y(m)+4,clock(m),'end','n')).join('');
 wk.forEach((v,i)=>{const a=mid(v.map(x=>x[0])),z=mid(v.map(x=>x[1]));g+=`<rect class="gt" style="--i:${i*5}" x="${l+i*s}" y="${y(a)}" width="${s*.6}" height="${Math.max(3,y(z)-y(a))}" rx="${s*.3}" fill="var(--s1)" ${tip(`${md(days[i*G])}起\n${clock(a)} – ${clock(z)}`)}/>`});
 days.forEach((d,i)=>{if(many?d.endsWith('-01-01'):d.endsWith('-01')&&+d.slice(5,7)%2)g+=T(l+i/G*s,H-4,many?d.slice(0,4):+d.slice(5,7)+'月')});
 return svg(w,H,'每周开口与收声的时间',g)}

/* 昼夜长卷：每根竖线是一天，从第一次开口到最后一次收声 */
function spans(w,D){
 if(w<600||many)return weekSpans(w,D);const S=D.spans,days=yearDays(D.year),H=400,l=52,t=8,b=28,x=i=>l+(w-l)*(i+.5)/days.length,y=m=>t+(H-t-b)*m/1440,bw=Math.max(1.2,(w-l)/days.length*.52);
 let g=[60,420,780,1140,1440].map(m=>L(l,y(m),w,y(m))+T(l-10,y(m)+4,m==1440?'次日 5时':clock(m),'end','n')).join('').replace('次日 5时','05:00');
 S.days.forEach(([d,a,z])=>{const i=days.indexOf(d);if(i<0)return;
  g+=`<g ${tip(`${md(d)}\n第一次开口 ${clock(a)}\n最后一次 ${clock(z)}`)}><rect class="hit" x="${x(i)-(w-l)/days.length/2}" y="${t}" width="${(w-l)/days.length}" height="${H-t-b}"/><rect x="${x(i)-bw/2}" y="${y(a)}" width="${bw}" height="${Math.max(2,y(z)-y(a))}" rx="${bw/2}" fill="var(--s1)" class="gt" style="--i:${i}"/></g>`});
 [['first','通常开口'],['last','通常收声']].forEach(([k,n])=>{const s=`${n} ${clock(S[k])}`,py=y(S[k]);
  g+=L(l,py,w,py,'ink',DASH)+`<rect x="${l+6}" y="${py-25}" width="124" height="20" fill="var(--page)"/>`+T(l+12,py-10,s,'start','st')});
 days.forEach((d,i)=>{if(d.endsWith('-01'))g+=T(x(i),H-6,+d.slice(5,7)+'月')});
 return svg(w,H,'每天第一次和最后一次发消息的时间',g)}

function heat(w,D){
 const l=42,s=(w-l)/24,h=Math.min(34,s*1.05),all=Math.max(1,...D.grid.flat());let g='';
 D.grid.forEach((r,d)=>{g+=T(0,d*h+h/2+4,WD[d]);
  r.forEach((v,i)=>g+=`<rect class="pop" style="--k:9ms;--i:${i*2+d*4}" rx="3" x="${l+i*s}" y="${d*h}" width="${s-3}" height="${h-3}" fill="var(--h${level(v/all,[.2,.4,.6,.8])})" ${tip(`${WD[d]} ${i}:00–${i+1}:00\n发出 ${nn(v)} 条`)}/>`)});
 for(let i=0;i<24;i+=w<460?6:3)g+=T(l+i*s,7*h+20,i+'时');
 return svg(w,7*h+26,'一周 168 小时发出消息热力图',g)}

/* 多线图：series=[{name,v,c}]，末端直接标名 */
function lines(w,{series,labels,every=1,fmt=C,H=260,label='',names=true,top=0,opt100=false}){
 const l=46,rgt=names?58:10,t=12,b=28,tk=ticks(Math.max(.0001,top,...series.flatMap(s=>s.v.filter(v=>v!=null)))),mx=opt100?100:tk.at(-1);
 const x=i=>l+(w-l-rgt)*i/(labels.length-1),y=v=>t+(H-t-b)*(1-v/mx);
 let g=tk.map(v=>L(l,y(v),w-rgt,y(v),v?'grid':'rule')+T(l-10,y(v)+4,fmt(v),'end','n')).join(''),ends=[];
 series.forEach(s=>{let run=[];const runs=[run];s.v.forEach((v,i)=>v==null?runs.push(run=[]):run.push([x(i),y(v)]));
  runs.filter(r=>r.length).forEach(r=>g+=r.length>1?`<path class="ln" pathLength="1" d="${curve(r)}" fill="none" stroke="var(--${s.c})" stroke-width="3"/>`:`<circle cx="${r[0][0]}" cy="${r[0][1]}" r="3" fill="var(--${s.c})"/>`);
  const e=runs.flat().at(-1);if(e&&names)ends.push([s.name,...e])});
 ends.sort((a,b)=>a[2]-b[2]);ends.forEach((e,i)=>{if(i&&e[2]-ends[i-1][2]<17)e[2]=ends[i-1][2]+17;g+=T(e[1]+9,e[2]+4,e[0],'start','st')});
 const sw=(w-l-rgt)/(labels.length-1);labels.forEach((n,i)=>{if(i%every==0)g+=T(x(i),H-5,n,'middle');
  g+=`<g ${tip(n+'\n'+series.map(s=>`${s.name} ${s.v[i]==null?'样本不足':fmt(s.v[i])}`).join('\n'))}><rect class="hit" x="${x(i)-sw/2}" y="${t}" width="${sw}" height="${H-t-b}"/><g class="x"><line x1="${x(i)}" x2="${x(i)}" y1="${t}" y2="${H-b}" stroke="var(--faint)"/>${series.map(s=>s.v[i]==null?'':`<circle cx="${x(i)}" cy="${y(s.v[i])}" r="5" fill="var(--${s.c})" stroke="var(--page)" stroke-width="2"/>`).join('')}</g></g>`});
 return svg(w,H,label,g)}

/* 柱状图：每柱标值，适合少量分档 */
function columns(w,{v,labels,tips,H=250,c='s1',fmt=C,label=''}){
 const mx=Math.max(1,...v),s=w/v.length,bw=Math.min(24,s*.5),y=n=>28+(H-60)*(1-n/mx);
 return svg(w,H,label,L(0,y(0),w,y(0),'rule')+v.map((n,i)=>{const cx=s*(i+.5);return`<g ${tip(tips[i])}><rect class="hit" x="${s*i}" y="0" width="${s}" height="${H}"/>${bar(cx-bw/2,y(n),bw,y(0)-y(n),c,i*2)}${T(cx,y(n)-9,fmt(n),'middle','n st')}${T(cx,H-8,labels[i],'middle')}</g>`}).join(''))}

/* 双柱：两组同单位数据 */
function pairs(w,{a,b,labels,tips,H=280,label=''}){
 const l=46,tk=ticks(Math.max(1,...a,...b)),mx=tk.at(-1),s=(w-l)/a.length,bw=Math.min(20,s*.32),y=v=>12+(H-42)*(1-v/mx);
 return svg(w,H,label,tk.map(v=>L(l,y(v),w,y(v),v?'grid':'rule')+T(l-10,y(v)+4,C(v),'end','n')).join('')+a.map((v,i)=>{const cx=l+s*(i+.5);
  return`<g ${tip(tips[i])}><rect class="hit" x="${l+s*i}" y="0" width="${s}" height="${H}"/>${bar(cx-bw-1,y(v),bw,y(0)-y(v),'s1',i*2)}${bar(cx+1,y(b[i]),bw,y(0)-y(b[i]),'s2',i*2+1)}${w>520||i%2==0?T(cx,H-6,labels[i],'middle'):''}</g>`}).join(''))}

/* 蝴蝶图：左我右对方，按各自总数的占比 */
function mirror(w,{a,b,labels}){
 const sa=a.reduce((x,y)=>x+y,0),sb=b.reduce((x,y)=>x+y,0),pa=a.map(v=>v/sa*100),pb=b.map(v=>v/sb*100),mx=Math.max(...pa,...pb),mid=w/2,gap=58,k=(mid-gap-44)/mx,h=46;
 return svg(w,h*a.length+34,'回复用时分布，我与对方对比',T(mid-gap,14,'我','end','st')+T(mid+gap,14,'对方','start','st')+labels.map((n,i)=>{const y=30+i*h,wa=pa[i]*k,wb=pb[i]*k;
  return`<g ${tip(`${n}\n我 ${nn(a[i])} 次，对方 ${nn(b[i])} 次`)}><rect class="hit" x="0" y="${y}" width="${w}" height="${h}"/><rect class="gr" style="--i:${i}" x="${mid-gap-wa}" y="${y+8}" width="${wa}" height="22" rx="3" fill="var(--s1)"/><rect class="gl" style="--i:${i}" x="${mid+gap}" y="${y+8}" width="${wb}" height="22" rx="3" fill="var(--s2)"/>${T(mid,y+24,n,'middle')}${T(mid-gap-wa-8,y+25,Math.round(pa[i])+'%','end','n st')}${T(mid+gap+wb+8,y+25,Math.round(pb[i])+'%','start','n st')}</g>`}).join(''))}

/* 山脊图：每位好友一条全年曲线，共用同一比例 */
function ridges(w,people,ticks){
 const N=ticks.length-1,lab=i=>many?(i%4?'':ticks[i].slice(0,4)):i+1+'月';
 const l=Math.min(130,w*.24),row=46,amp=84,t=amp-8,H=t+people.length*row+30,mx=Math.max(1,...people.flatMap(p=>p.months)),x=i=>l+(w-l-16)*i/N;let g='';
 for(let i=0;i<=N;i++)if(many||w>560||i%2==0)g+=T(x(i),H-4,lab(i),'middle');
 people.forEach((p,k)=>{const y0=t+k*row+row-14,pts=p.months.map((v,i)=>[x(i),y0-v/mx*amp]),c=curve(pts),nm=[...p.name];
  g+=`<path d="${c}L${x(N)} ${y0}L${x(0)} ${y0}Z" fill="var(--page)"/><path d="${c}L${x(N)} ${y0}L${x(0)} ${y0}Z" fill="var(--s1)" opacity=".22" class="fd"/><path class="ln" pathLength="1" style="--i:${k}" d="${c}" fill="none" stroke="var(--s1)" stroke-width="2"/>`+T(0,y0,nm.length>8?nm.slice(0,7).join('')+'…':p.name,'start','st')});
 people.forEach((p,k)=>p.months.forEach((v,i)=>{const y0=t+k*row+row-14,s=(w-l-16)/N;g+=`<g ${tip(`${p.name} · ${many?ticks[i]:i+1+' 月'}\n往来 ${nn(v)} 条`)}><rect class="hit" x="${x(i)-s/2}" y="${y0-row+4}" width="${s}" height="${row}"/><circle class="x" cx="${x(i)}" cy="${y0-v/mx*amp}" r="5" fill="var(--s1)" stroke="var(--page)" stroke-width="2"/></g>`}));
 return svg(w,H,'好友逐月往来消息',g)}

/* 关系罗盘：横轴是常由谁起头，纵轴是谁分享得多，圆面积为消息量。只给出相处的样子，不标占比 */
function compass(w,list){
 const H=Math.min(620,Math.max(400,w*.62)),m=34,pts=list.map(p=>({...p,sx:p.myStart,sy:p.sent/p.total*100}));
 const ex=Math.min(50,Math.max(15,...pts.map(p=>Math.abs(p.sx-50)))*1.18),ey=Math.min(50,Math.max(8,...pts.map(p=>Math.abs(p.sy-50)))*1.25);
 const x=v=>w/2+(v-50)/ex*(w/2-m),y=v=>H/2-(v-50)/ey*(H/2-m),mx=Math.max(...pts.map(p=>p.total)),r=p=>Math.max(6,Math.sqrt(p.total/mx)*Math.min(58,w*.075));
 let g=L(0,H/2,w,H/2,'rule')+L(w/2,0,w/2,H,'rule')+T(2,16,'TA 起头，你来分享')+T(w-2,16,'你起头，你来分享','end')+T(2,H-6,'TA 起头，你来倾听')+T(w-2,H-6,'你起头，你来倾听','end');
 if(w<460)g=L(0,H/2,w,H/2,'rule')+L(w/2,0,w/2,H,'rule')+T(w/2+6,14,'你在分享')+T(w/2+6,H-4,'你在倾听')+T(0,H/2-8,'TA 起头')+T(w,H/2-8,'你起头','end');
 const taken=[];
 pts.forEach((p,i)=>g+=`<circle class="pop" style="--i:${i}" cx="${x(p.sx)}" cy="${y(p.sy)}" r="${r(p)}" fill="var(--s1)" fill-opacity=".72" stroke="var(--page)" stroke-width="2" ${tip(`${p.name}\n往来 ${nn(p.total)} 条`)}/>`);
 const hit=(a,b)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
 pts.slice(0,w<460?6:12).forEach(p=>{const tw=[...p.name].reduce((s,c)=>s+(c.charCodeAt()>255?13:7.5),0),px=x(p.sx),py=y(p.sy),R=r(p);if(tw>150)return;
  const opts=[[px-tw/2,py-R-7],[px+R+6,py+5],[px-R-6-tw,py+5],[px-tw/2,py+R+17]];if(R*2>tw+12)opts.unshift([px-tw/2,py+5]);
  for(const[a,b]of opts){const box=[a,b-13,a+tw,b+4];if(a<0||a+tw>w||b<34||b>H-26||taken.some(t=>hit(t,box)))continue;taken.push(box);g+=`<text x="${a}" y="${b}" class="st" pointer-events="none">${esc(p.name)}</text>`;break}});
 return svg(w,H,'好友关系罗盘',g)}

/* 圈层：每个点是一位真实好友，越靠近圆心聊的天数越多 */
function rings(w,layers){
 const s=Math.min(w,520),c=s/2,rad=[.27,.49,.71,.93].map(k=>k*c);let g='';
 [3,2,1,0].forEach(i=>g+=`<circle class="pop" style="--i:${(3-i)*3}" cx="${c}" cy="${c}" r="${rad[i]}" fill="var(--s1)" fill-opacity=".11"/>`);
 layers.forEach((l,i)=>{const n=Math.min(l.people,70),r=rad[i]-c*.09;g+=`<g class="spin ${i%2?'back':''}">`;for(let k=0;k<n;k++){const a=k/n*2*Math.PI+i*.7-Math.PI/2;g+=`<circle cx="${c+Math.cos(a)*r}" cy="${c+Math.sin(a)*r}" r="${[7,6,5,4][i]*s/520}" fill="var(--s1)" class="pop" style="--i:${k+i*4}"/>`}g+='</g>'});
 return svg(s,s,'好友圈层分布',g+T(c,c+6,'你','middle','st'))}

/* 话题年历：行是话题，列是月份，圆面积是聊到的次数 */
function bubbles(w,{names,months,labels}){
 const l=w<560?46:92,s=(w-l)/12,h=Math.min(58,Math.max(34,s)),mx=Math.max(1,...months.flatMap(m=>names.map(n=>m[n]||0))),R=Math.min(s,h)*.47;let g='';
 names.forEach((n,r)=>{g+=T(0,r*h+h/2+5,n,'start','st');months.forEach((m,i)=>{const v=m[n]||0;g+=`<g ${tip(`${i+1} 月 · ${n}\n${nn(v)} 句`)}><rect class="hit" x="${l+i*s}" y="${r*h}" width="${s}" height="${h}"/><circle class="pop" style="--k:14ms;--i:${i*2+r}" cx="${l+(i+.5)*s}" cy="${r*h+h/2}" r="${v?Math.max(2,Math.sqrt(v/mx)*R):1}" fill="var(--${r?'s2':'s1'})"/></g>`})});
 for(let i=0;i<12;i++)if(w>560||i%2==0)g+=T(l+(i+.5)*s,names.length*h+22,i+1,'middle','n');
 return svg(w,names.length*h+28,'每月聊到各话题的次数',g)}

/* 陪伴表盘：24 个钟点各由谁陪着 */
function dial(w,list){
 const s=Math.min(w,860),c=s/2,r=c*.5,small=s<560,mx=Math.max(...list.map(x=>x?x.n:0),1);let g=`<circle cx="${c}" cy="${c}" r="${r}" fill="none" stroke="var(--rule)"/>`;
 list.forEach((x,h)=>{const a=h/24*360-90,A=a*Math.PI/180,flip=a>90&&a<270,nm=x?[...x.name].slice(0,small?4:7).join(''):'';
  g+=T(c+Math.cos(A)*r*.8,c+Math.sin(A)*r*.8+5,h,'middle','n');if(!x)return;const len=c*.09+Math.sqrt(x.n/mx)*c*.13;
  g+=`<g ${tip(`${h}:00–${h+1}:00\n${x.name}，${nn(x.n)} 条`)}><g transform="rotate(${a} ${c} ${c})"><rect class="gl" style="--i:${h/2}" x="${c+r}" y="${c-3.5}" width="${len}" height="7" rx="3" fill="var(--s1)"/><rect class="hit" x="${c+r}" y="${c-12}" width="${c-r}" height="24"/><g class="fd"><text ${flip?`transform="rotate(180 ${c+r+len+10} ${c})"`:''} x="${c+r+len+10}" y="${c+5}" text-anchor="${flip?'end':'start'}" class="st" style="font-size:${small?11:14}px">${esc(nm)}</text></g></g></g>`});
 return svg(s,s,'一天二十四小时各由谁陪伴',g)}

/* 年度赛跑：好友累计往来逐月竞速。返回播放函数 */
function race(el,people,ticks){
 const list=people.slice(0,8),n=list.length,acc=list.map(p=>{let s=0;return[0,...p.months.map(v=>s+=v)]}),last=Math.max(1,...list.map(p=>p.months.findLastIndex(v=>v)+1));
 el.style.setProperty('--rows',n);el.innerHTML='<div class="mon"></div>'+list.map(p=>`<div class="r"><span class="nm">${esc(p.name)}</span><div class="b"><i></i><span class="num"></span></div></div>`).join('');
 const rows=[...el.querySelectorAll('.r')],mon=el.querySelector('.mon'),ys=rows.map((_,i)=>i);let raf=0;
 const draw=(t,snap)=>{const k=Math.min(last-1e-6,t),i=Math.floor(k),f=k-i,v=acc.map(a=>a[i]+(a[i+1]-a[i])*f),mx=Math.max(1,...v),rank=v.map((_,j)=>j).sort((a,b)=>v[b]-v[a]);
  mon.textContent=many?ticks[i].slice(0,4):i+1;rank.forEach((j,pos)=>{ys[j]+=(pos-ys[j])*(snap?1:.12);const r=rows[j],b=r.querySelector('i');r.style.transform=`translateY(${ys[j]*54}px)`;r.classList.toggle('one',!pos);b.style.width=`calc((100% - 74px)*${v[j]/mx})`;r.querySelector('.num').textContent=nn(Math.round(v[j]))})};
 draw(last,true);
 return()=>{cancelAnimationFrame(raf);const t0=performance.now(),D=Math.min(14e3,last*900);ys.forEach((_,i)=>ys[i]=i);const step=now=>{const t=(now-t0)/D;draw(Math.min(1,Math.max(0,t))*last,t>1.15);if(t<1.16)raf=requestAnimationFrame(step)};raf=requestAnimationFrame(step)}}

/* 勋章：十二瓣花形，纹样由序号决定 */
const medal=i=>{const p=8+i%5*2,a=[];for(let k=0;k<p;k++)a.push(`<ellipse cx="42" cy="17" rx="${120/p}" ry="15" transform="rotate(${360/p*k} 42 42)"/>`);return`<svg class="medal" viewBox="0 0 84 84" aria-hidden="true"><g fill="var(--s1)">${a.join('')}<circle cx="42" cy="42" r="24"/></g><circle cx="42" cy="42" r="${13+i%3*3}" fill="none" stroke="var(--page)" stroke-width="2"/><circle cx="42" cy="42" r="${5+i%4}" fill="var(--page)"/></svg>`};
const spectrum=items=>`<div class="spec">${items.map(a=>`<div class="ax"><div class="poles"><span class="${a.v<(a.mid||50)?'on':''}">${a.l}</span><span class="${a.v>=(a.mid||50)?'on':''}">${a.r}</span></div><div class="line" ${tip(a.t)}><i style="--v:${a.v}%"></i></div></div>`).join('')}</div>`;
const ranks=(items,cls='')=>{const mx=Math.max(1,...items.map(i=>i.parts.reduce((s,p)=>s+p[0],0)));
 return`<div class="${cls}">${items.map((i,k)=>`<div class="row" ${tip(i.tip)} tabindex="0"><span class="nm">${esc(i.name)}</span><span class="trk" style="--i:${k}">${i.parts.map(([v,c])=>`<i style="width:${v/mx*100}%;background:var(--${c})"></i>`).join('')}</span><span class="num">${i.val}</span></div>`).join('')}</div>`};
const figure=(k,v,s='',zh)=>`<div class="fig"><div class="k">${k}</div><div class="v ${zh?'zh':'num'}">${v}</div><div class="s">${esc(s)}</div></div>`;
const legend=(a='我说',b='我听')=>`<div class="leg"><span><i style="background:var(--s1)"></i>${a}</span><span><i style="background:var(--s2)"></i>${b}</span></div>`;
const seg=(id,opts,cur)=>`<div class="seg" data-seg="${id}" role="group">${opts.map(([v,l])=>`<button type="button" data-val="${v}" aria-pressed="${v==cur}">${l}</button>`).join('')}</div>`;

/* 挂载：首绘 + 宽度变化时重绘 */
const draws=new Map(),ro=new ResizeObserver(es=>es.forEach(e=>paint(e.target)));
function paint(el,force){const w=Math.floor(el.getBoundingClientRect().width);if(w&&(force||w!=el._w)){el._w=w;el.innerHTML=draws.get(el)(w)}}
function mount(id,draw){const el=document.getElementById(id);if(!el)return;draws.set(el,draw);paint(el,true);ro.observe(el)}
return{setup,allDays,fold,WD,esc,nn,C,pct,md,dur,clock,tip,yearDays,disc,wave,calendar,spans,heat,lines,columns,pairs,mirror,ridges,compass,rings,dial,bubbles,race,medal,spectrum,ranks,figure,legend,seg,mount}})();
