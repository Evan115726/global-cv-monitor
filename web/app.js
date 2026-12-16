'use strict';
const $=s=>document.querySelector(s);
const paths={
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
const defaults=()=>({region:'',country:'',company:'',product:'',period:'',start:'',end:'',tag:''});
let data=[],catalog,tab='all',saved=false,sort=-1,limit=10,expand=false,allFirms=false,filter=defaults(),draft,marks=new Set(),tipTimer;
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
 const date=today(),start=+f.period?new Date(Date.parse(date)-(+f.period-1)*864e5).toISOString().slice(0,10):f.start;
 return data.filter(r=>
   (!saved||marks.has(r.id))&&(tab==='cn'?r.cn:tab==='world'?!r.cn:true)&&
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
 $('#fields').innerHTML=select('region','全部区域','globe',regions,f)+select('country','全部国家','pin',countries,f)+select('company','全部企业','building',companyList(),f)+select('product','全部产品','truck',catalog.products,f)+select('period','全部时间','calendar',periods,f)+(f.period==='custom'?`<div class="dates"><label>从<input type="date" data-field="start" max="${f.end||today()}" value="${esc(f.start)}"></label><label>至<input type="date" data-field="end" min="${f.start}" max="${today()}" value="${esc(f.end)}"></label></div>`:'');
 let tags=uniq(['客户订单','车辆交付','产品上市','市场销量','海外建厂','政策法规','渠道拓展','充换电','售后服务',...catalog.events]);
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
function summary(r){return `<p class="summary">${esc(r.summary).replace(/(?:约|超(?:过)?|近)?\d[\d,]*(?:\.\d+)?\s*(?:%|％|(?:亿|万|千)?(?:辆|台|座|个|套|家|欧元|美元|英镑|元|平方米|公里|千瓦时|千瓦|兆瓦|票|kW(?:h)?|MW|吨)|万|亿)/gi,'<strong>$&</strong>')}</p>`}
function card(r){
 const name=r.companies[0],location=r.countries.join('、')||r.region;
 return `<article class="card">
 <div class="line"><div class="meta"><span class="country">${icon('pin')}${esc(location)}</span>${name?`<span class="dot"></span><button data-company="${esc(name)}" class="firm">${esc(name)}</button>`:''}<span class="dot"></span><time datetime="${r.published}" title="新闻发布日期">${r.published}</time></div>${mark(r)}</div>
 <div class="content ${r.image?'withphoto':''}" data-id="${r.id}">${photo(r)}<div><h2><button>${esc(r.title)}</button></h2>${summary(r)}</div></div>
 <div class="foot">${chips(r)}${link(r.source)}</div></article>`
}
function detail(r){
 const d=$('#details');
 d.innerHTML=`<div class="line">${chips(r)}<button class="exit" id="exit" aria-label="关闭">${icon('x')}</button></div>
 <h2>${esc(r.title)}</h2><div class="record"><span>${r.source.published?'首次报道':'新闻发布'}　${r.published}</span><span>事件日期　${r.eventDate||'未确认'}</span></div>
 <div class="record"><span>${esc([r.region,...r.countries].join(' · '))}</span><span>${esc(r.companies.join('、'))}</span></div>
 ${photo(r)}${summary(r)}<div class="sources"><div>${link(r.source,(r.source.official?'一手来源 · ':'原文 · ')+r.source.name+(r.source.published?' · '+r.source.published:''))}${(r.related||[]).map(z=>link(z,'相关来源 · '+z.name)).join('')}${r.image?link({url:r.image,name:'配图出处'}):''}</div>${mark(r,true)}</div>`;
 if(!d.open)d.showModal();
}
function render(reset=true){
 if(!catalog)return;
 if(reset)limit=10;
 document.querySelectorAll('[data-tab]').forEach(n=>n.setAttribute('aria-pressed',n.dataset.tab===tab&&!saved));
 $('#saved').setAttribute('aria-pressed',saved);$('#clear').hidden=!$('#search').value;
 $('#sort span').textContent=sort===-1?'最新发布':'最早发布';
 $('#sort svg').style.transform=sort===-1?'':'scaleY(-1)';
 let fields=Object.entries(filter).filter(([k,v])=>v&&k!=='start'&&k!=='end');
 $('#filters b').textContent=fields.length||'';
 $('#active').innerHTML=fields.map(([k,t])=>`<button class="pill" data-remove="${k}">${esc(k!=='period'?t:t==='custom'?(filter.start||'不限')+' 至 '+(filter.end||'不限'):periods.find(([id])=>t===id)[1])}${icon('x')}</button>`).join('');
 tracker();panel();
 const rows=results(filter);
 $('#result').innerHTML=`${saved?'已收藏':'共'} <strong>${rows.length}</strong> 条资讯`;
 $('#list').innerHTML=rows.length?rows.slice(0,limit).map(card).join(''):`<div class="state"><strong>${saved&&!marks.size?'还没有收藏':'暂无匹配资讯'}</strong><p>${saved&&!marks.size?'点按卡片右上角的书签，保存在此浏览器。':'试试减少筛选条件或更换关键词。'}</p><button id="clearall">查看全部动态</button></div>`;
 $('#more').hidden=limit>=rows.length;$('#end').hidden=!rows.length||limit<rows.length;
}
function topFeed(){window.scrollTo({top:Math.min(scrollY,$('header').offsetHeight)})}
function switchView(mode,fav=false){
 tab=mode;saved=fav;allFirms=false;sort=-1;filter=defaults();$('#search').value='';render();topFeed()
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
 if(d.tab){switchView(d.tab);return}
 if(d.company){switchView('firm');change(filter,'company',d.company);return}
 if(d.choose){if($('#details').open)$('#details').close();const f=state();change(f,d.choose,f[d.choose]===d.value?'':d.value);return}
 if(d.remove){change(filter,d.remove,'');return}
 if(d.mark){
   if(marks.has(d.mark))marks.delete(d.mark);else marks.add(d.mark);
   try{localStorage.setItem('cvr.saved',JSON.stringify([...marks]))}catch{toast('本次收藏仅在当前页面有效')}
   if($('#details').open)detail(data.find(r=>r.id===d.mark));else toast(marks.has(d.mark)?'已添加到我的收藏':'已取消收藏');
   render(false);return
 }
 const row=n.closest('[data-id]');
 if(row){detail(data.find(r=>r.id===row.dataset.id));return}
 switch(n.id){
  case 'saved':switchView('all',!saved);break;
  case 'clearall':switchView('all');break;
  case 'clear':$('#search').value='';render();$('#search').focus();break;
  case 'sort':sort*=-1;render();break;
  case 'showfirms':allFirms=!allFirms;tracker();break;
  case 'more':limit+=10;render(false);break;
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
$('#search').addEventListener('input',()=>render());
document.addEventListener('error',e=>{if(e.target.matches?.('img.photo')){e.target.closest('.content')?.classList.remove('withphoto');e.target.remove()}},true);
addEventListener('scroll',()=>$('#up').hidden=scrollY<700,{passive:true});
async function load(){
 const get=async n=>{let r=await fetch('./data/'+n+'.json',{cache:'no-cache'});if(!r.ok)throw Error(r.status);return r.json()};
 try{
  const [c,news]=await Promise.all([get('catalog'),get('news')]);
  catalog=c;const aliases={...c.china,...c.foreign};
  data=news.items.filter(r=>/^[a-z0-9-]+$/i.test(r.id)&&r.published<=today()&&safe(r.source.url)).map(r=>({...r,cn:r.companies.some(x=>Object.hasOwn(c.china,x))||r.outbound===true,search:[r.title,r.summary,r.region,r.published,r.eventDate,...r.countries,...r.products,...r.companies,...r.companies.map(x=>aliases[x]),...r.tags,r.source.name,r.countries.includes('印度尼西亚')?'印尼':'',r.products.includes('VAN')?'厢式车 大VAN':''].join(' ').toLowerCase()}));
  const date=new Date(news.updatedAt),stamp=new Date(+date+28800000).toISOString().slice(0,16).replace('T',' ');
  $('#updated').textContent='更新于 '+stamp+' 北京时间';$('#updated').className='updated ready'+(Date.now()-date>864e5?' stale':'');
  render(false)
 }catch(err){
  if(!data.length){$('#updated').textContent='数据读取失败';$('#list').innerHTML='<div class="state">无法读取资讯，请检查连接。<p>本地预览需启动 HTTP 服务。</p><button id="retry">重新加载</button></div>';$('#retry').onclick=load}
 }
}
load();
setInterval(()=>{if(!document.hidden&&!document.querySelector('dialog[open]'))load()},900000);

