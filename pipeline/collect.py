"""Fetch publisher feeds and verify the original publications. No LLM or keys required."""
import argparse
import concurrent.futures as futures
import datetime as dt
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse as U
import urllib.request as HTTP
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'web/data'
NEWS = DATA / 'news.json'
CACHE = ROOT / '.cache'
SOURCES = json.loads((ROOT/'pipeline/sources.json').read_text())
CAT = json.loads((DATA/'catalog.json').read_text())
ARCHIVE_START = dt.date(2015, 1, 1)
RECENT_DAYS = 30
CN = dt.timezone(dt.timedelta(hours=8))
AGENT = 'CV-Monitor/1.0 (+public-news-reader)'
# Keywords identify leads only. Editorial checks determine eligibility.
CORE = re.compile(
    r'connected vehicles?|vehicle connectivity|auto(?:mobile)? (?:ban|imports?|tariffs?)|Chinese (?:vehicles?|cars?|autos?)|'
    r'motor vehicle (?:imports?|manufactur|safety)|H\.?\s*R\.?\s*8730\b|联网汽车|汽车禁令|汽车准入|商用车进口|'
    r'heavy.duty|light.duty|commercial vehicle|truck|tractor.trailer|charging hub|fleet|lorry|coach\b|'
    r'\b(bus(es)?|vans?|vans?pace|LCV|HGV|pickup|pick-up|e-?bus|H2haul|IAA|MAN|DAF|JAC|Fuso|Ford Pro)\b|'
    r'industri(al|el) accelerator|road freight|transporter|semitrailer|eSprinter|'
    r'camion|lkw|lastwagen|transporter|nutzfahrzeug|autobus|autocar|utilitaire|poids lourd|'
    r'camión|furg[oó]|autob[uú]s|vehículos industriales|caminh|ônibus|pesados|picape|'
    r'busse|грузов|автобус|пикап|фургон|тягач|автопром|'
    r'autocarri|furgoni|trasporto merci|autotrasport|fermo mezzi|autocarro|pesanti|'
    r'trekker|vrachtwagen|bestelwagen|bedrijfswagen|bussen|truk\b|kendaraan niaga|angkutan barang|'
    r'الشاحنات|شاحنة|شاحنات|الحافلات|حافلة|أتوبيس|المركبات التجارية|'
    r'fleet emissions|zero.emission heavy|heavy vehicle|vehicle emissions|truck toll|road charging|tachograph|goods vehicle|AFIF|Euro 7|road freight|Foton|BYD|Sinotruk|FAW |Dongfeng|Shacman|Yutong|Zhongtong|King Long|Chery|Delivan|Maxus|'
    r'Farizon|Sany |XCMG|Daimler|Mercedes-Benz|Volvo|Scania|Iveco|Isuzu|Hino|Milence|'
    r'出海|海外|出口|国际市场|在外|印尼|东南亚|南美|非洲|欧洲|中东|巴西|越南|俄罗斯|澳大利亚|泰国|'
    r'马来西亚|新加坡|缅甸|中亚|沙特|埃及|墨西哥|哈萨克|巴基斯坦|印度|英国|法国|西班牙|德国|南非', re.I)
AVOID = re.compile(r'\b(vagas|empregos|obituary|quiz|podcast|webinar|trainee|sponsored|recrutement)\b|招聘|人才招募', re.I)

def today():
    return dt.datetime.now(CN).date()

def save(file, data):
    file.parent.mkdir(exist_ok=True,parents=True)
    tmp=file.with_suffix(file.suffix+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf-8')
    os.replace(tmp,file)

def canon(url):
    try:
        u=U.urlsplit(url.strip())
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (443,None):
            return ''
        params=sorted((k,v) for k,v in U.parse_qsl(u.query) if not k.lower().startswith(('utm_', 'fbclid', 'gclid', 'mc_')))
        return U.urlunsplit(('https',u.hostname.lower(),u.path or '/',U.urlencode(params),''))
    except (ValueError,AttributeError):
        return ''

def host(url):
    return U.urlsplit(url).hostname.removeprefix('www.')

def approved(url,source):
    return bool(canon(url)) and host(url)==host(source['url'])

class SafeRedirect(HTTP.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not canon(newurl) or host(newurl)!=host(req.full_url):
            raise ValueError('redirect left publisher domain')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download(url):
    for retry in range(2):
        try:
            req=HTTP.Request(url,headers={'User-Agent':AGENT,'Accept':'text/html,application/rss+xml,application/xml,*/*;q=0.5'})
            with HTTP.build_opener(SafeRedirect).open(req,timeout=14) as resp:
                body=resp.read(3500001)
                if len(body)>3500000: raise ValueError('size limit')
                return body
        except urllib.error.HTTPError as e:
            if e.code not in [500,502,503,504] or retry: raise
        except (TimeoutError,urllib.error.URLError):
            if retry: raise
        time.sleep(1.5)

def clean(s):
    return ' '.join(str(s or '').split())

def day(raw):
    raw=clean(raw)
    if not raw:return None
    try:return dt.date.fromisoformat(raw[:10])
    except ValueError:pass
    m=re.search(r'(20\d\d)[年/-](\d\d?)[月/-](\d\d?)',raw)
    if m:
        try:return dt.date(*map(int,m.groups()))
        except ValueError:return None
    m=re.search(r'(\d{1,2}) de ([a-z]+) de (20\d\d)',raw.lower())
    if m:
        months='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
        try:return dt.date(int(m[3]),months.index(m[2])+1,int(m[1]))
        except ValueError:return None
    try:return parsedate_to_datetime(raw).date()
    except (TypeError,ValueError,OverflowError):pass
    for fmt in ('%B %d, %Y','%B %d,%Y','%d %B %Y','%d.%m.%Y','%d/%m/%Y'):
        try:return dt.datetime.strptime(raw,fmt).date()
        except ValueError:pass

def fresh(d,days):
    return d is not None and 0 <= (today()-d).days < days

def historical(d):
    return d is not None and ARCHIVE_START <= d <= today()-dt.timedelta(days=RECENT_DAYS)

def rss(raw,scan_content=False):
    if b'<!ENTITY' in raw.upper():raise ValueError('XML entities rejected')
    root=ET.fromstring(raw.lstrip())
    for n in root.iter():
        n.tag=n.tag.split('}')[-1]
    for tag in ('item','entry'):
        for entry in root.iter(tag):
            link=entry.find('link')
            if link is None:continue
            url=link.get('href') or link.text
            title=clean(entry.findtext('title'))
            # Daily legislative digests use dates as titles. Check the text of the debates.
            if scan_content:
                body=entry.findtext('encoded') or entry.findtext('description') or entry.findtext('summary') or ''
                # The same day's digest can be amended after the RSS body was cached.
                if not fresh(day(entry.findtext('pubDate')),3) and not CORE.search(BeautifulSoup(body,'html.parser').get_text(' ',strip=True)):continue
            # 'updated' and 'lastBuildDate' are never publication dates.
            date=entry.findtext('pubDate') or entry.findtext('published') or entry.findtext('date')
            yield url,title,day(date)

def index(raw,src):
    doc=BeautifulSoup(raw.decode('utf-8','replace'),'html.parser')
    for a in doc.select('a[href]'):
        u=U.urljoin(src['url'],a['href'])
        if not re.search(src['pattern'],u):continue
        title=clean(a.get_text(' ',strip=True) or a.get('title') or '')
        if len(title)<6:continue
        parent=a.find_parent(['li','article']) or a
        node=parent.select_one('time,.card-subtitle__date,.articlelist__headerTimeDate,.cmp-list__item-date,.atr-column span')
        pub=day(node.get('datetime') or node.text) if node else None
        if not pub:
            m=re.match(r'[a-zA-Z]+ \d{1,2},\s*20\d\d',title)
            if m:pub=day(m.group())
        yield u,title,pub

def relevant(src,url,title):
    # Exclude domain names like "truck..." from keyword matching.
    path=U.unquote(U.urlsplit(url).path).replace('-',' ')
    return src.get('specialist') or src.get('scanContent') or bool(CORE.search(title+' '+path))

def discover(src,days):
    content=download(src['url'])
    found={}
    total=0
    for url,title,pub in (index(content,src) if 'pattern' in src else rss(content,src.get('scanContent',False))):
        url=canon(url)
        if not approved(url,src) or not title:continue
        total+=1
        if pub and not fresh(pub,days+1):continue
        if AVOID.search(title):continue
        special=src['name'] in {'福田汽车','宇通客车','沃尔沃卡车','斯堪尼亚','MAN','客车网','Sustainable Bus','Sustainable Truck & Van','Van Fleet World','TRM24','戴姆勒卡车','France Routes'}
        if not special and not relevant(src,url,title):continue
        if url not in found:found[url]=(src,url,title[:300],pub)
    if not total:raise ValueError('no parseable publisher entries')
    return list(found.values())[:10],total

def article_date(doc, publisher=''):
    # Local date labels take precedence over timestamps stored in UTC.
    selectors={'daf.com':'li.list-inline-item','fmcsa.dot.gov':'div.mb-4',
               'solarisbus.com':'time.b-box--hero-article__date',
               'en.yutong.com':'.detail-box .tit-box p',
               'global.toyota':'p.date','tatamotors.com':'.title-summary span.smallTitle',
               'jameelmotors.com':'.main-title-wrapper .location-date-clock-wrapper .location-label',
               '2015-2019.kormany.hu':'.article-head h4'}
    for n in doc.select(selectors[publisher]) if publisher in selectors else ():
        text=clean(n.get_text())
        if publisher=='tatamotors.com':
            text=text.removeprefix('Press release - ')
        if publisher=='jameelmotors.com':
            text=text.replace(' ,',',')
        if publisher=='2015-2019.kormany.hu':
            text=re.sub(r' \d+:\d+ [AP]M$','',text)
        if re.fullmatch(r'20\d{2}\.\d{2}\.\d{2}',text):
            return day(text.replace('.','-'))
        text=re.sub(r'^\w+[,] ', '', text).replace('. ', ' ')
        date=day(text)
        if date:return date
        try:return dt.datetime.strptime(text,'%b %d, %Y').date()
        except ValueError:pass
    # Publisher-specific visible labels before structured metadata.
    for n in doc.select('.card-subtitle__date,.article-info .time,.art_mes,.newdet_tp_le_date,.main section.part .date,.text-bold .cmp-text p'):
        date=day(n.get_text(' ',strip=True))
        if date:return date
    for n in doc.select('meta[property="article:published_time"],meta[name="datePublished"],meta[itemprop="datePublished"],meta[name="article:published_time"]'):
        date=day(n.get('content'))
        if date:return date
    for n in doc.select('script[type="application/ld+json"]'):
        match=re.search(r'"datePublished"\s*:\s*"([^"]+)"',n.get_text())
        if match and day(match[1]):return day(match[1])
    for n in doc.select('time[itemprop="datePublished"],time.published,.gem-c-metadata__list dd time,.ecl-description-list__definition time,.article__date'):
        date=day(n.get('datetime') or n.get_text(strip=True))
        if date:return date

def read_article(row,days,*,archive=False):
    src,url,headline,feed_date=row
    if not approved(url,src):raise ValueError('unexpected article origin')
    doc=BeautifulSoup(download(url).decode('utf-8','replace'),'html.parser')
    pub=article_date(doc,host(url))
    if archive and (not pub or (feed_date and pub!=feed_date) or not historical(pub)):
        return None
    if pub and feed_date and abs((pub-feed_date).days)>1:return None
    pub=pub or feed_date
    if not archive and not fresh(pub,days):return None
    title=doc.select_one('meta[property="og:title"]')
    title=clean(title.get('content') if title else (doc.title.get_text() if doc.title else headline))
    if host(url)=='solarisbus.com' and doc.select_one('h1'):
        title=clean(doc.select_one('h1').get_text(' ',strip=True))
    image=doc.select_one('meta[property="og:image"]')
    image=canon(U.urljoin(url,image.get('content',''))) if image else ''
    if not approved(image,src) or not re.search(r'\.(?:webp|jpe?g|png)(?:\?|$)',image,re.I):image=''
    for n in doc.select('script,style,nav,footer,aside,form,noscript,.related-posts,.sidebar,.comments-area,.newsletter'):
        n.decompose()
    body=doc.select_one('.entry-content,.article-delcont .details,.pages_art,.article-content,.news-detail,.newdet_con,.td-post-content,.main section.part,.article__body,.article-body,.wp-block-post-content,article,main,.main-grid') or doc
    if host(url)=='volvotrucks.com':
        body=doc.select_one('.main-grid') or body
    text=clean(body.get_text(' ',strip=True))
    if src.get('scanContent'):
        hits=list(CORE.finditer(text))
        if not hits:return None
        # Keep surrounding sentences even when an action is near the end of a long session.
        spans=[]
        for hit in hits:
            start,end=max(0,hit.start()-370),hit.end()+410
            if spans and start<=spans[-1][1]:spans[-1][1]=end
            else:spans.append([start,end])
        text=' … '.join(text[start:end] for start,end in spans)
    text=text[:7200]
    if len(text)<180 or not title or re.search('captcha|access denied|just a moment|one moment, please|404 not found|attention required',title,re.I):return None
    if src['name']=='卡车网' and not CORE.search(headline):return None
    return dict(url=url,name=src['name'],official=src['official'],lang=src['lang'],published=str(pub),headline=title[:250],body=text,image=image)

def urls(row):
    return {canon(x['url']) for x in [row['source'],*row.get('related',[])]}

def collect(history,days=RECENT_DAYS,limit=180):
    known=set().union(*(urls(i) for i in history))
    known.update(canon(doc['url']) for row in history for doc in row.get('documents',[]))
    counts={};failed={};leads={};errors=[]
    def parallel(fn,items,workers):
        with futures.ThreadPoolExecutor(workers) as pool:
            tasks={pool.submit(fn,t,days):t for t in items}
            for f in futures.as_completed(tasks):
                yield tasks[f],f
    for source,f in parallel(discover,SOURCES,7):
        try:
            rows,total=f.result()
            counts[source['name']]=total
            for row in rows:
                if row[1] not in known:leads[row[1]]=row
        except Exception as e:failed[source['name']]=str(e)[:140]
    # Fair interleaving prevents one large feed from taking the whole scan.
    buckets={}
    for r in leads.values():buckets.setdefault(r[0]['name'],[]).append(r)
    groups=sorted(buckets.values(),key=lambda a:(not a[0][0]['official'],a[0][0]['name']))
    # Preserve room for recent stories before filling the queue with archive leads.
    mixed=[a[i] for i in range(10) for a in groups if len(a)>i]
    queue=sorted(mixed,key=lambda r:0 if r[3] and fresh(r[3],3) else 1)[:limit]
    items=[]
    for row,f in parallel(read_article,queue,6):
        try:
            item=f.result()
            if item:items.append(item)
        except Exception as e:errors.append([row[1],type(e).__name__])
    items.sort(key=lambda r:(r['published'],r['official'],r['url']),reverse=True)
    status=dict(checkedAt=dt.datetime.now(CN).isoformat(timespec='seconds'),feeds=counts,failed=failed,
                articleErrors=errors,discovered=len(leads),tried=len(queue),verified=len(items))
    save(CACHE/'health.json',status)
    save(CACHE/'candidates.json',items)
    print(f"Parsed {len(counts)}/{len(SOURCES)} sources. {len(queue)} links checked, {len(items)} dated articles. Failed feeds: {list(failed)}",flush=True)
    if len(counts)<len(SOURCES)//3 or (len(queue)>=6 and len(errors)>=len(queue)*.8):
        raise RuntimeError('Insufficient source coverage; archive was not changed')
    return items

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--days',type=int,default=RECENT_DAYS,choices=range(1,RECENT_DAYS+1))
    p.add_argument('--limit',type=int,default=180)
    p.add_argument('--history',type=Path,default=NEWS)
    p.add_argument('--recent-only',action='store_true',help='skip the independent archive scan')
    a=p.parse_args()
    history=json.loads(a.history.read_text())['items']
    for path in (CACHE/'archive.json',CACHE/'archive-health.json'):
        path.unlink(missing_ok=True)
    collect(history,a.days,a.limit)
    if not a.recent_only:
        from archive import scan, current_slot
        scan(history,current_slot())

