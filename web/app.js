'use strict';
const $=s=>document.querySelector(s);
const paths={
  law:'M5 3h10l4 4v14H5zM14 3v5h5M9 12h6M9 16h6',
  atlas:'M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3V5M9 2v17M15 5v17',
  search:'M18 18l4 4M19 11a8 8 0 1 1-16 0 8 8 0 1 1 16 0',
  x:'M6 6l12 12M18 6 6 18',up:'M5 15l7-7 7 7',
  stack:'M4 4h16v16H4zM8 9h8M8 13h8M8 17h4',
  ship:'M3 17l-1-5 10-4 10 4-2 5M6 10V5h12v5M10 5V2h4v3M12 8v8M2 20q2 2 5 0 2 2 5 0 2 2 5 0 2 2 5 0',
  globe:'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M2 12h20M12 2c-5 5-5 15 0 20 5-5 5-15 0-20',
  building:'M3 21h18M5 21V3h10v18M15 9h5v12M8 7h.1M12 7h.1M8 11h.1M12 11h.1M8 15h.1M12 15h.1M10 21v-3',
  bookmark:'M6 3h12q1 0 1 1v17l-7-5-7 5V4q0-1 1-1Z',
  sort:'M3 5h12M3 11h8M3 17h4M18 8v12m-4-4 4 4 4-4',
  filter:'M3 6h3m4 0h11M3 12h11m4 0h3M3 18h5m4 0h9M10 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M12 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  reset:'M3 4v6h6M3 10a9 9 0 1 1 .8 6',
  pin:'M12 22S4 14 4 9a8 8 0 0 1 16 0c0 5-8 13-8 13M15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  truck:'M2 17V5h13v12H9m-5 0H2m13-9h4l3 5v4h-2m-5 0h1M9 17.5a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M20 17.5a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
  calendar:'M4 5h16v16H4zM8 3v4m8-4v4M4 10h16M8 14h1m3 0h1m3 0h1M8 17h1m3 0h1',
  down:'M6 9l6 6 6-6',out:'M14 3h7v7m0-7L10 14M10 5H4v15h15v-6'
};
function icon(name){return `<i aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg></i>`}
document.querySelectorAll('[data-icon]').forEach(n=>n.outerHTML=icon(n.dataset.icon));
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safe=v=>{try{const u=new URL(v);if(u.protocol==='https:'&&!u.username&&!u.password)return esc(u.href)}catch{}return ''};
const uniq=a=>[...new Set(a.filter(Boolean))], today=()=>new Date(Date.now()+8*3600e3).toISOString().slice(0,10);
const defaults=()=>({phase:'',region:'',country:'',company:'',product:'',period:'',start:'',end:'',tag:''});
let data=[],catalog,tab='all',saved=false,sort=-1,limit=20,expand=false,allFirms=false,filter=defaults(),draft,marks=new Set(),tipTimer;
try{marks=new Set(JSON.parse(localStorage.getItem('cvr.saved')||'[]'))}catch{}
const mobile=matchMedia('(max-width:900px)');
const state=()=>$('#sheet').open?draft:filter;
function toast(t){clearTimeout(tipTimer);$('#toast').hidden=false;$('#toast').textContent=t;tipTimer=setTimeout(()=>$('#toast').hidden=true,1800)}
function includes(r,c){return r.companies.includes(c)}
function companyList(){
 const count=c=>data.filter(r=>includes(r,c)).length;
 const names=uniq([...Object.keys(catalog.china),...Object.keys(catalog.foreign),...data.flatMap(r=>r.companies)]);
 return names.sort((a,b)=>count(b)-count(a));
}
function results(f){
 const q=$('#search').value.trim().toLowerCase().split(/\s+/);
 const year=/^y\d{4}$/.test(f.period)?f.period.slice(1):'';
 const date=today(),start=+f.period?new Date(Date.parse(date)-(+f.period-1)*864e5).toISOString().slice(0,10):f.start;
 return data.filter(r=>
   (!saved||marks.has(r.id))&&(tab==='cn'?r.cn:tab==='world'?!r.cn:tab==='policy'?isPolicy(r):true)&&
   (!year||r.published.startsWith(year))&&(!f.phase||policyPhase(r)===f.phase)&&
   (!f.region||r.region===f.region)&&(!f.country||r.countries.includes(f.country))&&
   (!f.company||includes(r,f.company))&&(!f.product||r.products.includes(f.product))&&
   (!f.tag||r.tags.includes(f.tag))&&(!start||r.published>=start)&&(!f.end||r.published<=f.end)&&q.every(w=>r.search.includes(w))
 ).sort((a,b)=>sort*(a.published.localeCompare(b.published)));
}
function select(key,name,ico,list,f){
 return `<label class="field ${f[key]?'on':''}">${icon(ico)}<select aria-label="${name}" data-field="${key}"><option value="">${name}</option>${list.map(a=>{let [v,t]=Array.isArray(a)?a:[a,a];return `<option value="${esc(v)}" ${f[key]===v?'selected':''}>${esc(t)}</option>`}).join('')}</select>${icon('down')}</label>`
}
const periods=[['1','今天'],['7','近7天'],['30','近30天'],['90','近90天'],['365','近一年'],['custom','自定义日期']];
function panel(){
 const f=state(),regions=Object.keys(catalog.regions),countries=uniq([...data.filter(x=>!f.region||x.region===f.region).flatMap(x=>x.countries),...(f.region?catalog.regions[f.region]:Object.values(catalog.regions).join(' ')).split(' ')]);
 $('#fields').innerHTML=select('region','全部区域','globe',regions,f)+select('country','全部国家','pin',countries,f)+select('company','全部企业或机构','building',companyList(),f)+select('product','全部产品','truck',catalog.products,f)+select('period','全部时间','calendar',periods,f)+(f.period==='custom'?`<div class="dates"><label>从<input type="date" data-field="start" max="${f.end||today()}" value="${esc(f.start)}"></label><label>至<input type="date" data-field="end" min="${f.start}" max="${today()}" value="${esc(f.end)}"></label></div>`:'');
 let tags=uniq(['客户订单','车辆交付','产品上市','市场销量','海外建厂','政策法规','渠道拓展','充换电','售后服务',...catalog.events]);
 if(tab==='policy')tags=uniq(['排放标准','补贴','运输准入','关税','充换电','车辆融资','供应链',...tags]);
 if(!expand)tags=uniq([...tags.slice(0,9),f.tag]);
 $('#tags').innerHTML=tags.map(t=>`<button class="pill" data-choose="tag" data-value="${esc(t)}" aria-pressed="${t===f.tag}">${esc(t)}</button>`).join('')+`<button class="expand" id="expand">${expand?'收起':'更多标签'}${icon(expand?'up':'down')}</button>`;
 $('#apply').textContent=`查看 ${results(f).length} 条资讯`;
}
function tracker(){
 $('#tracker').hidden=tab!=='firm';
 if(tab!=='firm')return;
 const list=companyList(),core=Object.keys({...catalog.china,...catalog.foreign});
 const buttons=names=>names.map(c=>`<button class="pill" aria-pressed="${filter.company===c}" data-choose="company" data-value="${esc(c)}">${esc(c)} <small>${data.filter(r=>includes(r,c)).length}</small></button>`).join('');
 $('#tracker').innerHTML=`<div class="line"><h2>${esc(filter.company||'选择追踪企业')}</h2><button id="showfirms">${allFirms?'收起':'更多企业'}${icon(allFirms?'up':'down')}</button></div>`+
 [true,false].map(ch=>{let rows=list.filter(c=>(c in catalog.china)===ch&&(allFirms||core.includes(c)));return `<h3>${ch?'中国企业':'海外企业及机构'}</h3><div class="companies">${buttons(allFirms?rows:rows.slice(0,6))}</div>`}).join('')
}
function link(src,name){return `<a class="source" href="${safe(src.url)}" target="_blank" rel="noopener noreferrer" aria-label="查看${esc(src.name)}原文">${esc(name||src.name)}${icon('out')}</a>`}
function mark(r,label=false){return `<button class="mark" data-mark="${r.id}" aria-pressed="${marks.has(r.id)}" aria-label="${marks.has(r.id)?'取消收藏':'收藏'}">${icon('bookmark')}${label?(marks.has(r.id)?'已收藏':'收藏'):''}</button>`}
function chips(r){return `<div class="chipline">${[...r.products,...r.tags].map((t,i)=>`<button class="tag ${i<r.products.length?'product':''}" data-choose="${i<r.products.length?'product':'tag'}" data-value="${esc(t)}">${esc(t)}</button>`).join('')}</div>`}
function photo(r){return r.image?`<img class="photo" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" src="${r.local?'./thumbs/'+r.id+'.webp':safe(r.image)}">`:''}
function summary(r){return `<p class="summary">${esc(r.summary).replace(/(?:约|超(?:过)?|近)?\d[\d,]*(?:\.\d+)?\s*(?:%|％|(?:亿|万|千)?(?:辆|台|座|个|套|家|欧元|美元|英镑|元|平方米|公里|公斤|千瓦时|千瓦|兆瓦|票|kW(?:h)?|MW|吨)|万|亿)/gi,'<strong>$&</strong>')}</p>`}
function card(r){
 const name=r.companies[0],location=r.countries.join('、')||r.region;
 return `<article class="card">
 <div class="line"><div class="meta">${insights[r.id]?.level?`<span class="grade grade-${insights[r.id].level}" title="${levels[insights[r.id].level]}">${insights[r.id].level}</span>`:''}<span class="country">${icon('pin')}${esc(location)}</span>${name?`<span class="dot"></span><button data-company="${esc(name)}" class="firm">${esc(name)}</button>`:''}<span class="dot"></span><time datetime="${r.published}" title="新闻发布日期">${r.published}</time></div>${mark(r)}</div>
 ${policyNote(r)}<div class="content ${r.image?'withphoto':''}" data-id="${r.id}">${photo(r)}<div><h2><button>${esc(r.title)}</button></h2><p class="leadText">${esc(r.summary.match(/^[^。！？]+[。！？]?/)?.[0]||r.summary)}</p></div></div>
 <div class="foot">${chips(r)}${link(r.source)}</div></article>`
}
const levels={A:'重大产业事件',B:'重要经营动态',C:'一般行业资讯'};
let industry,insights={},returnHash='',readerEntry=false;
function metrics(note){
 if(!note?.metrics?.length)return '';
 return '<dl class="facts" aria-label="核心数据">'+note.metrics.map(m=>
  `<div><dt>${esc(m.label)}</dt><dd>${esc(m.value)}</dd></div>`).join('')+'</dl>';
}
function assessment(note){
 if(!note?.points?.length||note.level==='C')return '';
 return `<section class="judgement" aria-labelledby="insight-title">
  <h3 id="insight-title">产业影响与竞争研判<small>AI 研判</small></h3>
  <p class="thesis">${esc(note.reason)}</p>
  ${note.points.map(p=>`<p><b>${esc(p.kind)}</b>${esc(p.text)}</p>`).join('')}
  <details><summary>查看判断依据</summary>${note.points.map(p=>
   `<p><b>${esc(p.kind)}</b>${esc(p.basis)}</p>`).join('')}</details>
 </section>`;
}
function tracking(row,note){
 if(!note)return '';
 const open=[],updates=[];
 function jump(r,label,confirmed){
  updates.push(`<li><button data-story="${esc(r.id)}"><span>${esc(label)} · ${esc(r.published)}</span>${esc(r.title)}</button>
    ${confirmed?`<p>${esc(confirmed)}</p>`:''}</li>`);
 }
 const history=[];
 for(const later of data){
  for(const l of insights[later.id]?.links||[]){
   if(l.newsId===row.id)history.push({later,...l});
  }
 }
 for(const c of note.checks||[]){
  const events=history.filter(l=>l.checkId===c.id);
  for(const l of events)jump(l.later,c.subject+' · '+l.status,l.basis);
  if(!events.some(l=>['已核实','已终止'].includes(l.status))){
   open.push(`<li><p><b>${esc(c.subject)}</b>${esc(c.question)}</p><p class="how">核查方式　${esc(c.verify)}</p></li>`);
  }
 }
 for(const l of note.links||[]){
  const earlier=data.find(x=>x.id===l.newsId);
  const c=insights[l.newsId]?.checks?.find(x=>x.id===l.checkId);
  if(earlier&&c)jump(earlier,'前序报道 · '+c.subject);
 }
 const section=(title,style,items)=>items.length?
  `<section class="${style}"><h3>${title}</h3><ol>${items.join('')}</ol></section>`:'';
 return section('后续核查事项','checks',open)+section('关联进展','progress',updates);
}
function detail(r){
 if(!r)return;
 const d=$('#details'), note=insights[r.id], context=readingContext(r);
 const grade=note&&levels[note.level]?`<span class="importance">${esc(note.level)} 类 · ${esc(levels[note.level])}</span>`:'';
 const first=!d.open;
 if(first)readerEntry=false;
 if(first && !/^#(?:policy\/)?news\//.test(location.hash)){
  try{history.pushState({reader:true},'',location.href);readerEntry=true}catch{}
 }
 if(first)returnHash=location.hash.replace(/^#(?:policy\/)?news\/[a-z0-9-]+$/i,tab==='policy'?'#policy/news':'');
 d.innerHTML=`<div class="reader"><div class="line">${pager(context)}<button class="exit" id="exit" aria-label="关闭">返回${icon('x')}</button></div>
 ${chips(r)}<h2>${esc(r.title)}</h2><div class="record">${grade}<span>${r.source.published?'首次报道':'新闻发布'}　${r.published}</span><span>事件日期　${r.eventDate||'未确认'}</span></div>
 ${policyNote(r)}<div class="record"><span>${esc([r.region,...r.countries].join(' · '))}</span><span>${esc(r.companies.join('、'))}</span></div>
 ${photo(r)}${metrics(note)}
 <section class="report"><h3>新闻摘要</h3>${summary(r)}</section>
 ${assessment(note)}${tracking(r,note)}${storyArchives(r)}
 <div class="sources"><div>${link(r.source,(r.source.official?'一手来源 · ':'原文 · ')+r.source.name+(r.source.published?' · '+r.source.published:''))}${(r.documents||[]).map(z=>link(z,(z.official?'核对文件 · ':'参考报道 · ')+z.name)).join('')}${(r.related||[]).map(z=>link(z,'相关来源 · '+z.name)).join('')}${r.image?link({url:r.image,name:'配图出处'}):''}</div>${mark(r,true)}</div></div>${readingList(context)}`;
 if(first)d.showModal();
 const deep=(tab==='policy'&&lawMode==='news'&&isPolicy(r)?'policy/news/':'news/')+r.id;
 try{history.replaceState(history.state,'',location.pathname+location.search+'#'+deep)}catch{}
 d.scrollTop=0;
 const current=d.querySelector('.readingList [aria-current]');
 if(current)current.parentElement.scrollTop=Math.max(0,current.offsetTop-current.parentElement.clientHeight/3);
 $('#exit').focus({preventScroll:true});
}
function showLinkedStory(){
 const match=location.hash.match(/^#(policy\/)?news\/([a-z0-9-]+)$/i);
 if(!match||!catalog||$('#details').open)return;
 const row=data.find(item=>item.id===match[2]&&(!match[1]||isPolicy(item)));
 if(row)detail(row);
}
$('#details').addEventListener('close',()=>{
 if(!$('#details').open&&/^#(?:policy\/)?news\//.test(location.hash)){
  if(readerEntry && history.state?.reader){readerEntry=false;history.back();return}
  try{history.replaceState(null,'',location.pathname+location.search+returnHash)}catch{}
 }
});
function render(reset=true){
 if(!catalog)return;
 if(reset)limit=20;
 document.querySelectorAll('[data-tab]').forEach(n=>n.setAttribute('aria-pressed',n.dataset.tab===tab&&!saved));
 const group=['cn','world','firm'].includes(tab)?'all':tab==='project'?'map':tab;
 document.querySelectorAll('nav [data-tab]').forEach(n=>n.setAttribute('aria-pressed',n.dataset.tab===group&&!saved));
 $('#newsTabs').hidden=tab==='policy'||saved;
 $('#siteSearch').hidden=globalSearch()||!$('#search').value.trim();
 $('#saved').setAttribute('aria-pressed',saved);$('#clear').hidden=!$('#search').value;
 $('#sort span').textContent=sort===-1?'最新发布':'最早发布';
 $('#sort svg').style.transform=sort===-1?'':'scaleY(-1)';
 let fields=Object.entries(filter).filter(([k,v])=>v&&k!=='start'&&k!=='end');
 $('#filters b').textContent=fields.length||'';
 $('#active').innerHTML=fields.map(([k,t])=>`<button class="pill" data-remove="${k}">${esc(k!=='period'?t:t==='custom'?(filter.start||'不限')+' 至 '+(filter.end||'不限'):periods.find(([id])=>t===id)[1])}${icon('x')}</button>`).join('');
 const archive=['company','project','channels'].includes(tab);
 $('#research').hidden=!archive;
 const special=archive||tab==='map'||(tab==='policy'&&lawMode==='guide');
 $('.layout').classList.toggle('wide',special);
 $('#right').hidden=$('#newsView').hidden=special;
 $('#geography').hidden=tab!=='map';
 $('#policies').hidden=tab!=='policy';
 const label=globalSearch()?'搜索新闻、企业、项目、渠道或法规':tab==='map'?'搜索车企、城市、合作方或车型':special?'搜索国家、法规或车型':'搜索企业、国家或关键词';
 $('#search').placeholder=label;$('#search').setAttribute('aria-label',label);
 if(archive){drawResearch();return}
 if(tab==='map'){drawAtlas();return}
 showHighlights();
 if(tab==='policy')drawPolicies();
 if(special)return;
 tracker();panel();
 const rows=results(filter);
 const visible=drawCross(rows.length);
 drawCoverage();
 drawStories(rows,visible);
}
function topFeed(){window.scrollTo({top:Math.min(scrollY,$('header').offsetHeight)})}
function switchView(mode,fav=false,options={}){
 const url=location.pathname+location.search+(fav?'#saved':mode==='all'?'':mode==='policy'&&options.news?'#policy/news':'#'+mode);
 if(url!==location.pathname+location.search+location.hash)try{history.pushState(null,'',url)}catch{}
 route();
 if(options.filters){Object.assign(filter,options.filters);render()}
 topFeed();
}
function change(f,k,v){
 f[k]=v;
 if(k==='region')f.country='';
 if(k==='period')f.start=f.end='';
 if($('#sheet').open)panel();else {render();topFeed()}
}
function closeSheet(){if($('#sheet').open)$('#sheet').close();$('#right').append($('#panel'));draft=null}
document.addEventListener('click',event=>{
 const n=event.target.closest('button,[data-id],dialog');if(!n||!catalog)return;
 const d=n.dataset;
 if(d.density) {
  density=d.density;
  try {localStorage.setItem('cvr.density',density)} catch {}
  render(false);return
 }
 if(d.searchGroup){searchScope=d.searchGroup;syncSearch();render();topFeed();return}
 if(d.period!==undefined){pickPeriod(d.period);return}
 if(d.directoryReset){$('#search').value='';setHash('channels');render();return}
 if(d.tab){switchView(d.tab);return}
 if(d.law){switchView('policy',false,{news:d.law==='news'});return}
 if(n.id==='allPlants'||n.id==='clearMap'||n.id==='resetPolicy'){switchView(tab,false,{news:lawMode==='news'});return}
 if(n.id==='homeMap'){view={x:324,y:130,z:1};drawPins();return}
 if(n.id==='zoomIn'||n.id==='zoomOut'){zoomBy(n.id==='zoomIn'?1.8:1/1.8);return}
 if(d.factory){pickPlant(d.factory,true);return}
 if(d.guide){switchView('policy');legal=d.guide;compare='';syncGuide();render();return}
 if(d.reports){switchView('policy',false,{news:true,filters:{country:d.reports}});return}
 if(d.brand){switchView('cn',false,{filters:{company:d.brand,country:d.market}});return}
 if(d.scope){fac.mode=fac.mode===d.scope?'':d.scope;redrawPlants();return}
 if(n.id==='resetGuides'){switchView('policy');return}
 if(d.company){switchView('firm');change(filter,'company',d.company);return}
 if(d.choose){if($('#details').open){$('#details').close();if(['company','channels','project'].includes(tab))switchView('all')}const f=state();change(f,d.choose,f[d.choose]===d.value?'':d.value);return}
 if(d.remove){change(filter,d.remove,'');return}
 if(d.story||d.reader){detail(data.find(r=>r.id===(d.story||d.reader)));return}
 if(d.mark){
   if(marks.has(d.mark))marks.delete(d.mark);else marks.add(d.mark);
   try{localStorage.setItem('cvr.saved',JSON.stringify([...marks]))}catch{toast('本次收藏仅在当前页面有效')}
   if($('#details').open){
    n.outerHTML=mark(data.find(r=>r.id===d.mark),true);
    $('#details .mark').focus({preventScroll:true});
   }else toast(marks.has(d.mark)?'已添加到我的收藏':'已取消收藏');
   if(!['company','channels','project'].includes(tab))render(false);return
 }
 const row=n.closest('[data-id]');
 if(row){detail(data.find(r=>r.id===row.dataset.id));return}
 switch(n.id){
  case 'saved':switchView('all',!saved);break;
  case 'clearall':switchView('all');break;
  case 'clear':$('#search').value='';searchChanged();$('#search').focus();break;
  case 'siteSearch':runGlobalSearch();break;
  case 'distribution':coverageOpen=!coverageOpen;drawCoverage();break;
  case 'sort':sort*=-1;render();break;
  case 'showfirms':allFirms=!allFirms;tracker();break;
  case 'more':limit+=20;render(false);break;
  case 'filters':draft={...filter};$('#sheet').append($('#panel'));$('#sheet').showModal();panel();break;
  case 'close':closeSheet();break;
  case 'apply':filter={...draft};closeSheet();render();topFeed();break;
  case 'reset':if($('#sheet').open){draft=defaults();panel()}else{filter=defaults();render();topFeed()}break;
  case 'expand':expand=!expand;panel();break;
  case 'exit':$('#details').close();break;
  case 'up':window.scrollTo(0,0);break;
  case 'sheet':case 'details':if(event.target===n){const b=n.getBoundingClientRect();if(event.clientX<b.left||event.clientX>b.right||event.clientY<b.top||event.clientY>b.bottom)n.id==='sheet'?closeSheet():n.close()}break;
 }
});
$('#sheet').addEventListener('cancel',e=>{e.preventDefault();closeSheet()});
mobile.addEventListener('change',()=>{if(!mobile.matches&&$('#sheet').open)closeSheet()});
$('#fields').addEventListener('change',e=>{if(e.target.dataset.field)change(state(),e.target.dataset.field,e.target.value)});
function searchChanged(){
 if(globalSearch()){searchScope='all';syncSearch()}
 if(tab==='project'){
  const query=$('#search').value;
  switchView('map');$('#search').value=query;redrawPlants();
 }else if(tab==='map')redrawPlants();
 else {if(tab==='policy'&&lawMode==='guide'){compare='';setHash('policy')}render()}
}
$('#search').addEventListener('input',searchChanged);
$('#search').addEventListener('keydown',e=>{
 if(e.key==='Enter'&&!e.isComposing) {e.preventDefault();runGlobalSearch()}
});
document.addEventListener('keydown',e=>{
 if(!$('#details').open||e.altKey||e.ctrlKey||e.metaKey||e.isComposing)return;
 const key={'ArrowLeft':'first','ArrowRight':'last'}[e.key];
 if(!key)return;
 const button=$('#details .turns button:'+key+'-child');
 if(button&&!button.disabled){e.preventDefault();button.click()}
});
document.addEventListener('error',e=>{if(e.target.matches?.('img.photo')){e.target.closest('.content')?.classList.remove('withphoto');e.target.remove()}},true);
addEventListener('scroll',()=>$('#up').hidden=scrollY<700,{passive:true});
// Links to the independent views work in both hosted and downloaded editions.
function route(){
 const [key,detail,other]=location.hash.slice(1).split('?')[0].split('/');
 lawMode=detail==='news'?'news':'guide';
 legal=decode(detail)||'';compare=decode(other)||'';
 fac={brand:'',country:'',mode:'',product:'',status:''};chosen=key==='map'?detail||'':'';
 saved=key==='saved';
 tab=['cn','world','firm','policy','map','company','project','channels'].includes(key)?key:'all';
 filter=defaults();sort=-1;allFirms=false;$('#search').value='';mapKey='';
 coverageOpen=false;searchScope='all';
 if(key==='find'){
  const params=new URLSearchParams(location.hash.slice(location.hash.indexOf('?')+1));
  $('#search').value=(params.get('q')||'').slice(0,100);
  searchScope=params.get('scope')||'all';
 }
 if($('#details').open)$('#details').close();
 if($('#sheet').open)closeSheet();
 render();showLinkedStory();
}
function positionArchive(){
 const row=$('#research [aria-expanded="true"]');
 if(tab==='channels'&&row&&row.getBoundingClientRect().bottom>innerHeight-135)row.scrollIntoView({block:'center'});
 else window.scrollTo(0,0);
}
addEventListener('hashchange',event=>{
 const from=new URL(event.oldURL).hash;
 if(/^#(?:policy\/)?news\//.test(from) && location.hash===returnHash && !/^#(?:policy\/)?news\//.test(location.hash)){
  if($('#details').open)$('#details').close();
  return
 }
 route();positionArchive()
});
$('#research').addEventListener('click',e=>{
 const anchor=e.target.closest('a.channelRow');
 if(!anchor||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
 e.preventDefault();
 const id=anchor.parentElement.id;
 setHash(anchor.hash.slice(1));drawResearch();
 const row=document.getElementById(id);
 row.firstElementChild.focus({preventScroll:true});
 if(row.getBoundingClientRect().bottom>innerHeight||row.getBoundingClientRect().top<60)
  row.scrollIntoView({block:'center'});
});
$('#research').addEventListener('change',researchChange);
const isPolicy=r=>r.tags.some(t=>['政策法规','补贴','关税','排放标准','运输准入'].includes(t));
function policyPhase(r){
 return r.policy?.phase||({'7d99c0cda8eb62bc':'委员会通过谈判立场','d6b0db06048f42b5':'议会通过谈判立场'})[r.id]||'';
}
function policyNote(r){
 if(!isPolicy(r))return '';
 const phase=policyPhase(r),date=r.policy?.effective;
 return '<div class="policyLine"><b>'+icon('law')+esc(phase||'阶段待核实')+'</b>'+
  (date?'<span>实施日 '+esc(date)+'</span>':'<span>发布时进展</span>')+'</div>';
}
const choose=(key,value,on,label)=>'<button class="pill" data-choose="'+key+'" data-value="'+esc(value)+'" aria-pressed="'+on+'">'+esc(label||value)+'</button>';
let book,fac,chosen,legal,compare,lawMode;
const decode=v=>{try{return decodeURIComponent(v||'')}catch{return ''}};
const queryParts=()=>$('#search').value.trim().toLowerCase().split(/\s+/);
const matches=(r,q)=>q.every(term=>r.includes(term));
function setHash(part){try{history.replaceState(null,'',location.pathname+location.search+'#'+part)}catch{}}
function syncGuide(){setHash('policy/'+encodeURIComponent(legal)+(compare?'/'+encodeURIComponent(compare):''))}
function drawPolicies(){
 document.querySelectorAll('[data-law]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.law===lawMode));
 $('#policies').classList.toggle('card',lawMode==='news');
 if(lawMode==='guide'){drawGuide();return}
 const all=data.filter(isPolicy),topics=['排放标准','补贴','运输准入','充换电','车辆融资','关税','供应链'].filter(t=>all.some(r=>r.tags.includes(t)));
 $('#legalBook').innerHTML='<p>政策阶段反映原文发布时的进展。<button id="resetPolicy">重置筛选</button></p>'+
 '<div class="policyTopics">'+choose('tag','',!filter.tag,'全部主题')+topics.map(t=>choose('tag',t,filter.tag===t)).join('')+'</div>'+
 '<div class="policyFields">'+select('country','全部市场','pin',uniq([filter.country,...all.filter(r=>!filter.region||filter.region===r.region).flatMap(r=>r.countries)]),filter)+select('product','全部产品','truck',uniq(all.flatMap(r=>r.products)),filter)+select('phase','全部阶段','law',uniq(all.map(policyPhase)),filter)+'</div>';
}
const stage=$('#mapView'),pins=$('#pins'),clamp=(n,a,b)=>Math.max(a,Math.min(n,b));
let points=[],mapKey='',view={x:324,y:130,z:1},drag=null;
const project=p=>({...p,x:324+p.lon*1.8,y:150-p.lat*1.8});
const dimensions=()=>{const w=stage.clientWidth,h=stage.clientHeight;return {w,h,unit:Math.min(w/648,h/260)}};
function focusMap(list,max=9){
 const {w,h,unit}=dimensions();
 if(!unit||!list.length){view={x:324,y:130,z:1};return}
 const xs=list.map(e=>e.x),ys=list.map(e=>e.y),x1=Math.min(...xs),x2=Math.max(...xs),y1=Math.min(...ys),y2=Math.max(...ys);
 const z=clamp(Math.min((w-85)/Math.max(x2-x1,1),(h-80)/Math.max(y2-y1,1))/unit,1,max);
 view={x:(x1+x2)/2,y:(y1+y2)/2,z};
}
function zoomBy(factor){
 view.z=clamp(view.z*factor,1,24);drawPins();
}
function drawPins(){
 if($('#geography').hidden)return;
 const {w,h,unit}=dimensions();if(!unit)return;
 const scale=unit*view.z;
 for(const [axis,extent,size] of [['x',648,w],['y',260,h]]){
  const edge=Math.min(extent/2,size/scale/2);
  view[axis]=clamp(view[axis],edge,extent-edge)
 }
 const tx=w/2-view.x*scale,ty=h/2-view.y*scale;
 $('#land').style.transform='translate('+tx+'px,'+ty+'px) scale('+scale+')';
 stage.classList.toggle('zoomed',view.z>1);
 $('#zoomOut').disabled=view.z<=1;$('#zoomIn').disabled=view.z>=24;
 // Cluster in pixels so adjacent countries stay selectable on narrow displays.
 const groups=[];
 const dist=w<550?28:31;
 for(const p of points){
  const x=p.x*scale+tx,y=p.y*scale+ty;
  if(x<-10||x>w+10||y<-10||y>h+10)continue;
  const g=groups.find(a=>Math.hypot(x-a.x,y-a.y)<dist);
  if(g){
   g.list.push(p); g.x+=(x-g.x)/g.list.length;g.y+=(y-g.y)/g.list.length;
  }else groups.push({x,y,list:[p]});
 }
 const fragment=document.createDocumentFragment(),boxes=groups.map(g=>[g.x-14,g.y-14,g.x+14,g.y+14]);
 const blocked=(x,y,r,b)=>x<2||r>w-2||y<0||b>h||(r>w-46&&y<130)||boxes.some(t=>x<t[2]&&r>t[0]&&y<t[3]&&b>t[1]);
 groups.sort((a,b)=>Number(b.list.some(p=>p.id===chosen))-Number(a.list.some(p=>p.id===chosen)));
 for(const {x,y,list} of groups){
  const many=list.length>1,first=list[0],current=list.some(p=>p.id===chosen);
  const name=first.brand+' · '+first.city.split(/[（(]/)[0];
  const el=document.createElement('button');
  el.className='pin '+(many?'cluster':tone(first))+(current?' current':'');
  el.style.left=x+'px';el.style.top=y+'px';
  const hint=many?('展开 '+list.length+' 个项目 · '+list.map(e=>e.brand+e.city).join('、')):name+' · '+first.site;
  el.title=hint;el.setAttribute('aria-label',hint);el.setAttribute('aria-pressed',current);
  el.innerHTML='<b>'+(many?list.length:'')+'</b>';
  if(many){
   el.onclick=()=>{
    focusMap(list,24);
    groupIds=list.map(p=>p.id);
    pickPlant(current?chosen:first.id,false);
   };
  }else{
   el.onclick=()=>{groupIds=[];pickPlant(first.id,false)};
   const label=current||view.z>3?name:first.country,lw=label.length*13+10;
   for(const [left,top] of [[x+11,y-10],[x-lw-11,y-10],[x-lw/2,y+13],[x-lw/2,y-33]]){
    if(blocked(left,top,left+lw,top+20))continue;
    boxes.push([left,top,left+lw,top+20]);
    const tag=document.createElement('span');tag.textContent=label;
    tag.style.left=(left-x+16)+'px';tag.style.top=(top-y+16)+'px';el.append(tag);break;
   }
  }
  fragment.append(el);
 }
 pins.replaceChildren(fragment);
}
stage.addEventListener('pointerdown',e=>{
 if(e.target.closest('button')||view.z<=1||!e.isPrimary)return;
 stage.setPointerCapture(e.pointerId);drag={id:e.pointerId,x:e.clientX,y:e.clientY,a:view.x,b:view.y};
});
stage.addEventListener('pointermove',e=>{
 if(!drag||e.pointerId!==drag.id)return;
 const s=dimensions().unit*view.z;
 view.x=drag.a-(e.clientX-drag.x)/s;view.y=drag.b-(e.clientY-drag.y)/s;
 drawPins();
});
stage.addEventListener('lostpointercapture',()=>drag=null);
stage.addEventListener('pointercancel',()=>drag=null);
if(window.ResizeObserver)new ResizeObserver(()=>drawPins()).observe(stage);
const methods=p=>p.lines?p.lines.map(x=>x.mode):[p.mode];
const methodLabel=p=>methods(p).join(' / ');
const isKD=p=>methods(p).some(x=>['KD','CKD','SKD'].includes(x));
function matchesLine(p){
 const lines=p.lines||[{mode:p.mode,products:p.products}];
 return lines.some(l=>(!fac.product||l.products.includes(fac.product))&&
  (!fac.mode||(fac.mode==='allKD'?['KD','CKD','SKD'].includes(l.mode):fac.mode===l.mode)));
}
const tone=p=>['历史投产','已停产'].includes(p.status)?'past':p.status!=='投产'?'plan':isKD(p)?'kd':'base';
const markStatus=p=>p.status==='投产'?'已投产':p.status;
const localeSort=(a,b)=>a.localeCompare(b,'zh-CN');
const stamps=(day=book.reviewed)=>'<span class="checkedAt">资料核对 '+esc(day)+'</span>';
let groupIds=[];
function detailsFor(p,nearby=[]){
 // Link projects only when the manufacturer confirms a shared facility.
 const shared=p.facilityId?points.filter(x=>x.facilityId===p.facilityId):[];
 if(nearby.length<2&&shared.length>1)nearby=shared;
 const sameSite=shared.length>1&&nearby.every(x=>x.facilityId===p.facilityId);
 const sources=p.sources.map(s=>link(s)).join('');
 const law=book.laws.some(x=>x.country===p.country);
 const related=data.filter(r=>r.cn&&r.countries.includes(p.country)&&r.companies.includes(p.brand));
 $('#plantDetail').innerHTML=`
  ${sameSite?'<div class="caption">同一工厂代工，点选品牌查看项目</div>':''}
  ${nearby.length>1?'<div class="nearby">'+nearby.map(b=>'<button class="pill" data-near="'+b.id+'" aria-pressed="'+(b.id===p.id)+'">'+esc(sameSite?b.brand:b.brand+' · '+b.city)+'</button>').join('')+'</div>':''}
  <div class="plantMeta"><span>${icon('pin')}${esc(p.country)} · ${esc(p.city)}</span><b class="badge ${tone(p)}">${esc(markStatus(p))}</b></div>
  <h3>${esc(p.site.startsWith(p.brand)?p.site:p.brand+' · '+p.site)}</h3>
  <dl><dt>生产方式</dt><dd><strong>${esc(methodLabel(p))}</strong> · ${esc(p.products.join('、'))}</dd>
  <dt>合作与分工</dt><dd>${esc(p.partner)}</dd><dt>本地产品</dt><dd>${esc(p.models)}</dd></dl>
  <p class="milestone">${esc(p.milestone)}</p>
  <div class="proof">${sources}</div>
  <div class="connections"><a class="openFile" href="#project/${p.id}">查看项目档案 →</a>${law?'<button data-guide="'+esc(p.country)+'">'+icon('law')+esc(p.country)+'法规</button>':''}
  ${related.length?'<button data-brand="'+esc(p.brand)+'" data-market="'+esc(p.country)+'">企业在当地的动态 · '+related.length+'</button>':''}</div>`;
}
function pickPlant(id,locate){
 const p=points.find(x=>x.id===id);if(!p)return;
 chosen=id;
 if(locate){groupIds=[];focusMap([p],5)}
 setHash('map/'+p.id);
 drawPins();
 detailsFor(p,points.filter(t=>groupIds.includes(t.id)));
 document.querySelectorAll('[data-factory]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.factory===id));
 if(locate)$('#workbench').scrollIntoView({block:'start'});
}
function redrawPlants(){groupIds=[];chosen='';mapKey='';setHash('map');render()}
function drawAtlas(){
 if(!book){$('#workbench').hidden=true;$('#directory').innerHTML=missingBook;return}
 const all=book.plants,q=queryParts();
 const items=all.filter(p=>(!fac.brand||fac.brand===p.brand)&&(!fac.country||fac.country===p.country)&&
  matchesLine(p)&&(!fac.status||fac.status===p.status)&&
  matches([p.brand,catalog.china[p.brand],p.country,p.city,p.site,methodLabel(p),p.partner,p.models,p.milestone,p.products.join(' '),p.country==='印度尼西亚'?'印尼':'',p.status].join(' ').toLowerCase(),q));
 points=items.map(project);
 const keys=k=>uniq(all.map(p=>p[k])).sort(localeSort);
 const count=k=>uniq(items.map(p=>p[k])).length;
 const kdCount=items.filter(isKD).length;
 $('#atlasStats').innerHTML=`<span><strong>${items.length}</strong> 个项目</span><span><strong>${count('brand')}</strong> 家车企</span><span><strong>${count('country')}</strong> 个国家</span><span><strong>${kdCount}</strong> 个 KD 项目</span>${stamps(book.plantsReviewed||book.reviewed)}`;
 $('#atlasFields').innerHTML=select('brand','全部车企','building',keys('brand'),fac)+
  select('country','全部国家','pin',keys('country'),fac)+
  select('product','全部产品','truck',uniq(all.flatMap(x=>x.products)),fac)+
  select('mode','生产方式','filter',[['allKD','全部 KD'],...uniq(all.flatMap(methods)).sort(localeSort).map(m=>[m,m==='KD'?'KD（未细分）':m])],fac)+
  select('status','项目进度','calendar',keys('status').map(t=>[t,t==='投产'?'已投产':t]),fac);
 $('#workbench').hidden=!items.length;
 if(!items.length){
  $('#directory').innerHTML='<div class="state"><strong>没有匹配的基地</strong><p>可更换车型或清除筛选后再试。</p><button id="allPlants">查看所有基地</button></div>';return
 }
 const key=JSON.stringify([fac,q]);
 if(key!==mapKey){
  mapKey=key;groupIds=[];
  const deep=items.find(p=>p.id===chosen);
  if(deep)focusMap([project(deep)],4);
  else if(fac.country||points.length<8)focusMap(points,5);
  else view={x:324,y:130,z:1};
 }
 const p=items.find(x=>x.id===chosen)||items[0];
 chosen=p.id;drawPins();detailsFor(p,points.filter(t=>groupIds.includes(t.id)));
 $('#directory').innerHTML=`<div class="placeHead"><h3>基地名录</h3><button data-scope="allKD" aria-pressed="${fac.mode==='allKD'}">${fac.mode==='allKD'?'查看全部方式':'只看 KD 项目'}</button></div>
  <div class="directoryRows"><div class="directoryRow colNames"><span>车企与地点</span><span>工厂或项目</span><span>产品</span><span>生产方式</span><span>进度</span></div>
  ${items.map(b=>`<button data-factory="${b.id}" class="directoryRow" aria-pressed="${b.id===chosen}">
  <span><strong>${esc(b.brand)}</strong> · ${esc(b.country)}<small>${esc(b.city)}</small></span>
  <span>${esc(b.site)}</span><span>${esc(b.products.join(' / '))}</span>
  <span class="method">${esc(methodLabel(b))}</span><span class="badge ${tone(b)}">${esc(markStatus(b))}</span></button>`).join('')}</div>
  <div class="methodNote"><strong>统计口径</strong>　仅收录有公开制造或装配证据的项目。同一工厂为多个车企代工时，按车企分列项目。CKD 为全散件组装，SKD 为半散件组装，KD 表示来源未细分。仅确认本地组装的项目单列。已投产表示有投产记录，当前开工率请以企业披露为准。历史投产项目缺少近期生产信息。停产项目单独标示。仅统计已收录项目，资料核对于 ${esc(book.plantsReviewed||book.reviewed)}。</div>`;
}
const missingBook='<div class="state">暂时无法读取资料，请刷新重试。</div>';
function drawGuide(){
 const target=$('#legalBook');
 if(!book){target.innerHTML=missingBook;return}
 const q=queryParts();
 const choices=book.laws.filter(x=>matches([x.country,x.focus,x.action,...x.topics.map(t=>t.title+' '+t.text)].join(' ').toLowerCase(),q));
 if(!choices.length){target.innerHTML='<div class="state"><strong>暂无相符的市场指南</strong><p>可按国家、车型或规则内容查找。</p><button id="resetGuides">查看全部指南</button></div>';return}
 const main=choices.find(x=>x.country===legal)||choices[0];
 legal=main.country;
 if(legal===compare||!book.laws.some(x=>x.country===compare))compare='';
 const second=book.laws.find(x=>x.country===compare);

 const profile=x=>{
  const reports=data.filter(r=>isPolicy(r)&&r.countries.includes(x.country));
  const factoryCount=book.plants.filter(p=>p.country===x.country).length;
  return `<section class="countryCard card">
   <div class="countryTop"><div class="line"><h3>${esc(x.country)}</h3><span>${x.topics.length} 项要点</span></div><p>${esc(x.focus)}</p></div>
   <div class="countryBody">${x.topics.map(t=>`<div class="lawItem"><h4>${esc(t.title)}</h4><p>${esc(t.text)}</p>${link(t)}</div>`).join('')}
   <div class="implication"><strong>车型与运营建议</strong><p>${esc(x.action)}</p></div>
   <div class="connections">${reports.length?'<button data-reports="'+esc(x.country)+'">'+icon('law')+'相关政策动态 · '+reports.length+'</button>':''}
   ${factoryCount?'<button data-marketmap="'+esc(x.country)+'">'+icon('atlas')+'当地制造项目 · '+factoryCount+'</button>':''}</div></div>
  </section>`;
 };
 target.innerHTML=`<div class="guideTools">
  ${select('legal','选择市场','globe',choices.map(x=>x.country),{legal})}
  ${select('compare','添加对比市场','stack',book.laws.map(x=>x.country).filter(v=>v!==legal),{compare})}
  <div class="guideCount">${choices.length} 个市场 · ${stamps()}</div>
 </div>
 <div class="guideContent ${second?'comparing':''}">
 <div class="countryIndex">${choices.map(x=>'<button data-guide="'+esc(x.country)+'" aria-pressed="'+(legal===x.country)+'">'+esc(x.country)+'</button>').join('')}</div>
 ${profile(main)}${second?profile(second):''}</div>
 <div class="methodNote">每条规则均附原文。城市限行按当地适用范围列示，实务中请按车型、注册日期和运营地区核对最新条文。国别指南按标注日期整理，后续进展见“政策动态”。</div>`;
}
$('#atlasFields').addEventListener('change',e=>{
 const f=e.target.dataset.field;if(!f)return;
 fac[f]=e.target.value;redrawPlants();
});
$('#plantDetail').addEventListener('click',e=>{
 const b=e.target.closest('[data-near]');if(!b)return;
 groupIds=[...$('#plantDetail').querySelectorAll('[data-near]')].map(n=>n.dataset.near);
 pickPlant(b.dataset.near,false);
});
$('#policies').addEventListener('change',e=>{
 const k=e.target.dataset.field,v=e.target.value;if(!k)return;
 if(k==='legal'||k==='compare'){
  if(k==='legal'){legal=v||book.laws[0].country;if(compare===legal)compare=''}
  else compare=v;
  syncGuide()
 }else filter[k]=v;
 render()
});
$('#policies').addEventListener('click',e=>{
 const b=e.target.closest('[data-marketmap]');if(!b)return;
 switchView('map');fac.country=b.dataset.marketmap;redrawPlants()
});
route();

async function load(){
 const get=async n=>{let r=await fetch('./data/'+n+'.json',{cache:'no-cache'});if(!r.ok)throw Error(r.status);return r.json()};
 try{
  const [c,news,atlas,reviews,dossiers]=await Promise.all([get('catalog'),get('news'),book||get('guides').catch(()=>null),get('insights').catch(()=>({})),get('industry').catch(()=>null)]);
  catalog=c;book=atlas;insights=reviews;industry=dossiers;
  periods.splice(5,periods.length-6,...uniq(news.items.map(r=>r.published.slice(0,4))).sort().reverse().map(y=>['y'+y,y+'年']));
  const aliases={...c.china,...c.foreign};
  data=news.items.filter(r=>/^[a-z0-9-]+$/i.test(r.id)&&r.published<=today()&&safe(r.source.url)).map(r=>({...r,cn:r.companies.some(x=>Object.hasOwn(c.china,x))||r.outbound===true,search:[r.title,r.summary,r.key,r.region,r.published,r.eventDate,...r.countries,...r.products,...r.companies,...r.companies.map(x=>aliases[x]),...r.tags,policyPhase(r),r.policy?.effective,r.source.name,...(r.documents||[]).map(z=>z.name),r.countries.includes('印度尼西亚')?'印尼':'',r.products.includes('VAN')?'厢式车 大VAN':''].join(' ').toLowerCase()}));
  const date=new Date(news.updatedAt),stamp=new Date(+date+28800000).toISOString().slice(0,16).replace('T',' ');
  $('#updated').textContent='更新于 '+stamp+' 北京时间';$('#updated').className='updated ready'+(Date.now()-date>864e5?' stale':'');
  render(false);showLinkedStory();if(tab==='channels'&&location.hash.startsWith('#channels/'))positionArchive();
 }catch(err){
  console.error(err);
  if(!data.length){$('#updated').textContent='数据读取失败';$('#list').innerHTML='<div class="state">无法读取资讯，请检查连接。<p>本地预览需启动 HTTP 服务。</p><button id="retry">重新加载</button></div>';$('#retry').onclick=load}
 }
}
load();
setInterval(()=>{if(!document.hidden&&!document.querySelector('dialog[open]'))load()},900000);

