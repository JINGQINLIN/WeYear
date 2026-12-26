/* 画报与视频共用的画面。每一页都是 draw(p)：
   p.t 是这一页已经过去的秒数，海报取无穷大（全部到位），视频逐帧推进。
   宽固定 1080，高 1440（海报 3:4）或 1920（视频 9:16），版面按 p.top / p.end 伸缩。 */
const Posters=(()=>{
const W=1080,M=76,SE='"Noto Serif SC","Source Han Serif SC","Songti SC","Noto Serif CJK SC","STZhongsong","SimSun",serif',DI='Bahnschrift,"DIN Alternate","Roboto Condensed","Barlow Condensed","Noto Sans SC",sans-serif',SA='"Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif';
const C={wine:'#430a1d',fire:'#b81d2e',coral:'#f0603f',cream:'#fdf0f1',ivory:'#faf4f3',rose:'#eab5aa',ink:'#2a0812',deep:'#8f1022'};
const nn=x=>Number(x).toLocaleString('zh-CN'),dm=s=>[+s.slice(5,7),s.slice(8,10)],big=x=>x>=1e5?(x/1e4).toFixed(0)+' 万':x>=1e4?(x/1e4).toFixed(1)+' 万':nn(x);
const clock=m=>{m=(Math.round(m)+300)%1440;return String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0')};
const ease=u=>1-(1-Math.min(1,Math.max(0,u)))**4,hexA=(h,a)=>h+Math.round(a*255).toString(16).padStart(2,'0');

/* 品牌标识：十二道声纹围成一年，左下最长的一道是对话气泡的尾巴。与程序图标同形 */
const RAYS=[.52,.36,.6,.44,.56,.38,.5,1,.42,.58,.4,.62];
function mark(g,x,y,r,a,b){g.save();g.translate(x,y);g.lineCap='round';g.lineWidth=r*.17;RAYS.forEach((k,i)=>{const t=i/12*Math.PI*2-Math.PI/2,c=Math.cos(t),s=Math.sin(t);g.strokeStyle=a;g.beginPath();g.moveTo(c*r*.56,s*r*.56);g.lineTo(c*r*(.56+.36*k),s*r*(.56+.36*k));g.stroke();g.strokeStyle=b;g.beginPath();g.moveTo(c*r*.3,s*r*.3);g.lineTo(c*r*.31,s*r*.31);g.stroke()});g.restore()}

class Pen{
 constructor(g,H,page,t){Object.assign(this,{g,W,H,t,fg:page.fg,bg:page.bg,q:0,top:H>1500?200:110,end:H-(H>1500?230:150)})}
 /* 第 d 秒开始、持续 s 秒的缓动进度；不给 d 时按书写顺序依次出现 */
 k(d,s=.9){if(d==null)d=.12+(this.q++)*.075;return ease((this.t-d)/s)}
 text(s,x,y,size,{f=SE,w=900,c=this.fg,a='left',o=1,max=W-M*2,d,n}={}){const g=this.g,k=this.k(d);if(k<=0)return size;g.save();g.fillStyle=c;g.globalAlpha=o*k;g.textAlign=a;g.textBaseline='alphabetic';g.font=`${w} ${size}px ${f}`;
  const tw=g.measureText(s).width;if(tw>max){size=Math.floor(size*max/tw);g.font=`${w} ${size}px ${f}`}
  if(n!=null&&k<1)s=s.replace(nn(n),nn(Math.round(n*k)));g.fillText(s,x,y+(1-k)*size*.45);g.restore();return size}
 /* 撑满宽度的大字，返回墨迹高度 */
 fill(s,x,y,width,{f=SE,w=900,c=this.fg,maxH=1e9,d,n}={}){const g=this.g,k=this.k(d);g.save();g.font=`${w} 100px ${f}`;const b=g.measureText(s),size=Math.min(100*width/(b.actualBoundingBoxRight+b.actualBoundingBoxLeft),100*maxH/(b.actualBoundingBoxAscent+b.actualBoundingBoxDescent));g.font=`${w} ${size}px ${f}`;const m=g.measureText(s);
  g.fillStyle=c;g.globalAlpha=k;g.textBaseline='alphabetic';if(n!=null&&k<1)s=s.replace(nn(n),nn(Math.round(n*k)));g.fillText(s,x+m.actualBoundingBoxLeft,y+m.actualBoundingBoxAscent+(1-k)*90);g.restore();return m.actualBoundingBoxAscent+m.actualBoundingBoxDescent}
 rect(x,y,w,h,c,o=1){const g=this.g;g.save();g.globalAlpha=o;g.fillStyle=c;g.fillRect(x,y,w,h);g.restore()}
 pill(x,y,w,h,c,o=1){if(w<=0||h<=0)return;const g=this.g;g.save();g.globalAlpha=o;g.fillStyle=c;g.beginPath();g.roundRect(x,y,w,h,Math.min(w,h)/2);g.fill();g.restore()}
 dot(x,y,r,c,o=1){if(r<=0)return;const g=this.g;g.save();g.globalAlpha=o;g.fillStyle=c;g.beginPath();g.arc(x,y,r,0,7);g.fill();g.restore()}
 title(s,c){this.text(s,M,this.top+48,52,{c})}
 /* 底部的一排数字：[[值, 名称], …] */
 stats(l,{c,y=this.end}={}){const w=(W-M*2)/l.length;l.forEach(([v,n],i)=>{this.text(v,M+i*w,y-46,54,{f:DI,w:700,c,max:w-18});this.text(n,M+i*w,y,25,{f:SA,w:500,o:.72,c,max:w-18})})}
 brand(year){const g=this.g,y=this.H-(this.H>1500?120:62),k=this.k(.1,.8),c=this.foot||this.fg;g.save();g.globalAlpha=k;mark(g,M+22,y-10,24,c,hexA(c,.6));g.restore();this.text('WeYear',M+60,y,30,{f:DI,w:700,d:.1,c});this.text(String(year),W-M,y-1,22,{c,f:SA,w:500,a:'right',o:.66,d:.1})}
}

/* 名字的写法与遮挡，和 names.py 一致：name 原名 / initial 首字母，后缀 -last 遮末位 / -first 只留首位；hidden 全部隐藏 */
const cover=(s,how)=>{const c=[...s],n=c.length;return how=='last'?c.slice(0,Math.max(1,n-1)).join('')+'*':how=='first'?c[0]+'*'.repeat(Math.max(1,n-1)):s};
const rename=(D,mode)=>{const[style,how]=mode.split('-');return s=>{if(mode=='hidden')return'***';if(mode==D.names)return s;const w=D.names=='name'?D.short[s]?.[style=='initial'?1:0]:s;return!w||w=='***'?'***':cover(w,how)}};
function pages(D,mode){
 const P=D.people,anon=mode!='name';
 const nm=rename(D,mode),hide=new Set(D.nameWords),ok=w=>!anon||!hide.has(w)&&!P.some(p=>p.name.includes(w)||w.includes(p.name));
 const out=[],many=D.years.length>1,Y=many?'这些年':'这一年',title=D.title,has=k=>D.modules.includes(k),sum=a=>a.reduce((x,y)=>x+y,0),add=(id,bg,fg,draw)=>out.push({id,bg,fg,draw}),days=Kit.fold(D);

 /* 名字全部隐藏时，只剩名字的卡片没有意义，直接略过 */
 const who=mode!='hidden',when=s=>`${+s.slice(5,7)} 月 ${+s.slice(8,10)} 日`,last=s=>s>=3600?`${(s/3600).toFixed(1)} 小时`:s>=60?`${Math.round(s/60)} 分钟`:`${Math.round(s)} 秒`;
 /* 一列条目：左边大字，右边数值，下面一条细线表示多少。l 为 [文字, 数值, 0–1, 小字] */
 const list=(p,l,{y0=p.top+100,c=C.fire,size=84,bar=C.rose,right=300,end=p.end}={})=>{const st=(end-y0)/l.length;l.forEach(([a,v,k,sub],i)=>{const y=y0+i*st,z=Math.min(size,st*.46);p.text(a,M,y+st*.55,z,{max:W-M*2-right,c:i?p.fg:c,d:.15+i*.08});if(v)p.text(v,W-M,y+st*.55,Math.min(60,st*.36),{f:DI,w:700,a:'right',d:.2+i*.08,max:right-20});if(sub)p.text(sub,W-M,y+st*.55-Math.min(60,st*.36)-10,25,{f:SA,w:500,a:'right',o:.7,d:.2+i*.08});if(k!=null){p.pill(M,y+st*.74,W-M*2,10,bar,.35);p.pill(M,y+st*.74,(W-M*2)*Math.max(.02,k)*p.k(.3+i*.09,1.1),10,i?bar:c)}})};

 add('封面',C.wine,C.cream,p=>{const S=p.H>1500?1240:1120,g=p.g;if(!p.bare){g.save();g.translate(W-S+230,p.H>1500?-20:-250);Kit.disc(g.canvas,D,{size:S,labels:false,progress:ease(p.t/2.2),time:p.t<1e3?p.t:0});g.restore()}
  const y=p.end-560;p.text(`${title} 年，我说了`,M,y,54);const h=p.fill(nn(D.sent),M-4,y+44,W-M*2,{f:DI,w:700,maxH:220,n:D.sent});p.text('句话',M,y+44+h+88,54);
  p.stats([[big(D.chars),'写下的字'],[`${D.activeDays} 天`,'开过口'],[`${D.talked} 位`,'聊过的好友'],[D.callSecs>=3600?`${Math.round(D.callSecs/3600)} 小时`:`${Math.round(D.callSecs/60)} 分`,'通话']])});

 if(D.portrait)add('画像',C.coral,C.wine,p=>{const a=D.portrait.axes,h=p.H>1500?1:.86;p.text(`我是${D.portrait.night?'夜色':'白昼'}里的`,M,p.top+66*h,66*h,{c:C.cream});p.fill(D.portrait.open?'点火者':'守候者',M-6,p.top+110*h,W-M*2,{});
  const l=[['回应','发起',a.open,50,1],['白昼','夜晚',a.night,43],['广泛','专注',a.focus,50],['倾听','表达',a.speak,50,1],['从容','秒回',a.fast,50],['文字','影音',a.media,50]],y0=p.top+(p.H>1500?560:470),st=(p.end-y0)/5;
  l.forEach(([x,z,v,mid,quiet],i)=>{const y=y0+i*st,k=p.k(.7+i*.09,1.1),L=M+130,R=W-M-130;p.text(x,M,y+12,36,{w:v<mid?900:500,o:v<mid?1:.6,d:.5+i*.09});p.text(z,W-M,y+12,36,{a:'right',w:v>=mid?900:500,o:v>=mid?1:.6,d:.5+i*.09});p.rect(L,y-1.5,R-L,3,C.wine,.3);p.dot(L+(R-L)*(.5+(v/100-.5)*k),y,17,C.wine,Math.min(1,k*3));if(!quiet)p.text(String(v),L+(R-L)*(.5+(v/100-.5)*k),y-32,30,{f:DI,w:700,a:'center',d:.8+i*.09})})});

 if(D.mbti)add('MBTI',C.fire,C.cream,p=>{const m=D.mbti,nmz={E:'外放',I:'内敛',N:'脑洞',S:'务实',F:'感受',T:'道理',J:'计划',P:'随性'},y0=p.top+150,st=(p.end-y0+20)/4;p.title('我的聊天 MBTI');p.text(m.name,W-M,p.top+48,52,{a:'right'});
  m.axes.forEach(([a,b,v],i)=>{const on=v>=50?a:b,off=v>=50?b:a,pc=v>=50?v:100-v,y=y0+i*st,s=st*.98,x=M+330;p.text(on,M-6,y+st*.8,s,{f:DI,w:700,d:.2+i*.16,max:300});p.text(nmz[on],x,y+st*.42,58,{d:.4+i*.16});p.text(`${off} ${nmz[off]}`,W-M,y+st*.42,32,{f:SA,w:500,a:'right',o:.6,d:.4+i*.16});const k=p.k(.5+i*.16,1.2);p.pill(x,y+st*.58,W-M-x,16,C.cream,.22);p.pill(x,y+st*.58,(W-M-x)*pc/100*k,16,C.cream);p.text(`${pc}%`,x,y+st*.58+62,38,{f:DI,w:700,d:.6+i*.16})})});

 if(D.busiest)add('巅峰',C.ivory,C.ink,p=>{const[m,d]=dm(D.busiest.day),mx=D.busiest.n,avg=Math.round(D.sent/D.activeDays);p.title(many?`说得最多的一天，${D.busiest.day.slice(0,4)} 年`:'说得最多的一天');const h=p.fill(`${m}.${d}`,M-6,p.top+96,W-M*2,{f:DI,w:700,c:C.fire,maxH:360}),y=p.top+96+h;
  [[`${nn(mx)} 句`,'那一天'],[`${nn(avg)} 句`,'平常的一天'],[`${D.streak} 天`,'最长连续开口']].forEach(([v,n],i)=>{const x=M+i*(W-M*2)/3;p.text(v,x,y+112,58,{f:DI,w:700});p.text(n,x,y+156,26,{f:SA,w:500,o:.7})});
  const base=p.end-34,H0=base-y-250,bw=(W-M*2)/days.length;const top=Math.max(...days.map(x=>x.said));days.forEach((x,i)=>{const k=ease((p.t-.5-i/days.length*1.1)/.8),v=x.said/top*H0*k,hot=x.day<=D.busiest.day&&D.busiest.day<=x.last;p.rect(M+i*bw,base-v,hot?Math.max(4,bw):bw*.66,v,hot?C.fire:C.rose);if(many?x.day.slice(0,4)!=days[i-1]?.day.slice(0,4):x.day.endsWith('-01'))p.text(many?x.day.slice(0,4):String(+x.day.slice(5,7)),M+i*bw,base+32,22,{f:DI,w:600,o:.6,d:.3})})});

 const mc=D.monthCompany.map((x,i)=>x&&[D.slots[i],x]).filter(Boolean);
 if(who&&mc.length>=2)add('主角',C.rose,C.wine,p=>{const l=mc.slice(-12),n=l.length>6?3:2,rows=Math.ceil(l.length/n),y0=p.top+110,st=(p.end-y0)/rows,cw=(W-M*2)/n,mx=Math.max(...l.map(x=>x[1].n));p.title(many?'每一年的主角':'每个月的主角');l.forEach(([m,x],i)=>{const X=M+(i%n)*cw,y=y0+Math.floor(i/n)*st;p.text(String(m),X,y+58,54,{f:DI,w:700,c:C.fire});p.text(nm(x.name),X,y+st*.5+26,60,{max:cw-34});p.pill(X,y+st*.5+58,(cw-34)*x.n/mx*p.k(.4+i*.05,1),8,C.wine);p.text(`${nn(x.n)} 条`,X,y+st*.5+108,28,{f:DI,w:600,o:.7})})});

 if(who&&D.holidays.length>=3)add('节日',C.fire,C.cream,p=>{const l=D.holidays.slice(0,9),y0=p.top+100,st=(p.end-y0)/l.length;p.title('过节的时候，我在和谁聊');l.forEach((x,i)=>{const y=y0+i*st,z=Math.min(72,st*.5);p.text(x.festival,M,y+st*.62,z*.62,{c:'#ffc3b4'});p.text(nm(x.name),M+250,y+st*.64,z,{max:470});p.text(`${nn(x.n)} 句`,W-M,y+st*.62,38,{f:DI,w:600,a:'right',o:.85});if(i)p.rect(M,y,W-M*2,2,C.cream,.2)})});

 if(D.moments.length>=3)add('大事记',C.ivory,C.ink,p=>{const T={first:e=>['第一句话',`${e.at.slice(11)}，给${nm(e.name)}`],busiest:e=>['话最多',`${nn(e.n)} 句`],widest:e=>['见字如面',`一天联系了 ${e.n} 位好友`],latest:e=>['最晚的夜',`${e.at.slice(11)}，还在和${nm(e.name)}说话`],marathon:e=>['停不下来',`和${nm(e.name)}，${last(e.secs)}里 ${nn(e.n)} 条`],call:e=>['最长的电话',`和${nm(e.name)}，${last(e.secs)}`],silent:e=>['沉默',`${e.n} 天没有开口`]},l=D.moments.slice(0,7),y0=p.top+110,st=(p.end-y0)/l.length;p.title('值得记住的日子');p.rect(M+246,y0+30,3,(p.end-y0-st*.45)*p.k(.1,1.6),C.rose);l.forEach((e,i)=>{const y=y0+i*st+st*.4,[a,b]=T[e.type](e),[m,d]=dm(e.at);if(many)p.text(e.at.slice(0,4),M,y-56,26,{f:DI,w:600,o:.6});p.text(`${m}.${d}`,M,y+16,64,{f:DI,w:700,c:C.fire,max:200});p.dot(M+247,y-6,12*p.k(.2+i*.1,.8),C.fire);p.text(a,M+300,y+6,54,{max:W-M*2-300});p.text(b,M+302,y+52,30,{f:SA,w:500,o:.72,max:W-M*2-302})})});

 if(D.spans)add('作息',C.ivory,C.ink,p=>{p.foot=C.cream;const mid=p.H*.52,mx=Math.max(...D.hours,1),ph=D.hours.indexOf(mx),wd=D.weekday.indexOf(Math.max(...D.weekday)),k=p.k(.1,1.5);p.rect(0,mid,W,p.H-mid,C.wine);const g=p.g;g.save();g.beginPath();g.rect(0,0,W,mid);g.clip();p.dot(W-250,mid+230*(1-k),200,C.coral);g.restore();g.save();g.beginPath();g.rect(0,mid,W,p.H-mid);g.clip();p.dot(W-250,mid+230*(1-k),200,C.rose,.22);g.restore();
  p.title('第一句话');p.fill(clock(D.spans.first),M-4,p.top+92,520,{f:DI,w:700,c:C.fire});
  D.hours.forEach((_,i)=>{const h=(i+5)%24,v=D.hours[h]/mx*(p.H>1500?210:165)*ease((p.t-.6-i*.03)/.9),w=(W-M*2)/24;p.pill(M+i*w,mid+60,w*.6,v+8,h==ph?C.coral:C.rose,h==ph?1:.55);if(i%6==1)p.text(String(h),M+i*w+w*.3,mid+42,22,{f:DI,w:600,a:'center',c:C.cream,o:.6,d:.5})});
  const y=p.end-(p.H>1500?300:230);p.text('最后一句',M,y,52,{c:C.cream});const h=p.fill(clock(D.spans.last),M-4,y+34,440,{f:DI,w:700,c:C.cream});
  [[`${ph} 点`,'最想说话'],[Kit.WD[wd],'话最多']].forEach(([v,n],i)=>{const x=W-M-370+i*200;p.text(v,x,y+34+h-44,50,{w:900,c:C.cream,max:190});p.text(n,x,y+34+h,25,{f:SA,w:500,o:.72,c:C.cream})})});

 {const g=D.grid,mx=Math.max(...g.flat()),d0=g.findIndex(r=>r.includes(mx)),h0=g[d0].indexOf(mx);if(has('rhythm')&&mx>=3)add('时刻',C.wine,C.cream,p=>{p.title('我最能聊的时候');p.text(`${Kit.WD[d0]} ${h0} 点`,W-M,p.top+48,52,{a:'right',c:C.coral});const y0=p.top+150,X0=M+90,cw=(W-M-X0)/7,ch=(p.end-y0)/24;for(let d=0;d<7;d++)p.text(Kit.WD[d].slice(-1),X0+(d+.5)*cw,y0-24,30,{a:'center',o:.75,d:.1});for(let i=0;i<24;i++){const h=(i+5)%24;if(i%3==1)p.text(String(h),M,y0+(i+.5)*ch+9,26,{f:DI,w:600,o:.6,d:.1});for(let d=0;d<7;d++){const v=g[d][h]/mx,k=p.k(.2+i*.03+d*.03,.8);p.pill(X0+d*cw+7,y0+i*ch+5,cw-14,ch-10,'#571a2d',k);if(v)p.pill(X0+(d+.5)*cw-(cw-14)*Math.sqrt(v)*k/2,y0+i*ch+5,(cw-14)*Math.sqrt(v)*k,ch-10,v==1?'#fff':v>.55?C.coral:'#c2503a')}}})}

 {const l=[21,22,23,0,1,2,3,4].map(h=>[h,D.hourCompany[h]]).filter(x=>x[1]);if(who&&l.length>=3)add('深夜',C.ink,C.cream,p=>{const y0=p.top+120,st=(p.end-y0)/l.length;p.title('夜深了，还在的人');const g=p.g,k=p.k(0,1.6);p.dot(W-M-60,p.top+24,70*k,C.rose);p.dot(W-M-92,p.top+4,64*k,C.ink);l.forEach(([h,x],i)=>{const y=y0+(i+.62)*st,z=Math.min(92,st*.56);p.text(String(h).padStart(2,'0')+':00',M,y,z*.62,{f:DI,w:600,c:C.coral});p.text(nm(x.name),M+260,y,z,{o:1-i*.07,max:W-M*2-430});p.text(`${nn(x.n)} 条`,W-M,y,34,{f:DI,w:600,a:'right',o:.7})})})}

 if(has('people')&&P[0])add('陪伴',C.rose,C.wine,p=>{const x=P[0],n=nm(x.name),cs=[...n],mx=Math.max(...x.months,1);p.title('聊得最多的人');const lo=p.end-430,hi=p.top+100;
  if(n=='***'){const k=p.k(.2,1.2),y=(hi+lo)/2-30;for(let i=0;i<3;i++)p.dot(W/2+(i-1)*270,y,92*ease((p.t-.25-i*.13)/.9),C.wine)}else if(cs.length<=4)p.fill(n,M-6,hi+(lo-hi-Math.min(lo-hi-60,(W-M*2)/cs.length))/2-10,W-M*2,{maxH:lo-hi-60});else p.fill(n,M-6,hi+20,W-M*2,{maxH:lo-hi-80});
  const bw=(W-M*2)/x.months.length,base=p.end-168;x.months.forEach((v,i)=>{const h=v/mx*190*ease((p.t-.6-i*.06)/.9);p.pill(M+i*bw,base-h-6,bw*.7,h+6,v==mx?C.fire:C.wine,v==mx?1:.8);if(!many||i%4==0)p.text(many?D.ticks[i].slice(0,4):String(i+1),M+i*bw+(many?0:bw*.35),base+34,22,{f:DI,w:600,a:many?'left':'center',o:.65,d:.6})});
  p.stats([[`${x.days} 天`,'有对话'],[`${nn(x.total)} 条`,'往来'],[`${x.streak} 天`,'最长连续'],[`${nn(x.peak)} 条`,'最多的一天']],{y:p.end+8})});

 if(who&&has('people')&&P.length>=3&&P[0].months.length>=2)add('名次',C.ivory,C.ink,p=>{const l=P.slice(0,7),n=l[0].months.length,cum=l.map(x=>{let s=0;return x.months.map(v=>s+=v)}),pos=[...Array(n)].map((_,t)=>{const o=l.map((_,i)=>i).sort((a,b)=>cum[b][t]-cum[a][t]);return l.map((_,i)=>o.indexOf(i))}),y0=p.top+170,st=(p.end-y0-70)/(l.length-1),x=t=>M+20+(W-M*2-320)*t/(n-1),y=r=>y0+r*st,g=p.g,ink=[C.fire,C.coral,'#8c2437','#d98a7c','#b8707a','#6f4a53','#caa9a4'],from=l.map((_,i)=>cum[i].findIndex(v=>v>0));p.title(many?'这些年的名次':'一年里的名次');const k=p.k(.2,2.2);
  g.save();g.beginPath();g.rect(0,0,M+40+(W-M*2-290)*k,p.H);g.clip();for(let i=l.length-1;i>=0;i--){g.strokeStyle=ink[i];g.lineWidth=i?11:18;g.lineCap=g.lineJoin='round';g.beginPath();for(let t=from[i];t<n;t++){if(t==from[i])g.moveTo(x(t),y(pos[t][i]));else{const m=(x(t-1)+x(t))/2;g.bezierCurveTo(m,y(pos[t-1][i]),m,y(pos[t][i]),x(t),y(pos[t][i]))}}g.stroke();if(from[i]>0)p.dot(x(from[i]),y(pos[from[i]][i]),15,ink[i])}g.restore();
  l.forEach((q,i)=>{const r=pos[n-1][i];p.dot(x(n-1),y(r),i?17:23,ink[i],p.k(1.6,.5));p.text(nm(q.name),x(n-1)+42,y(r)+18,i?50:60,{max:W-M-x(n-1)-42,c:i?C.ink:C.fire,d:1.5+r*.06})});const step=Math.max(1,Math.ceil(n/12));for(let t=0;t<n;t+=step)p.text(many?`${D.ticks[t].slice(2,4)}${D.ticks[t].slice(4)}`:String(t+1),x(t),p.end+10,24,{f:DI,w:600,a:'center',o:.6,d:.3})});

 {const h=D.highlights||{},lw=D.lastWord,l=[];if(h.warmest?.trend>0)l.push(['越聊越热',h.warmest.name,`${nn(h.warmest.h1)} → ${nn(h.warmest.h2)} 条`]);if(h.coolest)l.push(['慢慢安静',h.coolest.name,`${nn(h.coolest.h1)} → ${nn(h.coolest.h2)} 条`]);if(h.nightFriend)l.push(['深夜限定',h.nightFriend.name,`${h.nightFriend.night}% 的话在凌晨`]);if(h.fastest)l.push(['最让我秒回',h.fastest.name,last(h.fastest.myReply)]);if(lw?.mine.rate>50)l.push(['舍不得说再见',lw.mine.name,'总想再说一句']);if(lw?.theirs.rate>50)l.push(['陪我到最后',lw.theirs.name,'总会接住我的话']);
 if(who&&l.length>=2)add('相处',C.coral,C.wine,p=>{const y0=p.top+100,st=(p.end-y0)/l.length;p.title('他们各有各的样子');l.forEach(([a,b,c],i)=>{const y=y0+i*st;p.rect(M,y+6,W-M*2,3,C.wine,.25);p.text(a,M,y+st*.36,36,{f:SA,w:700,c:C.cream});p.text(nm(b),M,y+st*.36+Math.min(104,st*.44),Math.min(96,st*.42),{max:W-M*2-380});p.text(c,W-M,y+st*.36+Math.min(104,st*.44),34,{f:SA,w:600,a:'right',o:.8,max:360})})})}

 if(D.circles)add('圈子',C.wine,C.cream,p=>{const c=D.circles,t=c.top.find(x=>x[0]==3)||c.top.at(-1),y1=p.end-400,cy=(p.top+150+y1)/2,R=Math.min(330,(y1-p.top-150)/2),col=['#571a2d','#7d2632','#b8452f',C.coral];p.title(`${t[0]} 个人，占去我 ${t[1]}% 的私聊`);
  c.layers.slice().reverse().forEach((x,i)=>p.dot(W/2,cy,R*[1,.76,.52,.28][i]*p.k(.1+i*.15,1.2),col[i]));c.layers.forEach((x,i)=>{const X=M+i*(W-M*2)/4;p.dot(X+12,y1+66,12,col[3-i]);p.text(['常伴左右','时常联系','偶尔问候','点头之交'][i],X+36,y1+78,32,{f:SA,w:700,max:180});p.text(nn(x.people),X,y1+190,96,{f:DI,w:700,n:x.people,max:200});p.text('人',X,y1+232,26,{f:SA,w:500,o:.7});p.text(`${x.share}%`,X,y1+320,50,{f:DI,w:700,c:C.rose});p.text('的私聊',X,y1+360,26,{f:SA,w:500,o:.7})});for(let i=0;i<Math.min(c.layers[0].people,12);i++){const a=i*2.4;p.dot(W/2+Math.cos(a)*R*.062*Math.sqrt(i)*1.05,cy+Math.sin(a)*R*.062*Math.sqrt(i)*1.05,9*p.k(.8+i*.05,.6),C.cream)}});

 {const a=D.arrivals,l=a?[['初次相遇',a.fresh,x=>when(x.day)],['久别重逢',a.back,x=>`隔了 ${x.days} 天`],['渐渐安静',a.quiet,x=>`停在 ${when(x.day)}`]].filter(x=>x[1].length):[];if(who&&l.length)add('来去',C.ivory,C.ink,p=>{const cnt=l.reduce((n,x)=>n+Math.min(4,x[1].length),0),y0=p.top+100,u=Math.min(130,(p.end-y0-l.length*110)/cnt);let y=y0;p.title('有人来，有人回来');l.forEach(([t,v,f])=>{p.text(t,M,y+64,40,{c:C.fire});p.rect(M,y+86,W-M*2,3,C.rose);y+=96;v.slice(0,4).forEach(x=>{p.text(nm(x.name),M,y+u*.7,Math.min(70,u*.58),{max:560});p.text(f(x),W-M,y+u*.68,34,{f:SA,w:500,a:'right',o:.75,max:340});y+=u});y+=14})})}

 if(D.sessions)add('对话',C.rose,C.wine,p=>{const Q=D.sessions,R=D.replies;p.title(many?'这些年的对话':'这一年的对话');const h=p.fill(nn(Q.count),M-6,p.top+100,W-M*2-150,{f:DI,w:700,maxH:300,n:Q.count});p.text('场',W-M,p.top+100+h,92,{a:'right'});
  if(R){const y0=p.top+100+h+130,st=(p.end-190-y0)/5,a=R.mine,b=R.theirs,sa=sum(a)||1,sb=sum(b)||1,mx=Math.max(...a.map(v=>v/sa),...b.map(v=>v/sb)),hw=(W-M*2-250)/2;p.text('我回得多快',M,y0-24,32,{f:SA,w:700,c:C.fire});p.text('他们回得多快',W-M,y0-24,32,{f:SA,w:700,a:'right'});['1 分钟内','1–5 分钟','5–30 分钟','2 小时内','更久'].forEach((t,i)=>{const y=y0+i*st+10,k=p.k(.3+i*.08,1.1),H=Math.min(62,st*.62),wa=hw*a[i]/sa/mx*k,wb=hw*b[i]/sb/mx*k;p.pill(W/2-125-wa,y,wa,H,C.fire);p.pill(W/2+125,y,wb,H,C.wine);p.text(t,W/2,y+H/2+11,31,{f:SA,w:600,a:'center'})})}
  p.stats([[`${nn(Q.median)} 条`,'通常一场'],[`${nn(Q.densest.n)} 条`,'最密集的一场'],...(R?[[last(R.myMedian),'我通常回复'],[last(R.theirMedian),'对方通常回复']]:[])])});

 if(D.sessions){const l=[];if(D.burst)l.push([nn(D.burst.n),'条',`十分钟，和${nm(D.burst.name)}`]);if(D.unison)l.push([nn(D.unison.total),'次',`异口同声，最多的是和${nm(D.unison.name)}`]);const s=D.sessions.longest;l.push(s.secs>=3600?[(s.secs/3600).toFixed(1),'小时',`和${nm(s.name)}一场聊到底`]:[String(Math.round(s.secs/60)),'分钟',`和${nm(s.name)}一场聊到底`]);
 if(l.length>=2)add('停不下来',C.fire,C.cream,p=>{const y0=p.top+90,st=(p.end-y0)/l.length;p.title('停不下来的时候');l.forEach(([a,b,c],i)=>{const y=y0+i*st,z=Math.min(290,st*.62),w=p.text(a,M-8,y+st*.68,z,{f:DI,w:700,max:W-M*2-190});p.g.save();p.g.font=`700 ${w}px ${DI}`;const tw=p.g.measureText(a).width;p.g.restore();p.text(b,M+tw+16,y+st*.68,72);p.text(c,M,y+st*.68+66,40,{w:700,o:.9})})})}

{const wl=D.words.filter(x=>ok(x[0])).slice(0,15);if(wl.length>=6)add('口头禅',C.ivory,C.ink,p=>{p.title('我常说的词');p.text(`${nn(wl[0][1])} 次`,W-M,p.top+48,52,{f:DI,w:700,a:'right',c:C.fire});const g=p.g,mx=wl[0][1],size=k=>wl.map(([,n])=>(58+150*(n/mx)**.8)*k),flow=k=>{const z=size(k),rows=[];let r=[],w=0;wl.forEach(([t],i)=>{g.font=`900 ${z[i]}px ${SE}`;const tw=g.measureText(t).width;if(r.length&&w+tw>W-M*2){rows.push(r);r=[];w=0}r.push([t,w,z[i],i]);w+=tw+34*k});rows.push(r);return[rows,rows.reduce((h,r)=>h+Math.max(...r.map(x=>x[2]))*1.24,0)]};let k=1.5,f=flow(k);while((f[1]>p.end-p.top-100||f[0].some(r=>r.some(x=>x[2]*x[0].length>W-M*2)))&&k>.3)f=flow(k*=.95);let y=p.top+100+(p.end-p.top-100-f[1])/2;f[0].forEach(r=>{const h=Math.max(...r.map(x=>x[2]));y+=h*1.24;r.forEach(([t,x,z,i])=>p.text(t,M+x,y-h*.24,z,{c:i%4==0?C.fire:i%3==1?'#8c2437':C.ink,d:.1+i*.06,max:1e4}))})})}

 {const l=D.friendWords.map(f=>[f.name,f.words.filter(x=>ok(x[0]))]).filter(x=>x[1].length);if(l.length>=2)add('只对TA说',C.rose,C.wine,p=>{const v=l.slice(0,6),y0=p.top+100,st=(p.end-y0)/v.length;p.title('有些词，只对 TA 说');v.forEach(([n,w],i)=>{const y=y0+i*st;p.rect(M,y+4,W-M*2,3,C.wine,.2);p.text(nm(n),M,y+st*.62,44,{max:300,o:.85});p.text(w[0][0],M+340,y+st*.66,Math.min(100,st*.52),{c:C.fire,max:360});w.slice(1,3).forEach((x,j)=>p.text(x[0],W-M,y+st*(w.length>2?.44+j*.3:.64),36,{a:'right',o:.7,max:230}))})})}

 if(has('words')&&D.textCount>=50)add('语气',C.coral,C.wine,p=>{p.title('我说话的语气');const q=[[nn(D.laugh),'次哈哈哈',D.laugh],[nn(D.questions),'个问号',D.questions],[nn(D.exclaims),'句带感叹号',D.exclaims]],y0=p.top+90;q.forEach(([v,t,n],i)=>{const y=y0+i*158;p.text(v,M-4,y+132,150,{f:DI,w:700,n,max:560,c:i?C.wine:C.cream});p.text(t,W-M,y+126,52,{a:'right'})});
  const ph=D.phrases.slice(0,5),em=D.emojis.slice(0,5),y1=y0+3*158+60,mx=ph[0]?.n||1,h=p.end-150-y1,st=h/Math.max(ph.length,em.length,1);p.rect(M,y1-8,W-M*2,3,C.wine,.3);const half=ph.length&&em.length?(W-M*2-60)/2:W-M*2;
  ph.forEach((x,i)=>{const y=y1+i*st;p.text(x.name,M,y+st*.62,Math.min(46,st*.5),{max:half-130});p.text(nn(x.n),M+half,y+st*.62,40,{f:DI,w:700,a:'right'});p.pill(M,y+st*.76,half*x.n/mx*p.k(.4+i*.08,1),7,C.wine)});em.forEach(([k,n],i)=>{const X=W-M-half,y=y1+i*st;p.text(k,X,y+st*.62,Math.min(46,st*.5),{max:half-130});p.text(nn(n),W-M,y+st*.62,40,{f:DI,w:700,a:'right'});p.pill(X,y+st*.76,half*n/em[0][1]*p.k(.4+i*.08,1),7,C.cream)});
  p.stats([[`${D.avgLen} 字`,'平均每句'],[`${nn(D.maxLen)} 字`,'最长的一句'],[big(D.textCount),'条文字']])});

 if(D.topics)add('话题',C.wine,C.cream,p=>{const l=D.topics.rank.slice(0,6),mx=l[0][2];p.title(`${Y}，我最爱聊`);p.text(`${l[0][2]}%`,W-M,p.top+48,56,{f:DI,w:700,a:'right',c:C.coral});const h=p.fill(l[0][0],M-8,p.top+100,W-M*2,{maxH:p.H>1500?480:370,c:C.coral,d:.2}),y0=p.top+100+h+50,r=l.slice(1),st=(p.end-y0)/Math.max(r.length,1);r.forEach(([n,,v],i)=>{const y=y0+i*st;p.text(n,M,y+st*.62,Math.min(86,st*.58),{d:.4+i*.1});p.pill(M+240,y+st*.46,(W-M*2-400)*v/mx*p.k(.5+i*.1,1.2),16,C.rose,.8);p.text(`${v}%`,W-M,y+st*.6,46,{f:DI,w:700,a:'right',d:.5+i*.1})})});

 {const f=D.topics?.friends||[];if(who&&f.length>=3)add('和谁聊什么',C.ivory,C.ink,p=>{const l=f.slice(0,7),y0=p.top+100,st=(p.end-y0)/l.length;p.title('和谁，聊什么');l.forEach((x,i)=>{const y=y0+i*st;p.rect(M,y+4,W-M*2,3,C.rose,.7);p.text(nm(x.name),M,y+st*.66,Math.min(66,st*.42),{max:420});p.text(x.topic,M+470,y+st*.68,Math.min(92,st*.56),{c:C.fire});p.text(`${x.share}%`,W-M,y+st*.66,52,{f:DI,w:700,a:'right'})})})}

 if(D.topics&&D.topics.months.filter(m=>sum(Object.values(m))).length>=4)add('话题四季',C.fire,C.cream,p=>{const l=D.topics.rank.slice(0,7).map(x=>x[0]),ms=D.topics.months,mx=Math.max(...l.flatMap(n=>ms.map(m=>m[n]||0)),1),y0=p.top+130,X0=M+130,cw=(W-M-X0)/12,st=(p.end-60-y0)/l.length,R=Math.min(cw*.62,st*.46);p.title('话题跟着季节走');l.forEach((n,i)=>{const y=y0+(i+.5)*st,pk=Math.max(...ms.map(m=>m[n]||0));p.text(n,M,y+16,46);ms.forEach((m,j)=>{const v=m[n]||0;if(v)p.dot(X0+(j+.5)*cw,y,Math.max(4,R*Math.sqrt(v/mx))*p.k(.2+i*.05+j*.05,.9),v==pk?C.cream:'#f08a78',v==pk?1:.75)})});for(let j=0;j<12;j++)p.text(String(j+1),X0+(j+.5)*cw,p.end,28,{f:DI,w:600,a:'center',o:.75,d:.2})});

 if(D.moods)add('心情',C.coral,C.wine,p=>{const m=D.moods,pts=m.months.map((v,i)=>v==null?null:[i,v]).filter(Boolean);p.title('我的情绪底色');const h=p.fill(`${m.bright}%`,M-8,p.top+100,W-M*2,{f:DI,w:700,maxH:p.H>1500?460:350,n:m.bright});p.text('是明亮的',W-M,p.top+48,52,{a:'right',c:C.cream});
  const y1=p.top+100+h+120,y2=p.end-250,x=i=>M+(W-M*2)*i/11,lo=Math.min(...pts.map(q=>q[1])),hi=Math.max(...pts.map(q=>q[1])),y=v=>y2-(v-lo)/Math.max(1,hi-lo)*(y2-y1),g=p.g;
  if(pts.length>2){const kk=p.k(.7,1.8);g.save();g.beginPath();g.rect(0,0,M+(W-M*2)*kk+14,p.H);g.clip();g.strokeStyle=C.wine;g.lineWidth=7;g.lineJoin=g.lineCap='round';g.beginPath();pts.forEach(([i,v],j)=>{if(!j)return g.moveTo(x(i),y(v));const[a,b]=pts[j-1],cx=(x(a)+x(i))/2;g.bezierCurveTo(cx,y(b),cx,y(v),x(i),y(v))});g.stroke();pts.forEach(([i,v])=>{if(v==hi||v==lo)p.dot(x(i),y(v),15,v==hi?C.cream:C.wine)});g.restore();const qh=pts.find(z=>z[1]==hi),ql=pts.find(z=>z[1]==lo),R=ql[0]>8;p.text(`${hi}%`,x(qh[0]),y(hi)-34,34,{f:DI,w:700,a:qh[0]?qh[0]>10?'right':'center':'left',c:C.cream,d:1.6});if(lo<hi)p.text(`${lo}%`,x(ql[0])+(R?-70:70),y(lo)+12,34,{f:DI,w:700,a:R?'right':'left',d:1.6});for(let i=0;i<12;i++)p.text(String(i+1),x(i),y2+58,24,{f:DI,w:600,a:'center',o:.65,d:.6})}
  p.stats(m.rank.slice(0,4).map(r=>[`${Math.round(r[2])}%`,r[0]]))});

 {const f=D.moods?.friends||[];if(who&&f.length>=3)add('最开心',C.rose,C.wine,p=>{p.title('和谁讲话，最开心');p.text(`100 句里 ${Math.round(f[0].joy)} 句在笑`,W-M,p.top+46,34,{f:SA,w:700,a:'right',c:C.fire});const h=p.fill(nm(f[0].name),M-8,p.top+110,W-M*2,{maxH:340,c:C.fire}),l=f.slice(1,7),y0=p.top+110+h+60,st=(p.end-y0)/l.length;l.forEach((x,i)=>{const y=y0+i*st;p.text(nm(x.name),M,y+st*.56,Math.min(72,st*.46),{max:W-M*2-200});p.text(`${Math.round(x.joy)}%`,W-M,y+st*.56,50,{f:DI,w:700,a:'right'});p.pill(M,y+st*.74,W-M*2,9,C.wine,.16);p.pill(M,y+st*.74,(W-M*2)*x.joy/f[0].joy*p.k(.4+i*.08,1.1),9,C.wine)})})}

 if(D.hanzi&&ok(D.hanzi.char))add('年度汉字',C.fire,C.cream,p=>{const z=D.hanzi,k=p.k(0,1.6);p.g.save();p.g.translate(W/2,p.H/2);p.g.scale(1.25-.25*k,1.25-.25*k);p.text(z.char,0,p.H*.27,1180,{a:'center',max:1e4,c:C.deep,d:0});p.g.restore();p.title(many?'最像我的汉字':'我的年度汉字');p.text(z.char,M-14,p.end-190,400,{max:1e4});p.text(`${nn(z.n)} 次`,W-M,p.end-196,110,{f:DI,w:700,a:'right',n:z.n});
  z.next.filter(ok).slice(0,5).forEach((c,i)=>p.text(c,M+i*150,p.end-10,82,{o:.9-i*.12}))});

 const mw=D.monthWords.map((l,i)=>[D.slots[i],(l.find(x=>ok(x[0]))||[])[0]]).filter(x=>x[1]);
 if(mw.length>=(many?2:4))add('月度词',C.wine,C.cream,p=>{const one=mw.length<=6,rows=one?mw.length:Math.ceil(mw.length/2),y0=p.top+90,st=(p.end-y0)/rows,ct=m=>sum(D.months[D.slots.indexOf(m)]),pad=many?120:66,mx=Math.max(...mw.map(x=>ct(x[0])));p.title(many?'每一年，留下一个词':'每个月，留下一个词');mw.forEach(([m,w],i)=>{const x=i>=rows?W/2+16:M,y=y0+(i%rows)*st,cw=one?W-M*2:W/2-M-30;p.text(String(m),x,y+st*.6,38,{f:DI,w:600,c:C.coral});p.text(w,x+pad,y+st*.62,Math.min(90,Math.min(st,200)*.5),{max:cw-pad});p.pill(x+pad,y+st*.78,(cw-pad)*ct(m)/mx*p.k(.5+i*.05,1),7,C.rose,.6)})});

 if(has('people')&&P.length>=3)add('前五',C.ivory,C.ink,p=>{const l=P.slice(0,5),y0=p.top+100,st=(p.end-y0)/l.length;p.title('谢谢你们');l.forEach((x,i)=>{const y=y0+i*st;p.text(nm(x.name),M,y+st*.56,Math.min(104,st*.5),{max:W-M*2-260,c:i?C.ink:C.fire});p.text(nn(x.total),W-M,y+st*.56,64,{f:DI,w:700,a:'right',n:x.total});const w=(W-M*2)*x.total/l[0].total*p.k(.4+i*.12,1.2),s=x.sent/x.total;p.pill(M,y+st*.72,w,18,C.rose);p.pill(M,y+st*.72,w*s,18,C.fire)})});

 if(D.badges.length>=2)add('勋章',C.ivory,C.ink,p=>{const l=D.badges.slice(0,6),y0=p.top+90,st=(p.end-y0)/l.length;p.title(many?'这些年的我':'今年的我');p.text(`${D.badges.length} 枚勋章`,W-M,p.top+48,52,{a:'right',c:C.fire});
  l.forEach((b,i)=>{const y=y0+i*st,k=p.k(.25+i*.12,1.1),r=st*.3,cx=M+r,cy=y+st*.5,g=p.g,n=8+i%5*2;g.save();g.translate(cx,cy);g.rotate((1-k)*-2);g.scale(k,k);for(let j=0;j<n;j++){g.save();g.rotate(j/n*Math.PI*2);g.fillStyle=C.fire;g.beginPath();g.ellipse(0,-r*.68,r*2.6/n,r*.36,0,0,7);g.fill();g.restore()}g.restore();p.dot(cx,cy,r*.62*k,C.fire);p.dot(cx,cy,r*.2*k,C.ivory);
   p.text(b.title,M+r*2+44,y+st*.5,Math.min(76,st*.38),{});p.text(b.line.replace('{name}',b.name?nm(b.name):''),M+r*2+46,y+st*.5+48,29,{f:SA,w:500,o:.72,max:W-M*2-r*2-50})})});

 {const l=[];if(D.chars>=8000)l.push([nn(Math.round(D.chars/800)),'页稿纸','写满我打过的字']);if(D.chars*.005>=400)l.push([(D.chars*.005/400).toFixed(1),'圈操场','把这些字排成一行']);if(D.callSecs>=14400)l.push([nn(Math.round(D.callSecs/7200)),'场电影','和打电话的时间一样长']);if(l.length<3&&D.sent>=300)l.push([nn(Math.round(D.sent/D.activeDays)),'句','平均每天说的话']);
 if(l.length>=2)add('摊开',C.coral,C.wine,p=>{const y0=p.top+90,st=(p.end-y0)/l.length;p.title(`把${Y}摊开`);l.forEach(([a,b,c],i)=>{const y=y0+i*st,z=p.text(a,M-8,y+st*.68,Math.min(300,st*.64),{f:DI,w:700,max:W-M*2-320,c:C.cream});p.g.save();p.g.font=`700 ${z}px ${DI}`;const tw=p.g.measureText(a).width;p.g.restore();p.text(b,M+tw+18,y+st*.68,76);p.text(c,M,y+st*.68+66,40,{w:700,o:.9})})})}

 if(has('more')){const G=D.groups.slice(0,6),c=D.calls;if(who&&G.length>=2)add('群聊',C.wine,C.cream,p=>{p.title('最常出没的群');list(p,G.map(x=>[nm(x.name),nn(x.sent),x.sent/G[0].sent]),{c:C.coral,size:76})});
  if(who&&c&&c.people.length>=2)add('电话',C.ivory,C.ink,p=>{const l=c.people.slice(0,6);p.title('和谁打的电话最久');list(p,l.map(x=>[nm(x.name),last(x.secs),x.secs/l[0].secs,`${nn(x.n)} 次`]),{size:84})});
  const m=[['红包和转账，发出',D.redSent+D.transSent],['红包和转账，收到',D.redRecv+D.transRecv],['撤回的消息',D.recalls],['语音',D.voiceCount],['戳一戳',D.pats],['图片',(D.kinds.find(x=>x[0]=='图片')||[0,0])[1]],['表情包',(D.kinds.find(x=>x[0]=='表情包')||[0,0])[1]]].filter(x=>x[1]).slice(0,7);
  if(m.length>=3)add('往来',C.rose,C.wine,p=>{const y0=p.top+90,st=(p.end-y0)/m.length;p.title('文字之外');m.forEach(([t,v],i)=>{const y=y0+i*st;p.rect(M,y+4,W-M*2,3,C.wine,.2);p.text(t,M,y+st*.62,44,{max:500});p.text(nn(v),W-M,y+st*.72,Math.min(128,st*.66),{f:DI,w:700,a:'right',n:v,c:i%2?C.wine:C.fire})})})}

 add('全年',C.wine,C.cream,p=>{const v=days.map(d=>d.said).filter(Boolean).sort((a,b)=>a-b),q=[.2,.4,.6,.8].map(k=>v[Math.floor(v.length*k)]||0),ramp=['#571a2d','#8c332f','#b8452f','#dc5a3e','#f58a6e','#ffd3c5'],n=p.H>1500?17:21,s=(W-M*2)/n,y0=p.top+92;p.title('每一天，都算数');
  days.forEach((d,i)=>{const x=d.said;p.dot(M+s*(i%n+.5),y0+s*(Math.floor(i/n)+.5),s*.38*ease((p.t-.2-i/days.length*1.4)/.6),ramp[x?1+q.filter(k=>x>k).length:0])});
  p.stats([[big(D.sent),'说'],[big(D.recvPrivate),'听'],[`${D.activeDays} 天`,'有话说'],[`${D.streak} 天`,'最长连续']])});
 return out}

/* 默认选九张，凑满一组九宫格 */
const NINE=['封面','MBTI','陪伴','话题','最开心','语气','年度汉字','月度词','心情','画像','作息','勋章','巅峰','前五','全年'];
const pick=l=>{const s=NINE.map(id=>l.find(p=>p.id==id)).filter(Boolean),keep=new Set(s.slice(0,9));if(l.length>9&&!keep.has(l.at(-1))){keep.delete(s[8]);keep.add(l.at(-1))}return l.map(p=>keep.has(p))};
/* bare：背景与声纹已由片头画好，只画文字 */
function frame(g,H,page,t,year,bare){g.save();if(!bare){g.fillStyle=page.bg;g.fillRect(0,0,W,H)}const p=new Pen(g,H,page,t);p.bare=bare;g.save();page.draw(p);g.restore();p.brand(year);g.restore()}
/* scale 小于 1 时画缩略图：三十多张原尺寸画布会占掉几百 MB 内存，手机撑不住 */
function paint(cv,page,year,scale=1){cv.width=W*scale;cv.height=1440*scale;const g=cv.getContext('2d');g.scale(scale,scale);frame(g,1440,page,1e9,year)}

/* 仅存储、不压缩的 ZIP（PNG 本身已压缩） */
const crcT=[...Array(256)].map((_,n)=>{for(let k=0;k<8;k++)n=n&1?0xEDB88320^n>>>1:n>>>1;return n>>>0});
const crc=b=>{let c=~0;for(let i=0;i<b.length;i++)c=crcT[(c^b[i])&255]^c>>>8;return~c>>>0};
function zip(files){
 const enc=new TextEncoder(),now=new Date(),dt=(now.getFullYear()-1980)<<9|now.getMonth()+1<<5|now.getDate(),tm=now.getHours()<<11|now.getMinutes()<<5,parts=[],dir=[];let off=0,dl=0;
 for(const[name,data]of files){const n=enc.encode(name),c=crc(data),core=v=>{v.setUint16(0,20,true);v.setUint16(2,0x800,true);v.setUint16(4,0,true);v.setUint16(6,tm,true);v.setUint16(8,dt,true);v.setUint32(10,c,true);v.setUint32(14,data.length,true);v.setUint32(18,data.length,true);v.setUint16(22,n.length,true)};
  const l=new Uint8Array(30);new DataView(l.buffer).setUint32(0,0x04034b50,true);core(new DataView(l.buffer,4));
  const h=new Uint8Array(46),hv=new DataView(h.buffer);hv.setUint32(0,0x02014b50,true);hv.setUint16(4,20,true);core(new DataView(h.buffer,6));hv.setUint32(42,off,true);
  parts.push(l,n,data);dir.push(h,n);off+=30+n.length+data.length;dl+=46+n.length}
 const e=new Uint8Array(22),v=new DataView(e.buffer);v.setUint32(0,0x06054b50,true);v.setUint16(8,files.length,true);v.setUint16(10,files.length,true);v.setUint32(12,dl,true);v.setUint32(16,off,true);
 return new Blob([...parts,...dir,e],{type:'application/zip'})}
const save=(blob,name)=>{const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),6e4)};
const png=cv=>new Promise(r=>cv.toBlob(r,'image/png'));
return{cover,W,C,SE,DI,SA,ease,mark,pages,pick,frame,paint,png,zip,save}})();
