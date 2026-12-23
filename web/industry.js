'use strict';
// A matching name is useful for browsing, but only curated references prove an event.
const byName = name => industry.companies.find(c => c.name === name);
const forMarket = (countries, market) => !market || countries.includes(market);
const recordLink = (path, title) => `<a href="#${esc(path)}">${esc(title)}</a>`;
const companyLink = c => recordLink('company/' + c.id, c.name);
const channelLink = (c, title) => recordLink('channels/' + c.id, title || c.operator);
const storyButton = (row, label) => `<button data-story="${row.id}">${esc(label || row.title)}</button>`;
const arrow = '<span class="arrow" aria-hidden="true">→</span>';
const sortNews = (a,b) => b.published.localeCompare(a.published);
const matchesQuery = values => matches(values.flat(Infinity).join(' ').toLowerCase(), queryParts());
const sectionTitle = (label, count = '') => `<h3 class="sectionTitle">${esc(label)} <small>${esc(count)}</small></h3>`;
const blank = message => `<p class="blank">${esc(message)}</p>`;
const reviewed = day => `<span class="verified">核对于 ${esc(day)}</span>`;
const studyUses = (s, id) => [...s.facts,...s.events].some(e => e.source === id);
const getArticle = id => data.find(r => r.id === id);
const studyChannels = s => industry.channels.filter(c => c.studyId === s.id);
const sourceOf = key => industry.sources.find(x => x.id === key) || getArticle(key)?.source;
function evidence(key) {
 const row = getArticle(key), source = sourceOf(key);
 if (!source) return '';
 return `<span class="evidence">${row ? storyButton(row,'站内报道') : ''}${link(source)}</span>`;
}
function showHighlights() {
 const el = $('#highlights');
 el.hidden = !industry || saved || !['all','cn'].includes(tab);
 if (el.hidden) return;
 el.innerHTML = sectionTitle('重点档案') + industry.studies.slice(0,3).map(s =>
  `<a href="#company/${byName(s.company).id}/${encodeURIComponent(s.countries[0])}"><strong>${esc(s.company)}</strong><span>${esc(s.countries.join(' · '))}</span>${arrow}</a>`
 ).join('');
}

function storyArchives(row) {
 if (!industry) return '';
 const links = row.companies.map(byName).filter(Boolean).map(companyLink);
 for (const s of industry.studies.filter(s => s.projectId && studyUses(s, row.id)))
  links.push(recordLink('project/'+s.projectId,s.title));
 for (const c of industry.channels.filter(c => c.source === row.id))
  links.push(channelLink(c));
 return links.length ? `<section class="storyArchives"><h3>关联档案</h3>${links.join('')}</section>` : '';
}
function readingContext(row) {
 let list = results(filter);
 let label = '当前列表';
 if (tab === 'company' || tab === 'channels' || tab === 'project') {
  const keys = [...$('#research').querySelectorAll('[data-story]')].map(b => b.dataset.story);
  list = uniq(keys).map(getArticle).filter(Boolean).sort(sortNews);
  label = '档案内报道';
 }
 if (!list.some(n => n.id === row.id)) list.unshift(row);
 const pos = list.findIndex(n => n.id === row.id);

 return {label,list,pos};
}
function pager({list,pos}) {
 if(list.length<2)return '';
 const turn=(index,label)=>`<button ${list[index]?'data-reader="'+list[index].id+'"':'disabled'}>${label}</button>`;
 return `<div class="turns" role="group" aria-label="连续阅读">${turn(pos-1,'上一篇')}<span>${pos+1} / ${list.length}</span>${turn(pos+1,'下一篇')}</div>`;
}
function readingList({label,list,pos}) {
 return `<div class="readingList"><h3>${label}<small>${pos+1} / ${list.length}</small></h3>
  <div>${list.map(n =>
   `<button data-reader="${n.id}" ${n===list[pos]?'aria-current="true"':''}><span>${esc(n.countries[0] || n.region)}　·　${n.published}</span>${esc(n.title)}</button>`).join('')}</div></div>`;
}
function directoryTitle(title, detail, action = '') {
 return `<div class="directoryTitle"><div><h2>${esc(title)}</h2><p>${esc(detail)}</p></div>${action}</div>`;
}
function recordsFor(company, market='') {
 const name = company.name;
 const articles = data.filter(x => x.companies.includes(name) && forMarket(x.countries,market)).sort(sortNews);
 const sites = book.plants.filter(p => p.brand === name && (!market || p.country === market));
 const channels = industry.channels.filter(c => c.company === name && forMarket(c.countries,market));
 const studies = industry.studies.filter(s => s.company === name && forMarket(s.countries,market));
 const countries = uniq([...articles.flatMap(x=>x.countries),...sites.map(p=>p.country),
  ...channels.flatMap(x=>x.countries),...studies.flatMap(x=>x.countries)]).sort(localeSort);
 return {articles,sites,channels,studies,countries};
}
function drawCompanies() {
 const title = directoryTitle('企业档案','按已收录的商用车资料整理。市场为报道或项目涉及地，不能据此认定已销售。',recordLink('firm','查看全部企业动态 →'));
 const catalogues = industry.companies.map(c => ({c,...recordsFor(c)})).filter(({c,sites,channels,articles,countries,studies}) =>
  matchesQuery([c.display,c.name,catalog.china[c.name] || catalog.foreign[c.name],countries,
   sites.map(p=>[p.site,p.city,p.partner,p.models]),channels.map(x=>[x.operator,x.brand]),
   articles.map(r=>r.title),studies.map(s=>s.title)]));
 const renderGroup = (cn,label) => {
  const group = catalogues.filter(({c})=>Object.hasOwn(catalog.china,c.name)===cn);
  if (!group.length) return '';
  return `<section class="firms card">${sectionTitle(label,group.length)}
  ${group.map(({c,sites,articles,channels,studies}) => {
   const info = [articles.length && articles.length+' 篇报道', sites.length && sites.length+' 个制造项目',channels.length && channels.length+' 条渠道记录'].filter(Boolean);
   return `<a class="firmRow" href="#company/${c.id}"><span><strong>${esc(c.name)}</strong> <small>${esc(c.display)}</small></span><span class="rowInfo">${esc(info.join(' · '))}</span>${arrow}
    ${studies.length?`<span class="primaryStudy">${esc(studies[0].title)}</span>`:''}</a>`;
  }).join('')}</section>`;
 };
 return title+(catalogues.length?`<div class="companyGroups">${renderGroup(true,'中国企业')}${renderGroup(false,'海外对标企业')}</div>`:
  blank('未找到重点企业。可更换关键词，或从“全部企业动态”查找其他监测对象。'));
}
function facts(rows) {
 return `<dl class="dossierFacts">${rows.map(([title,text,source]) =>
  `<div><dt>${esc(title)}</dt><dd>${esc(text)}${source ? evidence(source) : ''}</dd></div>`).join('')}</dl>`;
}
function timeline(s) {
 return `<div class="eventList">${s.events.map(e => {
  const pub = getArticle(e.source)?.published || sourceOf(e.source)?.published;
  const when = e.eventDate ? e.eventDate + (e.eventDate.length===7?' · 发生月':' · 发生') : (pub?pub+' · 披露':'日期待核');
  return `<div class="event"><div class="when">${esc(when)}<small>${e.eventDate && pub?'发布 '+esc(pub):'事件日未确认'}</small></div>
   <div><strong>${esc(e.title)}</strong><p>${esc(e.text)}</p>${evidence(e.source)}</div></div>`;
 }).join('')}</div>`;
}
function openQuestions(articles) {
 const done = new Set(Object.values(insights).flatMap(n => n.links || []).filter(l => ['已核实','已终止'].includes(l.status)).map(l=>l.newsId+'/'+l.checkId));
 const tasks = articles.flatMap(r=>(insights[r.id]?.checks || []).filter(q=>!done.has(r.id+'/'+q.id)).map(q=>({q,r})));
 if (!tasks.length) return '';
 return `<section class="paper pending">${sectionTitle('待核查',tasks.length)}
  ${tasks.map(({q,r})=>`<div><strong>${esc(q.subject)}</strong><p>${esc(q.question)}</p><p class="muted">${esc(q.verify)}</p>${storyButton(r,'查看报道')}</div>`).join('')}</section>`;
}
function studyCard(s) {
 return `<section class="paper study"><div class="studyHead"><span>重点档案　/　${esc(s.countries.join(' · '))}</span>${reviewed(s.verifiedAt)}</div>
  <h3>${esc(s.title)}</h3>${facts(s.facts.map(f=>[f.label,f.text,f.source]))}
  ${s.projectId ? `<div class="jump">${recordLink('project/'+s.projectId,'项目档案 →')}${recordLink('map/'+s.projectId,'地图定位')}</div>` : ''}
  ${sectionTitle('发展历程')}${timeline(s)}</section>`;
}
function channelBlock(channels) {
 return !channels.length ? '' : `<section class="paper">${sectionTitle('渠道与售后',channels.length)}
  ${channels.map(c=>`<a class="sideRow" href="#channels/${c.id}"><span>${esc(c.operator)}<small>${esc(c.countries.join(' · '))}　/　${esc(c.status)}</small></span>${arrow}</a>`).join('')}</section>`;
}
function siteRow(p, showBrand=false) {
 return `<a class="sideRow" href="#project/${p.id}"><span>${showBrand===true?esc(p.brand)+' · ':''}${esc(p.site)}<small>${esc(p.country)} · ${esc(methodLabel(p))} · ${esc(markStatus(p))}</small></span>${arrow}</a>`;
}
function showArticles(rows, title) {
 if (!rows.length) return '';
 return `<section class="paper">${sectionTitle(title,rows.length)}${rows.map(r=>
  `<button class="articleLine" data-story="${r.id}"><span>${r.published}<small>发布</small></span><span>${esc(r.title)}<small>${esc(r.countries.join(' · '))}　${r.eventDate?'发生 '+r.eventDate:'事件日未确认'}</small></span>${arrow}</button>`
 ).join('')}</section>`;
}
function drawCompany(c,market) {
 const countries=recordsFor(c).countries;
 if (!countries.includes(market)) market='';
 const {articles,sites,channels,studies}=recordsFor(c,market);
 const products=uniq([...sites.flatMap(p=>p.products),...articles.flatMap(r=>r.products)]);
 const header=directoryTitle(c.name+'　'+c.display,'档案收录　'+(products.join('、')||'渠道及合作信息'),
  select('market','全部相关市场','globe',countries,{market}));
 const index=industry.companies.filter(x=>matchesQuery([x.name,x.display,catalog.china[x.name]||catalog.foreign[x.name]]));
 const records=sites.length?`<section class="paper">${sectionTitle('制造与 KD',sites.length)}${sites.map(p=>siteRow(p)).join('')}</section>`:'';
 const links=market&&book.laws.some(l=>l.country===market)?recordLink('policy/'+encodeURIComponent(market),market+'法规'):'';
 return `<div class="crumb">${recordLink('company','企业档案')} / ${esc(c.name)}${links}</div>`+header+
  `<div class="researchGrid"><div>
   ${studies.map(studyCard).join('')}${showArticles(articles,'相关报道')}
   ${!articles.length&&!studies.length?records+(!records?channelBlock(channels):''):''}
   </div><div>${(articles.length||studies.length||records)?channelBlock(channels):''}${openQuestions(articles)}
   ${articles.length||studies.length?records:''}
   <section class="paper"><div class="switchHead">${sectionTitle('切换企业')}${recordLink('company','目录')}</div>
   <div class="switchFirms">${index.map(v=>v.id===c.id?`<b>${esc(c.name)}</b>`:companyLink(v)).join('')||'未找到匹配企业'}</div></section>
   </div></div>`;
}

function drawProject(p) {
 const study=industry.studies.find(s=>s.projectId===p.id);
 const nearby=p.facilityId ? book.plants.filter(x=>x.facilityId===p.facilityId&&x.id!==p.id) : [];
 const company=byName(p.brand);
 const fields=[['合作与分工',p.partner],['生产方式',p.lines ? p.lines.map(l=>l.mode+' · '+l.products.join('、')).join(' / ') : methodLabel(p)],
  ['本地产品',p.models],['产能口径',p.capacity],['投资',p.investment],['核实范围',p.verification]].filter(([,v])=>v);
 const news=study?data.filter(row=>studyUses(study,row.id)).sort(sortNews):[];
 const related=study?studyChannels(study):[];
 return `<div class="crumb">${recordLink('map/'+p.id,'制造与 KD')} / ${company?companyLink(company):esc(p.brand)} / ${esc(p.country)}</div>`+
  directoryTitle(p.site,[p.brand,p.country,p.city,markStatus(p)].join('　·　'),recordLink('map/'+p.id,'返回地图 →'))+
  `<div class="researchGrid"><div><section class="paper">
   <div class="studyHead"><span>制造项目</span>${p.verifiedAt?reviewed(p.verifiedAt):'<span>项目未单列核对日</span>'}</div>
   ${facts(fields)}${sectionTitle(study?'项目历程':'历史记录')}
   ${study?timeline(study):`<p class="historyText">${esc(p.milestone)}</p>`}
   ${study?`<details class="original"><summary>查看原始里程碑</summary><p>${esc(p.milestone)}</p></details>`:''}</section>
   ${showArticles(news,'项目关联报道')}</div><div>
   ${nearby.length?`<section class="paper">${sectionTitle('同厂其他项目')}${nearby.map(p=>siteRow(p,true)).join('')}</section>`:''}
   ${channelBlock(related)}${openQuestions(news)}
   <section class="paper citations">${sectionTitle('项目依据',p.sources.length)}${p.sources.map(s=>link(s)).join('')}</section>
   ${book.laws.some(l=>l.country===p.country)?`<div class="paper">${recordLink('policy/'+encodeURIComponent(p.country),p.country+'政策法规 →')}</div>`:''}
  </div></div>`;
}
const channelKeys=['company','country','brand','role','scope'];
function channelFilters() {
 const parts=location.hash.split('?')[1]||'';
 const state=new URLSearchParams(parts);
 return Object.fromEntries(channelKeys.map(k=>[k,state.get(k)||'']));
}
function drawChannels(id) {
 const all=industry.channels;
 const filters=channelFilters();
 const labels=['全部企业','全部国家','全部品牌','渠道类型','全部口径'];
 const fieldValues=(c,k)=>{
  if(k==='country') return c.countries;
  if(k!=='role') return [c[k]];
  return uniq([...c.roles,c.roles.includes('总进口商')?'进口商':'',c.roles.includes('独家经销商')?'经销商':'']);
 };
 const fields=channelKeys.map((k,i)=>select(k,labels[i],['building','globe','truck','filter','stack'][i],
  uniq(all.flatMap(c=>fieldValues(c,k))).sort(localeSort),filters)).join('');
 const rows=all.filter(c=>channelKeys.every(k=>!filters[k]||fieldValues(c,k).includes(filters[k])) &&
  matchesQuery([c.company,c.brand,c.operator,c.countries,c.city,c.roles,c.text,c.status,catalog.china[c.company]]));
 const search=location.hash.includes('?')?'?'+location.hash.split('?')[1]:'';
 const current=rows.find(c=>c.id===id);
 const detail=c=>{
  const firm=byName(c.company);
  const study=industry.studies.find(s=>s.id===c.studyId);
  const article=getArticle(c.source);
  return `<div class="channelMore"><p>${esc(c.text)}</p>
   <div class="channelSources">${evidence(c.source)}${c.extra?evidence(c.extra):''}
   ${article?`<span>发布 ${article.published}</span>`:''}${reviewed(c.verifiedAt)}</div>
   <div class="jump">${firm?companyLink(firm):''}${study?.projectId?recordLink('project/'+study.projectId,'关联制造项目 →'):''}
   ${recordLink('channels/'+c.id,'单条链接')}</div></div>`;
 };
 return directoryTitle('渠道与售后','按公开资料披露时的状态记录。区域授权、网络汇总和筹备线索不计入实体网点。',
  '<button data-directory-reset="yes">重置筛选</button>')+
  `<div class="channelFilters">${fields}</div>
  <div class="channelCount">${rows.length} 条记录　·　${rows.filter(x=>x.scope==='实体网点').length} 条实体网点记录　·　${(filters.country && rows.length ? 1 : uniq(rows.flatMap(c=>c.countries)).length)} 个市场</div>
  <div class="paper channelTable"><div class="channelRow channelLabels"><span>企业 / 品牌</span><span>经营方或机构</span><span>市场 / 地点</span><span>渠道类型</span><span>状态 / 口径</span><span></span></div>
  ${rows.map(c=>`<div class="channel" id="row-${c.id}"><a class="channelRow" href="#channels${current===c?'':'/'+c.id}${esc(search)}" aria-expanded="${current===c}">
   <span><strong>${esc(c.company)}</strong>${c.company===c.brand?'':'<small>'+esc(c.brand)+'</small>'}</span><span>${esc(c.operator)}</span>
   <span>${esc(c.countries.join('、'))}<small>${esc(c.city)}</small></span><span>${esc(c.roles.join(' · '))}</span>
   <span class="${c.scope==='筹备线索'?'watch':''}">${esc(c.status)}<small>${esc(c.scope)}</small></span>${icon('down')}</a>
   ${current===c?detail(c):''}</div>`).join('') || blank('未找到渠道记录。请减少筛选条件或更换关键词。')}</div>`;
}
function researchChange(e) {
 const key=e.target.dataset.field, value=e.target.value;
 if (key==='market') {
  const id=location.hash.split('/')[1];
  location.hash='company/'+id+(value?'/'+encodeURIComponent(value):'');
 } else if (tab==='channels'&&channelKeys.includes(key)) {
  const q=new URLSearchParams(channelFilters());
  q.set(key,value);
  for (const k of channelKeys) if (!q.get(k)) q.delete(k);
  setHash('channels'+(q.size?'?'+q:''));
  drawResearch();
  $('#research [data-field="'+key+'"]').focus({preventScroll:true});
 }
}
function drawResearch() {
 const [,id,country]=location.hash.split('?')[0].split('/');
 const el=$('#research');
 if (!industry||!book) {el.innerHTML=blank('档案数据暂时不可用，请稍后重试。');return}
 if (tab==='company') {
  const firm=industry.companies.find(c=>c.id===id);
  $('#search').placeholder=firm?'查找要切换的企业':'搜索企业、国家、伙伴或项目';
  el.innerHTML=firm?drawCompany(firm,decode(country)):drawCompanies();
 } else if (tab==='project') {
  const site=book.plants.find(p=>p.id===id);
  $('#search').placeholder='按企业、国家或车型搜索制造项目';
  el.innerHTML=site?drawProject(site):blank('未找到该项目。')+recordLink('map','查看全部制造项目');
 } else {
  $('#search').placeholder='搜索渠道、服务商或市场';
  el.innerHTML=drawChannels(id);
 }
 $('#search').setAttribute('aria-label',$('#search').placeholder);
}

// News desk. Keep personal display settings independent from saved article IDs.
let density='compact', coverageOpen=false, searchScope='all';
try { if (localStorage.getItem('cvr.density')==='summary') density='summary'; } catch {}
function compactStory(row) {
 const place=row.countries.join('、')||row.region;
 const level=insights[row.id]?.level;
 const badge=levels[level]? `<span class="grade grade-${level}" title="${levels[level]}" aria-label="${levels[level]}">${level}</span>`:'';
 const topic=row.tags[0];
 return `<article class="brief card">
  <div class="content" data-id="${row.id}">
   <span class="market" title="${esc(place)}">${badge}${esc(place)}</span>
   <h2><button>${esc(row.title)}</button></h2>
   <button class="briefTopic" data-choose="tag" data-value="${esc(topic)}" title="按${esc(topic)}筛选">${esc(topic)}</button>
   <time datetime="${row.published}" title="新闻发布日期">${row.published}</time>
  </div>
  ${mark(row)}
  </article>`;
}
function drawStories(rows,visible) {
 const compact=density==='compact', list=$('#list');
 $('#newsView').classList.toggle('compact',compact);
 for(const b of document.querySelectorAll('[data-density]')) b.setAttribute('aria-pressed',b.dataset.density===density);
 const label=`${saved?'已收藏':'新闻'} <strong>${rows.length}</strong> 条`;
 $('#result').hidden=list.hidden=!visible;
 $('#result').innerHTML=compact&&rows.length?
  `<span class="columnLabel">市场</span><span>${label}</span><span class="columnLabel">事件</span><span class="columnLabel">发布日期</span>`:
  `<span>${label}</span>`;
 list.innerHTML=!visible?'':rows.length?rows.slice(0,limit).map(compact?compactStory:card).join(''):
  `<div class="state"><strong>${saved&&!marks.size?'还没有收藏':'暂无匹配资讯'}</strong><p>${saved&&!marks.size?'点按新闻旁的书签，保存在此浏览器。':'试试减少筛选条件或更换关键词。'}</p><button id="clearall">查看全部动态</button></div>`;
 $('#more').hidden=!visible||limit>=rows.length;
 $('#end').hidden=!visible||!rows.length||limit<rows.length;
}

// Publication months are counted after applying all non-date news filters.
// Always derive dates from the archive so changing a filter never rebases a story.
function drawCoverage() {
 const panel=$('#coverage');
 $('#distribution').setAttribute('aria-expanded',coverageOpen);
 panel.hidden=!coverageOpen;
 if(!coverageOpen)return;
 const records=results({...filter,period:'',start:'',end:''});
 const counts=new Map();
 for(const r of records) {
  const key=r.published.slice(0,7);
  counts.set(key,(counts.get(key)||0)+1);
 }
 const years=uniq(data.map(r=>r.published.slice(0,4))).sort().reverse();
 const selected=filter.period==='custom'?filter.start.slice(0,7):filter.period;
 const rows=years.map(year=>{
  let sum=0;
  const cells=Array.from({length:12},(_,i)=>{
   const key=year+'-'+String(i+1).padStart(2,'0'),n=counts.get(key)||0;
   sum+=n;
   return `<button data-period="${key}" aria-label="${year}年${i+1}月，${n}篇" aria-pressed="${selected===key&&filter.start===key+'-01'&&filter.end===monthEnd(key)}" ${n?'':'disabled'}><span>${i+1}月</span><b>${n||'—'}</b></button>`;
  }).join('');
  return `<div class="yearRow"><button data-period="y${year}" aria-pressed="${selected==='y'+year}" ${sum?'':'disabled'}>${year} 年 <b>${sum} 篇</b></button><div>${cells}</div></div>`;
 }).join('');
 panel.innerHTML=`<div class="line"><h3>新闻收录分布</h3><button data-period="">全部时间</button></div>
 <p>按原文发布日期统计，保留其他新闻筛选条件。横线表示暂无收录。</p>${rows}`;
}
function monthEnd(key) {
 const [year,month]=key.split('-').map(Number);
 const last=new Date(Date.UTC(year,month,0)).toISOString().slice(0,10);
 return last>today()?today():last;
}
function pickPeriod(key) {
 if(/^\d{4}-\d{2}$/.test(key))
  Object.assign(filter,{period:'custom',start:key+'-01',end:monthEnd(key)});
 else Object.assign(filter,{period:key,start:'',end:''});
 coverageOpen=false;
 searchScope=$('#search').value.trim()?'news':'all';
 syncSearch();
 render(); topFeed();
 $('#distribution').focus({preventScroll:true});
}

const globalSearch=()=>tab==='all'&&!saved;
function syncSearch() {
 if(!globalSearch()||$('#details').open)return;
 const q=$('#search').value.trim();
 const params=new URLSearchParams({q});
 if(searchScope!=='all')params.set('scope',searchScope);
 try { history.replaceState(null,'',location.pathname+location.search+(q?'#find?'+params:'')); } catch {}
}
function runGlobalSearch() {
 const q=$('#search').value.trim();
 if(!q)return;
 if(!globalSearch())switchView('all');
 $('#search').value=q;
 searchChanged();
 $('#search').focus({preventScroll:true});
}

// Records are linked only by explicit dossier / project IDs. A related project
// must remain distinguishable from a direct match in the project itself.
function findArchives() {
 const groups=[
  {id:'company',label:'企业档案',items:[]},
  {id:'project',label:'制造与 KD',items:[]},
  {id:'channels',label:'渠道与售后',items:[]},
  {id:'policy',label:'政策法规',items:[]}
 ];
 const [companies,projects,channels,policies]=groups;
 const names=name=>[name,catalog.china[name],catalog.foreign[name]];
 const related=new Set();
 for(const c of industry?.companies||[]) {
  const studies=industry.studies.filter(s=>s.company===c.name);
  const hits=studies.filter(s=>matchesQuery([names(c.name),c.display,s.countries,s.title,
   s.facts.map(f=>[f.label,f.text]),s.events.map(e=>[e.title,e.text])]));
  for(const s of hits)if(s.projectId)related.add(s.projectId);
  const nameMatch=matchesQuery([names(c.name),c.display]);
  if(!hits.length&&!nameMatch)continue;
  const market=!nameMatch&&hits.length===1&&hits[0].countries.length===1?'/'+encodeURIComponent(hits[0].countries[0]):'';
  companies.items.push(['#company/'+c.id+market,c.name+' · '+c.display,hits.map(s=>s.title).join('、')||'查看企业档案']);
 }
 for(const p of book?.plants||[]) {
  const direct=matchesQuery([names(p.brand),p.country,p.city,p.site,p.partner,p.models,p.products,
    methodLabel(p),p.milestone,p.status,p.country==='印度尼西亚'?'印尼':'']);
  if(!direct&&!related.has(p.id))continue;
  const note=(direct?'':'关联项目 · ')+[p.country,methodLabel(p),markStatus(p)].join(' · ');
  projects.items.push(['#project/'+p.id,p.site.startsWith(p.brand)?p.site:p.brand+' · '+p.site,note]);
 }
 for(const c of industry?.channels||[]) {
  if(matchesQuery([names(c.company),c.brand,c.operator,c.countries,c.city,c.roles,c.text,c.scope,c.status]))
   channels.items.push(['#channels/'+c.id,c.company+' · '+c.operator,[c.countries.join('、'),c.roles.join(' / '),c.status].join(' · ')]);
 }
 for(const law of book?.laws||[]) {
  if(matchesQuery([law.country,law.focus,law.action,law.topics.map(t=>[t.title,t.text])]))
   policies.items.push(['#policy/'+encodeURIComponent(law.country),law.country+' · 国别指南',law.topics.map(t=>t.title).join(' / ')]);
 }
 if(matchesQuery(['欧盟 IAA 立法追踪 工业加速器法案 工业加速法案 Industrial Accelerator Act Made in EU 欧洲优先']))
  policies.items.push(['./iaa.html','欧盟 · IAA 立法追踪','立法时间轴、核心条款与商用车影响']);
 return groups.filter(g=>g.items.length);
}
function drawCross(newsCount) {
 const panel=$('#cross');
 panel.hidden=!globalSearch()||!$('#search').value.trim();
 if(panel.hidden){panel.replaceChildren();return true}
 const groups=findArchives();
 const total=newsCount+groups.reduce((n,g)=>n+g.items.length,0);
 const scopes=[['all','全部',total],['news','新闻',newsCount],...groups.map(g=>[g.id,g.label,g.items.length])];
 if(!scopes.some(([id])=>id===searchScope))searchScope='all';
 const button=([id,name,n])=>`<button data-search-group="${id}" aria-pressed="${id===searchScope}">${name} <span>${n}</span></button>`;
 const filtersOn=Object.values(filter).some(Boolean);
 panel.innerHTML=`<div class="scopeBar" role="group" aria-label="跨栏目检索结果">${scopes.map(button).join('')}</div>
  ${filtersOn?'<p class="searchNote">筛选条件仅作用于新闻。</p>':''}`+
  groups.filter(g=>searchScope==='all'||g.id===searchScope).map(g=>{
   const n=searchScope==='all'?(newsCount?2:3):g.items.length;
   return `<section class="searchGroup card"><div class="line"><h3>${g.label}</h3>
   ${g.items.length>n?`<button data-search-group="${g.id}">查看全部 ${g.items.length} 条 →</button>`:''}</div>
   ${g.items.slice(0,n).map(([href,name,meta])=>`<a href="${esc(href)}"><strong>${esc(name)}</strong><small>${esc(meta)}</small>${arrow}</a>`).join('')}</section>`;
  }).join('');
 return searchScope==='news'||(searchScope==='all'&&(newsCount>0||!total));
}
