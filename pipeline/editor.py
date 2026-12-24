"""Shared validation, event matching and change generation for both editions."""
import datetime as dt
import difflib
import hashlib
import re
from collect import CAT,RECENT_DAYS,canon,clean,day,fresh,historical,urls,approved

def require(cond,error):
    if not cond:raise ValueError(error)

def norm(s):
    return re.sub(r'[\W_]+','',s.casefold())

def numerals(text):
    # Permit thousands separators and decimal commas, never compute new values.
    return {re.sub(r'[,.\s\u00a0]','',n) for n in re.findall(r'\d+(?:[.,]\d+)*',re.sub(r'(?<=\d)[ \u00a0](?=\d{3}\b)','',text))}

def checked(raw,lead,references=()):
    require(isinstance(raw,dict),'invalid data')
    pub=day(lead['published'])
    if raw.get('archive') is True:
        require(lead.get('archive') is True and historical(pub), 'unconfirmed archive date')
        require(raw.get('published') == pub.isoformat(), 'archive publication mismatch')
    else:
        require(not lead.get('archive') and fresh(pub,RECENT_DAYS),'not a fresh publication')
    require(raw.get('status')=='verified','not a confirmed new event')
    title,summary=clean(raw.get('title')),clean(raw.get('summary'))
    require(6<=len(title)<=85 and 100<=len(summary)<=200,'title or summary length')
    require(len(re.findall('[\u4e00-\u9fff]',summary))>=55 and re.search('[\u4e00-\u9fff]',title),'not Chinese')
    require(not re.search(r'https?://|[<>]',title+summary),'unexpected markup')
    doc=clean(lead['headline']+' '+lead['body'])
    evidence=clean(raw.get('evidence'))
    require(len(evidence)>=12 and evidence in doc,'no matching original evidence')
    # Background documents support numbers, never an event date or publication date.
    numbers=numerals(doc)
    documents=[]
    for ref in references:
        link=canon(ref['url'])
        require(link and link!=canon(lead['url']) and ref.get('name'),'invalid supporting document')
        require(day(ref['published']) and day(ref['published'])<=pub,'supporting document postdates publication')
        numbers.update(numerals(clean(ref['headline']+' '+ref['body'])))
        documents.append(dict(name=ref['name'],url=link,official=ref['official'],published=ref['published']))
    require(not numerals(title+' '+summary)-numbers,'number absent from original text')
    event=raw.get('eventDate') or None
    if event:
        d=day(event)
        quote=clean(raw.get('dateEvidence'))
        require(d and d.isoformat()==event and d<=pub and (pub-d).days<=14,'old or future event')
        require(quote and quote in doc and (str(d.day) in quote or f'{d.day:02}' in quote),'no event date evidence')
    arr={}
    for k in ('countries','companies','products','tags'):
        v=raw.get(k)
        require(isinstance(v,list) and len(v)<=8 and all(isinstance(t,str) and 0<len(t)<=80 and '<' not in t for t in v),'invalid '+k)
        arr[k]=list(dict.fromkeys(v))
    for key,allowed in [('products','products'),('tags','events')]:
        require(arr[key] and set(arr[key])<=set(CAT[allowed]),'bad category '+key)
    require(raw.get('region') in CAT['regions'],'outside coverage')
    require('中国' not in arr['countries'] and '中国大陆' not in arr['countries'],'overseas markets only')
    require(type(raw.get('outbound')) is bool,'outbound classification required')
    if raw['outbound']:require(arr['companies'],'outbound entity missing')
    key=clean(raw.get('key'))
    require(len(key)>=6,'event key missing')
    url=canon(lead['url'])
    require(url and lead.get('name'),'invalid source URL')
    photo=canon(lead.get('image',''))
    if not approved(photo,lead):photo=''
    policy={}
    if set(arr['tags']) & {'政策法规','关税','补贴','排放标准','运输准入'}:
        phase=clean(raw.get('phase') or '')
        if phase in ('公开征询','提案','审议中','参议院修正通过','众议院通过','两院通过','已通过','方案公布','开放申请','实施日期已公布','已生效','项目获批','执行通报'):
            policy['phase']=phase
        effective=raw.get('effective')
        if effective:
            evidence=clean(raw.get('effectiveEvidence') or '')
            require(day(effective) and str(day(effective))==effective and len(evidence)>=10 and evidence in doc and str(day(effective).year) in evidence,'missing effective date evidence')
            policy['effective']=effective
    return dict(id=hashlib.sha256(url.encode()).hexdigest()[:16],key=key[:160],source={
       'url':url,'name':lead['name'],'official':lead['official']},image=photo,
       title=title,summary=summary,region=raw['region'],outbound=raw['outbound'],published=str(pub),eventDate=event,related=[],**({'documents':documents} if documents else {}),**arr,**({'policy':policy} if policy else {}))

def duplicate(a,b):
    if urls(a)&urls(b):return True
    if a['region']!=b['region'] or (a['countries'] and b['countries'] and not set(a['countries'])&set(b['countries'])):return False
    if not set(a['tags'])&set(b['tags']):return False
    if (('车辆交付' in a['tags'] and '客户订单' in b['tags']) or ('车辆交付' in b['tags'] and '客户订单' in a['tags'])) and a['tags'][0]!=b['tags'][0]:return False
    if a['companies'] and b['companies'] and not {norm(c) for c in a['companies']}&{norm(c) for c in b['companies']}:return False
    if a.get('eventDate') and b.get('eventDate') and a['eventDate']!=b['eventDate']:return False
    if abs((day(a['published'])-day(b['published'])).days)>30:return False
    if norm(a['key'])==norm(b['key']):return True
    title=difflib.SequenceMatcher(None,norm(a['title']),norm(b['title'])).ratio()
    qty=lambda t:set(re.findall(r'\d+(?:[,.]\d+)?(?:万辆|辆|台|座|千瓦|万欧元|万美元)',t))
    keynums=qty(a['title']+a['summary'])&qty(b['title']+b['summary'])
    if len(set(a['companies'])&set(b['companies']))>=2 and (keynums or title>.56):return True
    return title>.85 or (bool(keynums) and title>.46)

def merge(rows,new):
    for index,old in enumerate(rows):
        if not duplicate(old,new):continue
        if new['source']['url'] in urls(old):return False
        better=new['source']['official'] and not old['source']['official']
        if new['source']['official']==old['source']['official'] and new['published']<old['published']:better=True
        best,other=(new,old) if better else (old,new)
        # A newer reprint can only add a reference, never move the event upward.
        combined=dict(best,id=old['id'],related=list(best.get('related',[])))
        if other['published'] < best['published']:
            combined['source']={**best['source'],'published':best['published']}
            combined['published']=other['published']
            if combined.get('eventDate') and combined['eventDate']>combined['published']:
                combined['eventDate']=other.get('eventDate')
        if better and not combined.get('eventDate') and old.get('eventDate') and old['eventDate']<=combined['published']:
            combined['eventDate']=old['eventDate']
        for ref in [other['source'],*other.get('related',[])]:
            if ref['url'] not in urls(combined):combined['related'].append({**ref,'published':other['published']} if ref is other['source'] else ref)
        combined['related'].sort(key=lambda z:not z.get('official',False))
        rows[index]=combined
        return True
    rows.append(new)
    return True

def delta(history,leads,edits):
    rows=list(history['items'])
    originals={r['id']:r for r in rows}
    by_url={r['url']:r for r in leads}
    original_keys={norm(r['key']) for r in rows}
    for record in edits:
        url=record['url']
        require(url in by_url,'article not in source scan')
        refs=record.get('documents',[])
        require(isinstance(refs,list) and len(refs)<=5 and len(set(refs))==len(refs)
                and all(u in by_url for u in refs),'unverified supporting document')
        row=checked(record,by_url[url],[by_url[u] for u in refs])
        if record.get('archive') is True:
            # Backfills can only add missing events. A source change for an existing
            # story requires a separate review of its ID, references and analysis.
            key=norm(row['key'])
            if key in original_keys or any(duplicate(r,row) for r in originals.values()):
                continue
            if any(norm(r['key'])==key and not duplicate(r,row) for r in rows):
                continue
            if any(row['source']['url']==canon(d['url']) for r in rows for d in r.get('documents',[])):
                continue
        merge(rows,row)
    return {'base':history['updatedAt'],'upserts':[r for r in rows if originals.get(r['id'])!=r]}

def snapshot(old,change):
    require(old['updatedAt']==change['base'],'archive changed, refresh first')
    rows={r['id']:r for r in old['items']}
    rows.update({r['id']:r for r in change['upserts']})
    return dict(updatedAt=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
                items=sorted(rows.values(),key=lambda r:r['published'],reverse=True))

