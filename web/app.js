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
 const year=/^y\d{4}$/.test(f.period)?f.period.slice(1):'';
 const date=today(),start=+f.period?new Date(Date.parse(date)-(+f.period-1)*864e5).toISOString().slice(0,10):f.start;
 return data.filter(r=>
   (!saved||marks.has(r.id))&&(tab==='cn'?r.cn:tab==='world'?!r.cn:tab==='map'?r.cn&&mapCompanies(r).length&&r.countries.some(c=>Object.hasOwn(geo,c)):tab==='policy'?isPolicy(r):true)&&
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
 $('#fields').innerHTML=select('region','全部区域','globe',regions,f)+select('country','全部国家','pin',countries,f)+select('company',tab==='map'?'全部中国车企':'全部企业或机构','building',tab==='map'?mapFirms():companyList(),f)+select('product','全部产品','truck',catalog.products,f)+select('period','全部时间','calendar',periods,f)+(f.period==='custom'?`<div class="dates"><label>从<input type="date" data-field="start" max="${f.end||today()}" value="${esc(f.start)}"></label><label>至<input type="date" data-field="end" min="${f.start}" max="${today()}" value="${esc(f.end)}"></label></div>`:'');
 let tags=uniq(['客户订单','车辆交付','产品上市','市场销量','海外建厂','政策法规','渠道拓展','充换电','售后服务',...catalog.events]);
 if(tab==='map')tags=uniq(['属地化生产','渠道拓展','售后服务','市场进入','客户订单','车辆交付','产品上市','战略合作','车辆发运',...tags]);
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
function summary(r){return `<p class="summary">${esc(r.summary).replace(/(?:约|超(?:过)?|近)?\d[\d,]*(?:\.\d+)?\s*(?:%|％|(?:亿|万|千)?(?:辆|台|座|个|套|家|欧元|美元|英镑|元|平方米|公里|千瓦时|千瓦|兆瓦|票|kW(?:h)?|MW|吨)|万|亿)/gi,'<strong>$&</strong>')}</p>`}
function card(r){
 const name=r.companies[0],location=r.countries.join('、')||r.region;
 return `<article class="card">
 <div class="line"><div class="meta"><span class="country">${icon('pin')}${esc(location)}</span>${name?`<span class="dot"></span><button data-company="${esc(name)}" class="firm">${esc(name)}</button>`:''}<span class="dot"></span><time datetime="${r.published}" title="新闻发布日期">${r.published}</time></div>${mark(r)}</div>
 ${policyNote(r)}<div class="content ${r.image?'withphoto':''}" data-id="${r.id}">${photo(r)}<div><h2><button>${esc(r.title)}</button></h2>${summary(r)}</div></div>
 <div class="foot">${chips(r)}${link(r.source)}</div></article>`
}
function detail(r){
 const d=$('#details');
 d.innerHTML=`<div class="line">${chips(r)}<button class="exit" id="exit" aria-label="关闭">${icon('x')}</button></div>
 <h2>${esc(r.title)}</h2><div class="record"><span>${r.source.published?'首次报道':'新闻发布'}　${r.published}</span><span>事件日期　${r.eventDate||'未确认'}</span></div>
 ${policyNote(r)}<div class="record"><span>${esc([r.region,...r.countries].join(' · '))}</span><span>${esc(r.companies.join('、'))}</span></div>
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
 $('#geography').hidden=tab!=='map';
 $('#policies').hidden=tab!=='policy';
 if(tab==='map')drawAtlas(rows);
 if(tab==='policy')drawPolicies(rows);
 $('#result').innerHTML=`${saved?'已收藏':'共'} <strong>${rows.length}</strong> 条资讯`;
 $('#list').innerHTML=rows.length?rows.slice(0,limit).map(card).join(''):`<div class="state"><strong>${saved&&!marks.size?'还没有收藏':'暂无匹配资讯'}</strong><p>${saved&&!marks.size?'点按卡片右上角的书签，保存在此浏览器。':'试试减少筛选条件或更换关键词。'}</p><button id="clearall">查看全部动态</button></div>`;
 $('#more').hidden=limit>=rows.length;$('#end').hidden=!rows.length||limit<rows.length;
}
function topFeed(){window.scrollTo({top:Math.min(scrollY,$('header').offsetHeight)})}
function switchView(mode,fav=false){
 if((!fav && mode!==tab) || fav!==saved){
  const url=location.pathname+location.search+(fav?'#saved':mode==='all'?'':'#'+mode);
  try{history.pushState(null,'',url)}catch{}
 }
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
 if(d.place){choosePlace(d.place);return}
 if(n.id==='clearMap'||n.id==='resetPolicy'){mapKey='';switchView(tab);return}
 if(n.id==='homeMap'){filter.country='';filter.region='';mapKey='';view={x:324,y:130,z:1};render();view={x:324,y:130,z:1};drawPins();return}
 if(n.id==='zoomIn'||n.id==='zoomOut'){zoomBy(n.id==='zoomIn'?1.8:1/1.8);return}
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
// Links to the independent views work in both hosted and downloaded editions.
function route(){
 const key=location.hash.slice(1);
 saved=key==='saved';
 tab=['cn','world','firm','policy','map'].includes(key)?key:'all';
 filter=defaults();sort=-1;allFirms=false;$('#search').value='';mapKey='';
 if($('#details').open)$('#details').close();
 if($('#sheet').open)closeSheet();
 render();
}
addEventListener('hashchange',route);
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
function drawPolicies(rows){
 const all=data.filter(isPolicy),topics=['排放标准','补贴','运输准入','充换电','车辆融资','关税','供应链'].filter(t=>all.some(r=>r.tags.includes(t)));
 $('#policies').innerHTML='<div class="atlasTitle"><h2>商用车政策法规</h2><button id="resetPolicy">重置</button></div>'+
 '<p>按首次发布日期排序。政策阶段和补贴金额反映发布时情况，点击标题可查原文。</p>'+
 '<div class="policyTopics">'+choose('tag','',!filter.tag,'全部主题')+topics.map(t=>choose('tag',t,filter.tag===t)).join('')+'</div>'+
 '<div class="policyFields">'+select('country','全部市场','pin',uniq(all.filter(r=>!filter.region||filter.region===r.region).flatMap(r=>r.countries)),filter)+select('product','全部产品','truck',uniq(all.flatMap(r=>r.products)),filter)+select('phase','全部阶段','law',uniq(all.map(policyPhase)),filter)+'</div>';
}
// Representative market locations on the same equirectangular projection as atlas.svg.
// Only explicit country names in the archive become markers.
const geo={
 英国:[-2.7,53.7],法国:[2,46.6],德国:[10,51.2],波兰:[19.3,52],意大利:[12.3,43],土耳其:[35,39],西班牙:[-3.8,40.5],葡萄牙:[-8,39.6],比利时:[4.5,50.7],荷兰:[5.5,52.4],爱尔兰:[-8,53],挪威:[9,62],丹麦:[9,56],瑞典:[16,61],芬兰:[26,64],奥地利:[14,47.6],瑞士:[8.1,46.8],匈牙利:[19,47.2],希腊:[22,39],冰岛:[-19,65],捷克:[15.5,49.8],斯洛伐克:[19,48.7],塞尔维亚:[20.8,44.1],保加利亚:[25.2,42.7],罗马尼亚:[25,45.8],卢森堡:[6.1,49.8],拉脱维亚:[24.6,56.9],立陶宛:[24,55.3],爱沙尼亚:[25,58.6],斯洛文尼亚:[14.8,46.1],克罗地亚:[16.4,45.4],
 澳大利亚:[134,-25],新西兰:[172,-42],印度尼西亚:[112,-7],泰国:[101,15],马来西亚:[102,4],越南:[108,15],老挝:[103.6,19],缅甸:[96,21],菲律宾:[122,13],新加坡:[103.82,1.35],文莱:[114.9,4.6],柬埔寨:[105,12.5],东帝汶:[126,-8.8],印度:[78,22],孟加拉国:[90,24],尼泊尔:[84,28],巴基斯坦:[69,30],斯里兰卡:[80.7,7.7],不丹:[90,27.5],马尔代夫:[73,4],
 哈萨克斯坦:[67,48],乌兹别克斯坦:[64,41.5],土库曼斯坦:[58.8,39],阿塞拜疆:[47.7,40.4],塔吉克斯坦:[71,38.5],吉尔吉斯斯坦:[74,41.5],俄罗斯:[92,60],白俄罗斯:[28,53.5],格鲁吉亚:[43.5,42],亚美尼亚:[45,40],摩尔多瓦:[28.5,47],
 阿联酋:[54,24],卡塔尔:[51.2,25.3],沙特阿拉伯:[44,23.5],科威特:[47.6,29.3],阿曼:[57,21],巴林:[50.5,26],以色列:[34.9,31.5],约旦:[36.8,31],黎巴嫩:[35.8,33.9],伊朗:[54,32],伊拉克:[44,33],
 南非:[24,-29],埃及:[30,27],利比亚:[17,27],坦桑尼亚:[35,-6.5],几内亚:[-10.9,10.6],科特迪瓦:[-5.5,7.5],摩洛哥:[-6,32],阿尔及利亚:[2,28],尼日利亚:[8,9.5],埃塞俄比亚:[39,9],安哥拉:[17,-12],乌干达:[32,1.5],加纳:[-1,8],肯尼亚:[38,.4],突尼斯:[9,34],津巴布韦:[30,-19],莫桑比克:[35,-18],卢旺达:[30,-2],
 美国:[-99,39],加拿大:[-110,55],墨西哥:[-102,23],巴西:[-52,-12],乌拉圭:[-56,-33],智利:[-71,-33],阿根廷:[-64,-36],巴拿马:[-80,8.5],哥伦比亚:[-74,4.5],秘鲁:[-75,-10],厄瓜多尔:[-78,-1.5],巴拉圭:[-58,-23],玻利维亚:[-65,-17],哥斯达黎加:[-84,10],委内瑞拉:[-66,7]
};
function mapCompanies(r){return r.companies.filter(c=>Object.hasOwn(catalog.china,c))}
function mapFirms(){return companyList().filter(c=>Object.hasOwn(catalog.china,c)&&data.some(r=>includes(r,c)&&r.countries.some(k=>Object.hasOwn(geo,k))))}
const stage=$('#mapView'),pins=$('#pins'),clamp=(n,a,b)=>Math.max(a,Math.min(n,b));
let points=[],mapKey='',view={x:324,y:130,z:1},drag=null;
const project=name=>({name,x:324+geo[name][0]*1.8,y:150-geo[name][1]*1.8});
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
function choosePlace(country){
 if(!Object.hasOwn(geo,country))return;
 filter.country=filter.country===country?'':country;render();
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
 const fragment=document.createDocumentFragment(),boxes=groups.map(g=>[g.x-9,g.y-9,g.x+9,g.y+9]);
 const blocked=(x,y,r,b)=>x<2||r>w-2||y<0||b>h||(r>w-46&&y<130)||boxes.some(t=>x<t[2]&&r>t[0]&&y<t[3]&&b>t[1]);
 groups.sort((a,b)=>b.list[0].n-a.list[0].n);
 for(const {x,y,list} of groups){
  const many=list.length>1,first=list[0],name=first.name;
  const el=document.createElement('button');
  el.className='pin'+(many?' cluster':'')+(name===filter.country?' current':'');
  el.style.left=x+'px';el.style.top=y+'px';
  const hint=many?('放大查看 '+list.length+' 国 · '+list.map(e=>e.name).join('、')):name+' · '+first.n+' 条动态';
  el.title=hint;el.setAttribute('aria-label',hint);
  if(many){
   el.innerHTML='<b>'+list.length+'</b>';
   el.onclick=()=>{focusMap(list,24);drawPins()}
  }else{
   el.dataset.place=name;el.innerHTML='<b></b>';
   const lw=name.length*13+10;
   for(const [left,top] of [[x+10,y-10],[x-lw-10,y-10],[x-lw/2,y+9],[x-lw/2,y-29]]){
    if(blocked(left,top,left+lw,top+20))continue;
    boxes.push([left,top,left+lw,top+20]);
    const tag=document.createElement('span');tag.textContent=name;
    tag.style.left=(left-x+16)+'px';tag.style.top=(top-y+16)+'px';
    el.append(tag);break;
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
function drawAtlas(rows){
 const available=results({...filter,country:''}),names=uniq(available.flatMap(r=>r.countries)).filter(k=>Object.hasOwn(geo,k));
 const active=filter.country?[filter.country]:names;
 points=active.filter(k=>Object.hasOwn(geo,k)).map(name=>({...project(name),n:rows.filter(r=>r.countries.includes(name)).length})).filter(p=>p.n).sort((a,b)=>b.n-a.n);
 const firms=uniq(rows.flatMap(mapCompanies)),dates=rows.map(r=>r.published).sort();
 $('#atlasStats').innerHTML='<span><strong>'+firms.length+'</strong> 家车企</span><span><strong>'+points.length+'</strong> 个国家</span><span><strong>'+rows.length+'</strong> 条动态</span>'+(dates.length?'<small>'+esc(dates[0].slice(0,7))+' 至 '+esc(dates.at(-1).slice(0,7))+'</small>':'');
 const tags=uniq(data.filter(r=>r.cn&&mapCompanies(r).length).flatMap(r=>r.tags));
 $('#atlasFields').innerHTML=select('company','全部车企','building',mapFirms(),filter)+select('country','全部国家','pin',uniq([filter.country,...names]),filter)+select('tag','全部事件','filter',uniq([filter.tag,...tags]),filter);
 const key=JSON.stringify([filter,$('#search').value,points.map(p=>p.name)]);
 if(mapKey!==key){
  mapKey=key;
  if(filter.country||filter.region||points.length<12)focusMap(points,filter.country?5:7);
  else view={x:324,y:130,z:1};
 }
 drawPins();
 const overview=points.slice(0,6).map(p=>'<button class="placeBtn" data-place="'+esc(p.name)+'">'+esc(p.name)+'<b>'+p.n+'</b></button>').join('');
 const labels=uniq(rows.flatMap(r=>r.tags)).slice(0,5).map(t=>choose('tag',t,t===filter.tag)).join('');
 $('#locations').innerHTML=!rows.length?'<p>没有匹配的国家，试试重置地图或清空搜索。</p>':
 filter.country?'<div class="placeHead"><strong>'+esc(filter.country)+'</strong><button data-place="'+esc(filter.country)+'">全部国家</button></div><div class="places">'+firms.map(c=>choose('company',c,c===filter.company)).join('')+'</div><div class="places">'+labels+'</div>':
 '<div class="places"><span>动态较多</span>'+overview+'</div>';
}
for(const panelId of ['#atlasFields','#policies']){
 $(panelId).addEventListener('change',e=>{
  const k=e.target.dataset.field;if(!k)return;
  if(k!=='country'&&panelId==='#atlasFields'&&filter.country&&!results({...filter,[k]:e.target.value}).length)filter.country='';
  filter[k]=e.target.value;render();
 });
}
route();

async function load(){
 const get=async n=>{let r=await fetch('./data/'+n+'.json',{cache:'no-cache'});if(!r.ok)throw Error(r.status);return r.json()};
 try{
  const [c,news]=await Promise.all([get('catalog'),get('news')]);
  catalog=c;
  periods.splice(5,periods.length-6,...uniq(news.items.map(r=>r.published.slice(0,4))).sort().reverse().map(y=>['y'+y,y+'年']));
  const aliases={...c.china,...c.foreign};
  data=news.items.filter(r=>/^[a-z0-9-]+$/i.test(r.id)&&r.published<=today()&&safe(r.source.url)).map(r=>({...r,cn:r.companies.some(x=>Object.hasOwn(c.china,x))||r.outbound===true,search:[r.title,r.summary,r.region,r.published,r.eventDate,...r.countries,...r.products,...r.companies,...r.companies.map(x=>aliases[x]),...r.tags,policyPhase(r),r.policy?.effective,r.source.name,r.countries.includes('印度尼西亚')?'印尼':'',r.products.includes('VAN')?'厢式车 大VAN':''].join(' ').toLowerCase()}));
  const date=new Date(news.updatedAt),stamp=new Date(+date+28800000).toISOString().slice(0,16).replace('T',' ');
  $('#updated').textContent='更新于 '+stamp+' 北京时间';$('#updated').className='updated ready'+(Date.now()-date>864e5?' stale':'');
  render(false)
 }catch(err){
  if(!data.length){$('#updated').textContent='数据读取失败';$('#list').innerHTML='<div class="state">无法读取资讯，请检查连接。<p>本地预览需启动 HTTP 服务。</p><button id="retry">重新加载</button></div>';$('#retry').onclick=load}
 }
}
load();
setInterval(()=>{if(!document.hidden&&!document.querySelector('dialog[open]'))load()},900000);

