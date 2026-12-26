/* 把统计数据编排成一幕一幕的年报。没有被选中或数据不足的幕自动跳过。 */
{
const D=JSON.parse(document.getElementById('data').textContent),K=Kit,{esc,nn,C,pct,md,dur,clock,tip,WD}=K;
K.setup(D);let mode=D.names=='name'?'initial':D.names;const many=D.years.length>1,Y=many?'这些年':'这一年';
const $=id=>document.getElementById(id),S=[],draw=[],has=k=>D.modules.includes(k),P=D.people,A=D.portrait?.axes;
const calm=matchMedia('(prefers-reduced-motion:reduce)').matches;
const box=(id,fn)=>{draw.push([id,fn]);return`<div class="plot wait" id="${id}"></div>`};
const up=(h,d=.12)=>`<div class="up wait" style="--d:${d}s">${h}</div>`;
const scene=(tone,title,lede,body,cls='')=>S.push(`<section class="scene ${tone} ${cls}"><div class="in">${title?`<h2 class="split wait">${title}</h2>`:''}${lede?`<p class="lede up wait">${lede}</p>`:''}${body?`<div class="${title?'body':''}">${body}</div>`:''}</div></section>`);
const idx=a=>a.indexOf(Math.max(...a)),sum=a=>a.reduce((x,y)=>x+y,0),unit=s=>dur(s).replace(/ (.+)/,'<small>$1</small>');
const cnt=(v,d=0)=>`<span data-n="${v}" data-d="${d}">${Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d})}</span>`;
const ML=[...Array(12)].map((_,i)=>i+1+'月'),[M1,M2]=D.months12,span=M1==1&&M2==12?'':` ${M1}${M1==M2?'':`–${M2}`} 月`;

/* 封面 */
S.push(`<section class="scene wine cover" id="cover"><div class="in"><div class="say"><h1 class="split wait">${D.title} 年${span}，你说了</h1><span class="big num">${cnt(D.sent)}</span><h1 class="split wait">句话</h1></div>
<div class="disc"><canvas id="disc" role="img" aria-label="全年每日消息环形图"></canvas><div class="read" id="read"></div></div><span class="cue"></span></div></section>`);
{const c=D.compare,g=(k,v,u,key)=>{const p=c&&c.last[key]?Math.round((c.now[key]/c.last[key]-1)*100):0;return K.figure(k,cnt(v)+(u?`<small>${u}</small>`:''),p?`${p>0?'↑':'↓'} ${Math.abs(p)}% 较去年`:'')};
scene('wine',`${Y}，你有 ${nn(D.activeDays)} 天开了口`,'',up(`<div class="figs">${g('写下的字',D.chars,'','chars')}${g('聊过的好友',D.talked,'位','talked')}${D.spokeGroups?g('说过话的群',D.spokeGroups,'个'):''}${g('最长连续开口',D.streak,'天')}${g('私聊收到',D.recvPrivate,'条')}</div>`),'same')}

/* 画像 */
if(A){const name=`${D.portrait.night?'夜色':'白昼'}里的${D.portrait.open?'点火者':'守候者'}`;
scene('ivory',`你是${name}`,`${A.speak<50?'听得比说得多':'说得比听得多'}，把 ${A.focus}% 的私聊留给了五个人。`,up(K.spectrum([
 {l:'回应',r:'发起',v:A.open,t:A.open<50?'朋友找你聊，你总在':'常常由你，点亮一段对话'},{l:'白昼',r:'夜晚',v:A.night,mid:43,t:`${A.night}% 的话说在晚上八点以后`},{l:'广泛',r:'专注',v:A.focus,t:`${A.focus}% 的私聊给了前五位好友`},
 {l:'倾听',r:'表达',v:A.speak,t:A.speak<50?'你更愿意听':'你有很多想分享'},{l:'从容',r:'秒回',v:A.fast,t:`${A.fast}% 的回复不到一分钟`},{l:'文字',r:'影音',v:A.media,t:`${A.media}% 的消息不是文字`}]),.4))}

/* 聊天 MBTI */
if(D.mbti){const m=D.mbti,W={E:'外放',I:'内敛',N:'脑洞',S:'务实',F:'感受',T:'道理',J:'计划',P:'随性'};
scene('fire',`聊天里的你，是${m.name}`,'',`<div class="mbti">${m.axes.map(([a,b,v],i)=>{const on=v>=50?a:b,off=v>=50?b:a,p=v>=50?v:100-v;return`<div class="up wait" style="--d:${i*.14}s"><b class="num">${on}</b><div class="mb"><i style="--w:${p}%"></i></div><p><span>${W[on]} ${p}%</span><span>${W[off]}</span></p></div>`}).join('')}</div>`)}

/* 起伏 */
if(has('year')){
 const peak=D.surges.length?D.surges[idx(D.surges.map(e=>e.n))]:null;
 if(D.busiest)scene('blush',`${md(D.busiest.day)}，你一天说了 ${nn(D.busiest.n)} 句`,peak&&peak.day==D.busiest.day?`是平日的 ${(peak.n/Math.max(peak.base,1)).toFixed(1)} 倍，${peak.share}% 说给了${esc(peak.name)}。`:'',K.legend()+box('wave',w=>K.wave(w,D))+`<div style="height:clamp(40px,7vh,80px)"></div>`+box('cal',w=>K.calendar(w,D)));
 const MC=D.monthCompany.filter(Boolean);
 if(MC.length>=2)scene('ivory',new Set(MC.map(x=>x.name)).size==1?`${many?'每一年':'每个月'}，陪你最多的都是${esc(MC[0].name)}`:`${many?'每一年':MC.length==12?'十二个月':`${MC.length} 个月`}，谁是主角`,'',`<ul class="cast">${D.monthCompany.map((x,i)=>x?`<li class="up wait" style="--d:${i*.06}s"><em>${D.slots[i]}</em><b>${esc(x.name)}</b><span>${nn(x.n)} 条</span></li>`:'').join('')}</ul>`);
 if(D.holidays.length>=3){const h=D.holidays.find(x=>x.festival=='除夕')||D.holidays[idx(D.holidays.map(x=>x.n))];
  scene('fire',`${h.festival}那天，你和${esc(h.name)}说得最多`,'',`<ul class="fest">${D.holidays.map((x,i)=>`<li class="up wait" style="--d:${i*.05}s"><em>${x.festival}</em><b>${esc(x.name)}</b><span>${nn(x.n)} 句</span></li>`).join('')}</ul>`)}
 const MT={first:e=>['第一句话',`${e.at.slice(11)}，给${e.name}`],busiest:e=>['话最多',`${nn(e.n)} 句`],widest:e=>['见字如面',`一天联系了 ${e.n} 位好友`],latest:e=>['最晚的夜',`${e.at.slice(11)}，还在和${e.name}说话`],
  marathon:e=>['停不下来',`和${e.name}，${dur(e.secs)}里 ${nn(e.n)} 条`],call:e=>['最长的电话',`和${e.name}，${dur(e.secs)}`],silent:e=>['沉默',`${e.n} 天没有开口`]};
 if(D.moments.length>=3)scene('ivory','值得记住的日子','',`<ol class="tl">${D.moments.map((e,i)=>{const[a,b]=MT[e.type](e);return`<li class="up wait" style="--d:${i*.12}s"><time>${many?`<small>${e.at.slice(0,4)}</small>`:''}${+e.at.slice(5,7)}.${e.at.slice(8,10)}</time><b>${a}</b><span>${esc(b)}</span></li>`}).join('')}</ol>`,'same')}

/* 作息 */
if(has('rhythm')){const ph=idx(D.hours),wd=idx(D.weekday),sp=D.spans;
 if(sp)scene('wine',`${clock(sp.first)} 开口，${clock(sp.last)} 收声`,'',box('spans',w=>K.spans(w,D)));
 scene('wine',`${ph} 点，你最想说话`,'',`<div class="wide">${box('heat',w=>K.heat(w,D))}<div class="stack up wait">${K.figure('最活跃的一天',WD[wd],`${nn(D.weekday[wd])} 句`,1)}${K.figure('凌晨说的话',cnt(D.nightCount),D.latest?`最晚到 ${D.latest.slice(11)}`:'')}${K.figure('留给周末',cnt(pct(D.weekend,D.sent))+'<small>%</small>')}</div></div>`,sp?'same':'');
 const hc=D.hourCompany.filter(Boolean);
 if(hc.length>=6){const nt=D.hourCompany[23]||D.hourCompany[22]||hc.at(-1);scene('blush',`夜深时，${esc(nt.name)}还在`,'',box('dial',w=>K.dial(w,D.hourCompany)))}}

/* 关系 */
if(has('people')&&P.length){const h=D.highlights,hl=[];
 scene('ivory',`聊得最多的人，是${esc(P[0].name)}`,`${P[0].days} 天，${nn(P[0].total)} 条，最长连续聊了 ${P[0].streak} 天。`,up(`<div class="top">${K.legend()}${K.seg('fr',[['total','总量'],['sent','我说'],['start','常找 TA'],['reply','我秒回']],'total')}</div><div id="friends" class="wait"></div>`));
 if(P.length>=3)scene('blush',many?'一场跑了很多年的比赛':'一场持续全年的赛跑','','<div class="race" id="race"></div>');
 if(P.length>=3)scene('ivory','有人路过，有人留下','',box('ridge',w=>K.ridges(w,P,D.ticks)));
 if(h.warmest&&h.warmest.trend>0)hl.push(K.figure('越聊越热',esc(h.warmest.name),`${nn(h.warmest.h1)} → ${nn(h.warmest.h2)} 条`,1));
 if(h.coolest)hl.push(K.figure('慢慢安静',esc(h.coolest.name),`${nn(h.coolest.h1)} → ${nn(h.coolest.h2)} 条`,1));
 if(h.nightFriend)hl.push(K.figure('深夜限定',esc(h.nightFriend.name),`${h.nightFriend.night}% 的话在凌晨`,1));
 if(h.fastest)hl.push(K.figure('最让你秒回',esc(h.fastest.name),`${dur(h.fastest.myReply)}`,1));
 const lw=D.lastWord;if(lw&&lw.mine.rate>50)hl.push(K.figure('舍不得说再见',esc(lw.mine.name),'聊到最后，你常想再说一句',1));if(lw&&lw.theirs.rate>50)hl.push(K.figure('陪你到最后',esc(lw.theirs.name),'聊到最后，TA 常会接住你的话',1));
 if(D.compass.length>2)scene('ivory','你们相处的样子','',box('comp',w=>K.compass(w,D.compass))+(hl.length?`<div class="up wait" style="margin-top:64px"><div class="figs">${hl.join('')}</div></div>`:''),'same');
 else if(hl.length)scene('ivory','他们各有各的样子','',up(`<div class="figs">${hl.join('')}</div>`),'same')}

/* 圈层 */
if(D.circles){const c=D.circles,a=D.arrivals,t3=c.top.find(x=>x[0]==3)||c.top.at(-1);
 scene('wine',`${t3[0]} 个人，占去你 ${t3[1]}% 的私聊`,'',`<div class="two" style="align-items:center">${box('rings',w=>K.rings(w,c.layers))}<div>${['常伴左右','时常联系','偶尔问候','点头之交'].map((n,i)=>`<div class="lay up wait" style="--d:${i*.12}s"><b>${n}</b><span class="num">${cnt(c.layers[i].people)}<small>人</small></span><span class="num">${cnt(c.layers[i].share,1)}<small>%</small></span></div>`).join('')}</div></div>`);
 const who=(t,l,f,i)=>l.length?`<div class="up wait" style="--d:${i*.14}s"><h3>${t}</h3><ul>${l.map(x=>`<li><b>${esc(x.name)}</b><span>${f(x)}</span></li>`).join('')}</ul></div>`:'';
 if(a.fresh.length+a.back.length+a.quiet.length)scene('wine','有人来，有人回来','',`<div class="who">${who('初次相遇',a.fresh,x=>md(x.day),0)}${who('久别重逢',a.back,x=>`隔了 ${x.days} 天`,1)}${who('渐渐安静',a.quiet,x=>`停在 ${md(x.day)}`,2)}</div>`,'same')}

/* 对话 */
if(D.sessions){const R=D.replies,Q=D.sessions,u=D.unison,b=D.burst;
 scene('blush',R?`${dur(Math.max(R.myMedian,R.theirMedian))}左右，就有回应`:`你们聊了 ${nn(Q.count)} 场`,'',
 `${R?box('mirror',w=>K.mirror(w,{a:R.mine,b:R.theirs,labels:['1 分钟内','1–5 分钟','5–30 分钟','2 小时内','更久']})):''}<div class="up wait" style="margin-top:64px"><div class="figs">${K.figure('全年对话',cnt(Q.count)+'<small>场</small>')}${K.figure('通常一场',cnt(Q.median)+'<small>条</small>')}${K.figure('最密集的一场',cnt(Q.densest.n)+'<small>条</small>',`和${Q.densest.name}`)}</div></div>`);
 const f=[];if(b)f.push(`<li class="up wait"><span class="num">${cnt(b.n)}</span>条，十分钟，和${esc(b.name)}</li>`);if(u)f.push(`<li class="up wait" style="--d:.25s"><span class="num">${cnt(u.total)}</span>次异口同声，${u.n==u.total?'全是':`${nn(u.n)} 次`}和${esc(u.name)}</li>`);
 f.push(`<li class="up wait" style="--d:.4s"><span class="num">${cnt((Q.longest.secs/3600),1)}</span>小时，和${esc(Q.longest.name)}一场聊到底</li>`);
 scene('ivory','那些停不下来的时候','',`<ul class="huge">${f.join('')}</ul>`)}

/* 语言 */
if(has('words')&&D.textCount){const z=D.hanzi,W=D.words,MW=D.monthWords,mx=W[0]?.[1]||1;
 if(z)S.push(`<section class="scene fire"><div class="glyph wait" aria-hidden="true" data-par>${z.char}</div><div class="in"><div class="han"><h2 class="split wait">${many?'最像你的汉字':'你的年度汉字'}</h2><h2 class="split wait">是「${z.char}」</h2><div class="up wait" style="--d:.5s"><span class="num">${cnt(z.n)}</span></div></div></div></section>`);
 if(MW.some(m=>m.length))scene('wine',many?'每一年，都有一个词':'每个月，都有一个词','',`<ul class="cast word">${MW.map((m,i)=>m.length?`<li class="up wait" style="--d:${i*.06}s"><em>${D.slots[i]}${many?'':' 月'}</em><b>${esc(m[0][0])}</b><span>${m.slice(1).map(x=>esc(x[0])).join('　')}</span></li>`:'').join('')}</ul>`);
 if(W.length>=5)scene('ivory',`「${esc(W[0][0])}」，你说了 ${nn(W[0][1])} 次`,'',`<div class="wait"><div class="wall">${W.map(([w,n],i)=>`<span style="--i:${i};font-size:clamp(${Math.round(20+22*n/mx)}px,${(1.6+6.4*n/mx).toFixed(2)}vw,${Math.round(26+90*n/mx)}px)" ${tip(`${nn(n)} 次`)}>${esc(w)}</span>`).join('')}</div></div>`);
 if(D.friendWords.length>=2)scene('blush','有些词，只对 TA 说','',`<div class="pair">${D.friendWords.map((f,i)=>`<div class="up wait" style="--d:${i*.09}s"><em>${esc(f.name)}</em><b>${esc(f.words[0][0])}</b><span>${f.words.slice(1).map(x=>esc(x[0])).join('　')}</span></div>`).join('')}</div>`);
 const rank=(l,f)=>`<div class="wait">${K.ranks(l.map(f))}</div>`;
 scene('ivory',`${nn(D.laugh)} 次大笑，${nn(D.questions)} 个问号`,`平均每句 ${D.avgLen} 个字，最长的一句写了 ${nn(D.maxLen)} 个字。`,`<div class="two">${D.phrases.length?`<div><h3>你常说</h3>${rank(D.phrases,p=>({name:p.name,parts:[[p.n,'s1']],val:nn(p.n),tip:p.to?`最常说给${p.to}`:`${nn(p.n)} 次`}))}</div>`:''}${D.emojis.length?`<div><h3>你常发</h3>${rank(D.emojis.slice(0,8),([k,v])=>({name:k,parts:[[v,'s1']],val:C(v),tip:`${k} ${nn(v)} 次`}))}</div>`:''}</div>`,'same')}

/* 话题与心情 */
if(D.topics){const t=D.topics,l=t.rank.slice(0,8);
 scene('wine',`你最爱聊的，是${l[0][0]}`,'',`<div class="wait"><div class="topics">${l.map(([n,v,s],i)=>`<div style="--i:${i}" ${tip(`${nn(v)} 句`)}><b style="font-size:clamp(${Math.round(24+16*s/l[0][2])}px,${(2+4.2*s/l[0][2]).toFixed(1)}vw,${Math.round(30+58*s/l[0][2])}px)">${n}</b><i style="--w:${s/l[0][2]*100}%"></i><span class="num">${s}%</span></div>`).join('')}</div></div>`);
 scene('blush','话题跟着季节走','',box('bub',w=>K.bubbles(w,{names:l.slice(0,7).map(x=>x[0]),months:t.months}))+(t.friends.length>=2?`<div class="part"><div class="pair">${t.friends.slice(0,6).map((f,i)=>`<div class="up wait" style="--d:${i*.07}s"><em>和${esc(f.name)}</em><b>${f.topic}</b><span>${f.share}%</span></div>`).join('')}</div></div>`:''))}
if(D.moods){const m=D.moods,f=m.friends;
 scene('fire',`你的话里，${m.bright}% 是明亮的`,'',`<div class="wide">${box('mood',w=>K.lines(w,{series:[{name:'明亮',v:m.months,c:'s1'}],labels:ML,every:w>560?1:3,fmt:v=>Math.round(v)+'%',names:false,opt100:true,H:Math.min(360,Math.max(240,w*.42)),label:'每月明亮情绪占比'}))}<div class="stack up wait">${m.rank.slice(0,4).map(([n,,s])=>K.figure(n,cnt(s,0)+'<small>%</small>')).join('')}</div></div>`);
 if(f.length>=3)scene('ivory',`和${esc(f[0].name)}说话，你最开心`,'',`<div class="wait">${K.ranks(f.map(x=>({name:x.name,parts:[[x.joy,'s1']],val:Math.round(x.joy)+'%',tip:`${x.name}\n100 句里，约 ${Math.round(x.joy)} 句是开心的`})),'lead')}</div>`)}

/* 勋章与换算 */
if(D.badges.length){scene('wine',`你解锁了 ${D.badges.length} 枚勋章`,'',`<ul class="badges">${D.badges.map((b,i)=>`<li class="up" style="--d:${i*.07}s"><div class="wait">${K.medal(i)}</div><div class="up wait" style="--d:${i*.07+.1}s"><b>${b.title}</b><span>${esc(b.line.replace('{name}',b.name||''))}</span></div></li>`).join('')}</ul>`);
 const eq=[];/* 每页按 800 字、每字 5 毫米、操场 400 米、电影 2 小时折算 */
 if(D.chars>=8000)eq.push([D.chars/800,0,'页稿纸，写满你打过的字']);if(D.chars*.005>=400)eq.push([D.chars*.005/400,1,'圈操场，把这些字排成一行']);if(D.callSecs>=14400)eq.push([D.callSecs/7200,0,'场电影，和你打电话的时间一样长']);
 if(eq.length<3&&D.sent>=300)eq.push([D.sent/D.activeDays,0,'句，你平均每天说的话']);
 if(eq.length)scene('fire',`把${Y}摊开`,'',`<ul class="huge">${eq.map(([v,d,t],i)=>`<li class="up wait" style="--d:${i*.18}s"><span class="num">${cnt(d?v.toFixed(1):Math.round(v),d)}</span>${t}</li>`).join('')}</ul>`)}

/* 往来 */
if(has('more')){const G=D.groups,c=D.calls,blk=(t,l)=>l.length?`<div><h3>${t}</h3><div class="wait">${K.ranks(l)}</div></div>`:'';
 scene('ivory',G.length?`你最常出没在${esc(G[0].name)}`:c?`和${esc(c.people[0].name)}，聊了 ${dur(c.people[0].secs)}`:'文字之外','',`<div class="two">${blk('群聊',G.slice(0,8).map(g=>({name:g.name,parts:[[g.sent,'s1']],val:C(g.sent),tip:`${g.name}\n我说了 ${pct(g.sent,g.sent+g.recv)}%`})))}${c?blk('通话',c.people.map(p=>({name:p.name,parts:[[p.secs,'s1']],val:unit(p.secs),tip:`${p.name}\n${p.n} 次`}))):''}</div>
 <div class="up wait" style="margin-top:72px"><div class="figs">${K.figure('发出红包与转账',cnt(D.redSent+D.transSent))}${K.figure('收到红包与转账',cnt(D.redRecv+D.transRecv))}${K.figure('撤回',cnt(D.recalls))}${K.figure('语音',cnt(D.voiceCount))}${K.figure('戳一戳',cnt(D.pats))}</div></div>`)}

/* 画报与视频 */
const pick=(k,l,on)=>l.map(([v,t])=>`<button type="button" data-k="${k}" data-v="${v}" aria-pressed="${v==on}">${t}</button>`).join('');
S.push(`<section class="scene wine studio" id="studio"><div class="in"><div class="hd"><h2 class="split wait">把${Y}，带走</h2><div class="ctl up wait">${D.names=='hidden'?'':`<div class="tri names" id="names">${D.names=='name'?`<div role="group" aria-label="名字写法"><b>名字</b>${pick('style',[['name','原名'],['initial','首字母']],'initial')}</div>`:''}<div role="group" aria-label="名字遮挡"><b>遮挡</b>${pick('cover',[['','无'],...(D.names.includes('-')?[]:[['last','末位'],['first','只留首位']]),['all','全部']],'')}</div></div>`}<button type="button" class="every" id="every">全选</button><button type="button" class="go" id="pack">保存画报</button><button type="button" class="go ghost" id="film">生成视频</button></div></div><div class="reel" id="reel"></div><footer><canvas id="logo" width="88" height="88" aria-hidden="true"></canvas><b>WeYear</b><span>${D.title}</span></footer></div></section>`);
$('app').innerHTML=S.join('');

/* 逐字拆分：数字与英文整体保留，标点跟随前一个字 */
document.querySelectorAll('.split').forEach(h=>{const t=h.textContent;h.setAttribute('aria-label',t);const parts=t.match(/(?:[「『（“]?(?:[A-Za-z0-9:.,%–\-]+|[^\s])[，。、」』）”！？]*)|\s+/gu)||[];let i=0;h.innerHTML=parts.map(p=>/^\s/.test(p)?' ':`<span class="ch" aria-hidden="true"><span style="--i:${i++}">${esc(p)}</span></span>`).join('')});

const friends=k=>{const key={total:p=>p.total,sent:p=>p.sent,start:p=>p.starts*p.myStart,reply:p=>-(p.myReply??1e9)}[k],val={start:p=>Math.round(p.starts*p.myStart/100)+'<small>次</small>',reply:p=>dur(p.myReply),sent:p=>C(p.sent),total:p=>C(p.total)}[k];
 $('friends').innerHTML=K.ranks([...P].sort((a,b)=>key(b)-key(a)).map(p=>({name:p.name,parts:[[p.sent,'s1'],[p.recv,'s2']],val:val(p),tip:`${p.name}\n说 ${nn(p.sent)}，听 ${nn(p.recv)}\n${p.days} 天，连续 ${p.streak} 天`})),'lead')};
if($('friends'))friends('total');
draw.forEach(([i,f])=>K.mount(i,f));
const run=$('race')&&K.race($('race'),P,D.ticks);

/* 入场：进入视野后去掉 .wait，图形、文字、数字一起活过来 */
const fmt=(v,d)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d});
const count=el=>{const v=+el.dataset.n,d=+el.dataset.d,t0=performance.now(),T=1500;el.style.minWidth=el.offsetWidth+'px';const f=t=>{const u=Math.min(1,Math.max(0,(t-t0)/T));el.textContent=fmt(u<1?v*(1-(1-u)**4):v,d);if(u<1)requestAnimationFrame(f)};requestAnimationFrame(f)};
const all=()=>{document.querySelectorAll('.wait').forEach(e=>e.classList.remove('wait'));document.querySelectorAll('[data-n][data-d]').forEach(e=>e.textContent=fmt(e.dataset.n,+e.dataset.d))};
if(calm)all();else{
 const io=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;io.unobserve(e.target);e.target.classList.remove('wait')}),{rootMargin:'0px 0px -12% 0px'});
 document.querySelectorAll('.wait').forEach(e=>io.observe(e));
 const nio=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){nio.unobserve(e.target);count(e.target)}}),{rootMargin:'0px 0px -8% 0px'});document.querySelectorAll('[data-n][data-d]').forEach(e=>nio.observe(e));
 if(run){const rio=new IntersectionObserver(es=>{if(es[0].isIntersecting){rio.disconnect();run()}},{threshold:.5});rio.observe($('race'));$('race').onclick=run}
}
addEventListener('beforeprint',all);

/* 声纹：绽放、呼吸、随滚动放大远去 */
const cv=$('disc'),days=K.fold(D),rest=`<b>${D.title}</b>`;let hot=-1,prog=calm?1:0,seen=true;const t0=performance.now();
const paint=(time=0)=>{const s=cv.clientWidth,r=Math.min(2,devicePixelRatio||1);if(!s)return;const px=Math.round(s*r);if(cv.width!=px)cv.width=cv.height=px;cv.getContext('2d').clearRect(0,0,px,px);K.disc(cv,D,{size:s,ratio:r,progress:prog,hot,time})};
$('read').innerHTML=rest;paint();
if(!calm){const loop=t=>{if(seen){prog=1-(1-Math.min(1,Math.max(0,(t-t0)/2200)))**3;paint((t-t0)/1000)}requestAnimationFrame(loop)};requestAnimationFrame(loop);setTimeout(()=>{if(prog<1&&document.hidden){prog=1;paint()}},2600);new IntersectionObserver(e=>seen=e[0].isIntersecting).observe($('cover'))}
else new ResizeObserver(()=>paint()).observe(cv);
cv.addEventListener('pointermove',e=>{const b=cv.getBoundingClientRect(),x=e.clientX-b.left-b.width/2,y=e.clientY-b.top-b.height/2,r=Math.hypot(x,y)/b.width*2,h=r>.24&&r<1?Math.floor(((Math.atan2(y,x)/2/Math.PI+1.25)%1)*days.length):-1;if(h==hot)return;hot=h;if(calm)paint();const d=days[h];
 $('read').innerHTML=h<0?rest:`<b>${many?d.day.slice(0,7).replace('-',' 年 ')+' 月':md(d.day)}</b>${d.last<D.from||d.day>D.to?'·':`${many?'日均 ':''}说 ${nn(Math.round(d.said))}　听 ${nn(Math.round(d.heard))}`}`});
cv.addEventListener('pointerleave',()=>{hot=-1;if(calm)paint();$('read').innerHTML=rest});
if(!calm){const par=[...document.querySelectorAll('[data-par]')];let tick=0;const onScroll=()=>{tick=0;const h=innerHeight;if(scrollY<h*1.2)$('cover').style.setProperty('--p',Math.min(1,scrollY/h).toFixed(4));par.forEach(e=>{const b=e.parentElement.getBoundingClientRect();if(b.bottom>0&&b.top<h)e.style.setProperty('--y',((b.top+b.height/2-h/2)/h).toFixed(4))})};addEventListener('scroll',()=>tick||(tick=requestAnimationFrame(onScroll)),{passive:true});onScroll()}

/* 每次都从封面翻起。窗口显示时，系统会把焦点交给页面里第一个按钮，浏览器随之滚过去；
   在读者真正动手之前，把页面留在最上面 */
{try{history.scrollRestoration='manual'}catch{}
 const top=()=>{if(scrollY)scrollTo({top:0,behavior:'instant'})},hold=()=>{const a=document.activeElement;if(a&&a!=document.body)a.blur();top()},ev=['wheel','touchstart','pointerdown','keydown'];
 const free=()=>{ev.forEach(e=>removeEventListener(e,free,true));removeEventListener('scroll',top);removeEventListener('focusin',hold);removeEventListener('resize',top)};
 top();addEventListener('scroll',top);addEventListener('focusin',hold);addEventListener('resize',top);ev.forEach(e=>addEventListener(e,free,{capture:true,passive:true}));
 const count=()=>document.hidden?addEventListener('visibilitychange',count,{once:true}):setTimeout(free,4000);count()}

/* 背景音乐：在本机合成，循环播放。浏览器不许自动出声时，等第一次点按再响起 */
const mute=document.createElement('button');mute.id='mute';mute.type='button';mute.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path class="b" d="M4 9.5v5h3.2L12 18.5v-13L7.2 9.5z"/><path class="on" d="M15.2 9a4.2 4.2 0 0 1 0 6M17.8 6.6a7.6 7.6 0 0 1 0 10.8"/><path class="off" d="M15.6 9.6l4.8 4.8M20.4 9.6l-4.8 4.8"/></svg>';document.body.append(mute);
const sound={want:true,ctx:null,gain:null,busy:false};try{sound.want=localStorage.getItem('weyear-mute')!='1'}catch{}
const audible=()=>sound.want&&sound.gain&&sound.ctx.state=='running',icon=()=>{const on=audible();mute.classList.toggle('playing',!!on);mute.setAttribute('aria-label',on?'静音':'播放音乐');mute.setAttribute('aria-pressed',!on);mute.title=on?'静音':'播放音乐'};
const level=(v,s=.6)=>{if(!sound.gain)return;const g=sound.gain.gain,t=sound.ctx.currentTime;g.cancelScheduledValues(t);g.setValueAtTime(g.value,t);g.linearRampToValueAtTime(v,t+s)};
const play=async()=>{const A=window.AudioContext;if(!A||!sound.want||document.hidden)return;sound.ctx??=new A();sound.ctx.onstatechange=icon;sound.ctx.resume().catch(()=>{});
 if(!sound.gain&&!sound.busy){sound.busy=true;try{const m=await Film.loop(),n=sound.ctx.createBufferSource(),g=sound.ctx.createGain();n.buffer=m;n.loop=true;g.gain.value=0;n.connect(g).connect(sound.ctx.destination);n.start();sound.gain=g}catch{}sound.busy=false}
 if(sound.want)level(.34,2.4);icon()};
const quiet=()=>{level(0,.35);setTimeout(()=>{if(!sound.want||document.hidden||playing())sound.ctx?.suspend()},400)},playing=()=>!!document.querySelector('#view[open] video');
mute.onclick=()=>{sound.want=!audible();try{localStorage.setItem('weyear-mute',sound.want?'0':'1')}catch{}if(sound.want)play();else quiet();setTimeout(icon,60)};
const wakeUp=e=>{if(e.target.closest?.('#mute'))return;if(sound.want&&!playing())play();if(navigator.userActivation?.hasBeenActive!==false)['pointerup','touchend','keydown'].forEach(x=>removeEventListener(x,wakeUp,true))};['pointerup','touchend','keydown'].forEach(x=>addEventListener(x,wakeUp,true));
document.addEventListener('visibilitychange',()=>{if(document.hidden)quiet();else if(sound.want&&sound.gain&&!playing())play()});
icon();setTimeout(play,900);

/* 画报工坊：右上角圆点决定是否打包，点画面可放大（手机长按即可存图） */
const reel=$('reel');let cards=[],pages=[],keep=[];const picked=new Map(),full=async i=>{const c=document.createElement('canvas');Posters.paint(c,pages[i],D.title);const b=await Posters.png(c);c.width=0;return b};
/* 只画快滑到眼前的卡片 */
const near=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){near.unobserve(e.target);const i=cards.indexOf(e.target);if(i>=0)Posters.paint(e.target.querySelector('canvas'),pages[i],D.title,.65)}}),{rootMargin:'0px 900px'});
Posters.mark($('logo').getContext('2d'),44,44,42,'#f0603f','#f3cfc4');
const tag=()=>`WeYear_${D.title}${{name:'','name-last':'_遮末位','name-first':'_只留首位',initial:'_首字母','initial-last':'_首字母_遮末位','initial-first':'_首字母_只留首位',hidden:'_隐藏名字'}[mode]}`,label=()=>{const n=keep.filter(Boolean).length;$('pack').textContent=`保存 ${n} 张画报`;$('every').textContent=n==keep.length?'全不选':'全选';if($('film')&&!$('film').disabled)$('film').textContent=`生成 ${Film.length(chosen().filter(x=>x!='封面').length)} 秒视频`},chosen=()=>pages.filter((_,i)=>keep[i]).map(p=>p.id);
const deck=()=>{pages=Posters.pages(D,mode);if(cards.map(c=>c.dataset.id).join()!=pages.map(p=>p.id).join()){const first=Posters.pick(pages);keep=pages.map((p,i)=>picked.has(p.id)?picked.get(p.id):first[i]);const x=reel.scrollLeft;reel.innerHTML=pages.map((p,i)=>`<div class="card up wait" data-id="${p.id}" style="--i:${Math.min(i,8)}"><button type="button" class="pic" aria-label="放大「${p.id}」"><canvas width="702" height="936"></canvas></button><button type="button" class="sel" role="checkbox" aria-checked="${keep[i]}" aria-label="打包「${p.id}」"></button></div>`).join('');cards=[...reel.children];reel.scrollLeft=x;requestAnimationFrame(()=>setTimeout(()=>cards.forEach(c=>c.classList.remove('wait')),60))}near.disconnect();cards.forEach(c=>near.observe(c));label()};
$('every').onclick=()=>{if(!cards.length)deck();const on=keep.some(k=>!k);keep=keep.map(()=>on);cards.forEach((c,i)=>{picked.set(pages[i].id,on);c.querySelector('.sel').setAttribute('aria-checked',on)});label()};
const rio2=new IntersectionObserver(e=>{if(e[0].isIntersecting){rio2.disconnect();deck()}},{rootMargin:'300px'});rio2.observe($('studio'));
{const box=$('names'),now={style:mode.split('-')[0],cover:''};box?.addEventListener('click',e=>{const{k,v}=e.target.dataset;if(!k)return;now[k]=v;if(k=='style'&&now.cover=='all')now.cover='';box.querySelectorAll('[data-k]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.v==now[b.dataset.k]));box.classList.toggle('gone',now.cover=='all');mode=now.cover=='all'?'hidden':now.cover?`${now.style}-${now.cover}`:D.names=='name'?now.style:D.names;deck()})}
$('pack').onclick=async()=>{const b=$('pack'),files=[];if(!cards.length)deck();const on=pages.map((_,i)=>i).filter(i=>keep[i]);if(!on.length)return;b.disabled=true;for(const[n,i]of on.entries()){b.textContent=`${n+1} / ${on.length}`;files.push([`${n+1}_${pages[i].id}.png`,new Uint8Array(await(await full(i)).arrayBuffer())])}Posters.save(Posters.zip(files),`${tag()}_画报.zip`);b.disabled=false;b.textContent='已保存';setTimeout(label,2200)};
let down=null,moved=0;
reel.addEventListener('pointerdown',e=>{moved=0;if(e.pointerType=='mouse')down=[e.clientX,reel.scrollLeft]});
addEventListener('pointermove',e=>{if(down){const dx=e.clientX-down[0];moved=Math.max(moved,Math.abs(dx));if(moved>4)reel.classList.add('drag');reel.scrollLeft=down[1]-dx}});
addEventListener('pointerup',()=>{down=null;reel.classList.remove('drag')});
const tilt=(c,x,y)=>{const s=c.querySelector('canvas').style;s.setProperty('--rx',x);s.setProperty('--ry',y)};
reel.addEventListener('pointermove',e=>{const c=e.target.closest('.card');if(!c||calm||e.pointerType!='mouse')return;const b=c.getBoundingClientRect();tilt(c,((e.clientX-b.left)/b.width*2-1).toFixed(2),((e.clientY-b.top)/b.height*2-1).toFixed(2))});
reel.addEventListener('pointerout',e=>{const c=e.target.closest('.card');if(c)tilt(c,0,0)});

/* 放大查看：图片或视频 */
const box2=document.createElement('dialog');box2.id='view';document.body.append(box2);let url='';
const view=(blob,name,film)=>{URL.revokeObjectURL(url);url=URL.createObjectURL(blob);box2.innerHTML=film?`<video src="${url}" controls autoplay loop playsinline></video>`:`<img src="${url}" alt="画报">`;box2.insertAdjacentHTML('beforeend',`<div class="ctl"><button type="button" class="go" data-a="save">保存</button>${share(blob,name)?'<button type="button" class="go ghost" data-a="share">分享</button>':''}<button type="button" class="go ghost" data-a="close">关闭</button></div>`);if(film)quiet();
 box2.onclick=e=>{const a=e.target.dataset?.a;if(a=='save')Posters.save(blob,name);else if(a=='share')navigator.share({files:[new File([blob],name,{type:blob.type})]}).catch(()=>{});else if(a=='close'||e.target==box2)box2.close()};box2.showModal()};
const share=(blob,name)=>{try{return navigator.canShare?.({files:[new File([blob],name,{type:blob.type})]})}catch{return false}};
box2.addEventListener('close',()=>{const film=box2.querySelector('video');box2.innerHTML='';if(film&&sound.want&&sound.gain)play()});
reel.addEventListener('click',async e=>{const c=e.target.closest('.card');if(!c||moved>6)return;const i=cards.indexOf(c);if(e.target.classList.contains('sel')){picked.set(pages[i].id,keep[i]=!keep[i]);e.target.setAttribute('aria-checked',keep[i]);return label()}view(await full(i),`${tag()}_${pages[i].id}.png`)});
if(!Film.supported())$('film').remove();
else $('film').onclick=async()=>{const b=$('film');b.disabled=true;b.classList.add('busy');b.style.setProperty('--u',0);b.textContent='0%';if(!cards.length)deck();try{view(await Film.make(D,mode,chosen(),u=>{b.textContent=`${Math.round(u*100)}%`;b.style.setProperty('--u',u)}),`${tag()}.mp4`,true)}catch(e){b.title=e.message;b.textContent='没能生成';await new Promise(r=>setTimeout(r,2500))}b.disabled=false;b.classList.remove('busy');label()};

/* 提示与切换 */
const app=$('app'),tb=$('tip');
const show=(el,x,y)=>{tb.textContent=el.dataset.tip;const w=tb.offsetWidth,h=tb.offsetHeight;tb.style.transform=`translate(${Math.max(8,Math.min(x+16,innerWidth-w-8))}px,${y+22+h>innerHeight?y-h-14:y+22}px)`;tb.style.opacity=1};
const hide=()=>tb.style.opacity=0,hit=e=>{const el=e.target.closest?.('[data-tip]');el?show(el,e.clientX,e.clientY):hide()};
app.addEventListener('pointermove',hit,{passive:true});app.addEventListener('pointerdown',hit);app.addEventListener('pointerleave',hide);addEventListener('scroll',hide,{passive:true});
app.addEventListener('focusin',e=>{const el=e.target.closest('[data-tip]');if(el?.matches(':focus-visible')){const r=el.getBoundingClientRect();show(el,r.left+90,r.bottom-14)}});app.addEventListener('focusout',hide);
app.addEventListener('click',e=>{const b=e.target.closest('[data-seg] button');if(!b)return;[...b.parentElement.children].forEach(x=>x.setAttribute('aria-pressed',x==b));const f=$('friends');f.classList.add('wait');friends(b.dataset.val);f.offsetWidth;requestAnimationFrame(()=>f.classList.remove('wait'))});

/* 在 WeYear 应用里：页面自带窗口按钮与拖动区，没有系统标题栏 */
const chrome2=()=>{if($('win')||!window.pywebview?.api?.toggle)return;const api=window.pywebview.api,I=['M1 6h10','M1.5 1.5h9v9h-9z','M1 1l10 10M11 1L1 11'],N=['最小化','还原或最大化','关闭'];let big=innerWidth>=screen.width-2;
 const bar=document.createElement('div');bar.id='win';bar.innerHTML=I.map((d,i)=>`<button type="button" aria-label="${N[i]}"><svg viewBox="0 0 12 12"><path d="${d}"/></svg></button>`).join('');
 const grab=document.createElement('div');grab.id='grab';const drag=()=>grab.classList.toggle('pywebview-drag-region',!big);document.body.append(grab,bar);document.body.classList.add('framed');drag();
 addEventListener('resize',()=>{big=innerWidth>=screen.width-2;drag()});const flip=async()=>{big=await api.toggle();drag()};bar.children[0].onclick=()=>api.minimize();bar.children[1].onclick=flip;bar.children[2].onclick=()=>{document.body.style.transition='opacity .28s';document.body.style.opacity=0;setTimeout(()=>api.close(),260)};grab.ondblclick=flip;
 let t=0;const wake=()=>{bar.classList.remove('idle');clearTimeout(t);t=setTimeout(()=>bar.matches(':hover')||bar.classList.add('idle'),1800)};addEventListener('pointermove',wake,{passive:true});bar.addEventListener('focusin',wake);addEventListener('keydown',e=>{if(e.key=='Escape'&&big&&!box2.open)flip()});wake()};
chrome2();addEventListener('pywebviewready',chrome2);
}
